# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
"""Settings validation, payload helpers and the webhook call.

Contract (shared with the Fieldproxy apps for Freshservice, Zendesk,
Pipedrive, monday.com and Zoho):

    POST https://<host><path>
    x-automation-secret: <webhook key>
    {"source": "odoo", "model": "<odoo model>", "record": {...}}

The receiving Fieldproxy automation rule answers 2xx when it accepted the
record. The webhook key is read with sudo() from ir.config_parameter, which
only administrators can read, and is never sent to the browser.
"""
import logging
import re

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import html2plaintext

_logger = logging.getLogger(__name__)



def _(message, *args):
    """Messages are English only; kept in one place for a future translation."""
    return message % args if args else message


PARAM_HOST = "fieldproxy_connector.host"
PARAM_PATH = "fieldproxy_connector.webhook_path"
PARAM_KEY = "fieldproxy_connector.webhook_key"
PARAM_DASHBOARD = "fieldproxy_connector.dashboard_url"

TIMEOUT = 20  # seconds
PATH_RE = re.compile(r"^/automation/hooks/[A-Za-z0-9_-]{1,64}/[0-9]{1,10}$")
LABEL_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")


def _str(value):
    return "" if value in (None, False) else str(value).strip()


def normalise_host(value):
    host = _str(value).lower()
    host = re.sub(r"^https?://", "", host).rstrip("/")
    return host


def host_error(host):
    if not host:
        return _("Enter your Fieldproxy host.")
    if re.search(r"[/:?#@\s]", host):
        return _("Enter the host name only, like yourcompany.fieldproxy.ai "
                 "(no https://, path or port).")
    if not host.endswith(".fieldproxy.ai") or host == ".fieldproxy.ai":
        return _("The Fieldproxy host must end with .fieldproxy.ai.")
    if not all(LABEL_RE.match(label) for label in host.split(".")):
        return _("That Fieldproxy host name is not valid.")
    return None


def normalise_path(value):
    path = _str(value)
    match = re.match(r"^https?://[^/]+(/[^?#]*)?", path, re.I)
    if match:
        path = match.group(1) or ""
    if path and not path.startswith("/"):
        path = "/" + path
    return path.rstrip("/")


def path_error(path):
    if not path:
        return _("Enter the webhook path.")
    if not PATH_RE.match(path):
        return _("The webhook path must look like /automation/hooks/<org>/<rule id>.")
    return None


def key_error(key):
    if not key:
        return _("Enter the webhook key.")
    if re.search(r"\s", key):
        return _("The webhook key cannot contain spaces.")
    if len(key) < 8 or len(key) > 512:
        return _("The webhook key looks wrong (expected 8 to 512 characters).")
    return None


def dashboard_error(url):
    if not url:
        return None
    match = re.match(r"^https://([^/?#:]+)(?:[/?#]|$)", url, re.I)
    if not match:
        return _("The dashboard link must start with https://.")
    host = match.group(1).lower()
    if host != "fieldproxy.ai" and not host.endswith(".fieldproxy.ai"):
        return _("The dashboard link must be on fieldproxy.ai.")
    return None


def outcome_message(status):
    """Map an HTTP status (0 = no response) to (ok, message)."""
    if 200 <= status < 300:
        return True, _("Sent to Fieldproxy for dispatch.")
    if status in (401, 403):
        return False, _("Fieldproxy did not accept the webhook key. Ask your "
                        "administrator to check Settings > Fieldproxy.")
    if status == 404:
        return False, _("Fieldproxy could not find that webhook path. Ask your "
                        "administrator to check Settings > Fieldproxy.")
    if status in (400, 422):
        return False, _("Fieldproxy could not read the request (HTTP %s). "
                        "Contact Fieldproxy support.", status)
    if status == 429:
        return False, _("Fieldproxy is busy. Wait a minute and try again.")
    if status >= 500:
        return False, _("Fieldproxy had a problem (HTTP %s). Try again in a "
                        "few minutes.", status)
    if status == 0:
        return False, _("The request did not reach Fieldproxy. Check the host "
                        "in Settings > Fieldproxy, then try again.")
    return False, _("Fieldproxy answered with HTTP %s.", status)


class FieldproxyService(models.AbstractModel):
    _name = "fieldproxy.service"
    _description = "Fieldproxy webhook client"

    @api.model
    def _get_config(self):
        """Read and validate the saved settings. Raises UserError if incomplete."""
        params = self.env["ir.config_parameter"].sudo()
        host = normalise_host(params.get_param(PARAM_HOST))
        path = normalise_path(params.get_param(PARAM_PATH))
        key = _str(params.get_param(PARAM_KEY))
        if not (host or path or key):
            raise UserError(_("Fieldproxy is not set up yet. Ask your administrator "
                              "to fill in Settings > Fieldproxy."))
        for error in (host_error(host), path_error(path), key_error(key)):
            if error:
                raise UserError(error)
        return {"host": host, "path": path, "key": key}

    @api.model
    def _partner_values(self, partner):
        """Contact and address of a res.partner, as plain JSON values."""
        if not partner:
            return None
        partner = partner.sudo()
        pfields = partner._fields
        values = {
            "id": partner.id,
            "name": partner.name or None,
            "company_name": (partner.commercial_partner_id.name
                             if partner.commercial_partner_id != partner else None),
            "email": partner.email or None,
            "phone": partner.phone or None,
            "mobile": (partner.mobile or None) if "mobile" in pfields else None,
            "address": {
                "street": partner.street or None,
                "street2": partner.street2 or None,
                "city": partner.city or None,
                "state": partner.state_id.name or None,
                "zip": partner.zip or None,
                "country": partner.country_id.name or None,
                "country_code": partner.country_id.code or None,
            },
        }
        if "partner_latitude" in pfields and partner.partner_latitude:
            values["address"]["latitude"] = partner.partner_latitude
            values["address"]["longitude"] = partner.partner_longitude
        return values

    @api.model
    def _value(self, record, *names):
        """First existing field among names, as a JSON value (None if absent).

        Field names differ between Odoo versions (e.g. product_uom became
        product_uom_id in 19.0), so readers ask for every known spelling."""
        for name in names:
            field = record._fields.get(name)
            if field is None:
                continue
            value = record[name]
            if field.type == "many2one":
                return value.display_name or None
            if field.type in ("many2many", "one2many"):
                return [v.display_name for v in value] or []
            if field.type == "html":
                return self._plain(value)
            if field.type == "selection":
                return value or None
            if field.type in ("date", "datetime"):
                return fields.Datetime.to_string(value) if value and field.type == "datetime" \
                    else (fields.Date.to_string(value) if value else None)
            if field.type == "monetary" or field.type == "float":
                return value
            if value is False:
                return None
            return value
        return None

    @api.model
    def _plain(self, html):
        text = html2plaintext(html or "").strip()
        return text or None

    @api.model
    def _record_url(self, record):
        base = self.env["ir.config_parameter"].sudo().get_param("web.base.url") or ""
        return "%s/web#id=%s&model=%s&view_type=form" % (base.rstrip("/"), record.id, record._name)

    @api.model
    def build_payload(self, record, record_values):
        """The JSON body sent to Fieldproxy."""
        values = dict(record_values)
        values.setdefault("id", record.id)
        values.setdefault("url", self._record_url(record))
        return {
            "source": "odoo",
            "model": record._name,
            "record": values,
            "sent_by": {"name": self.env.user.name, "email": self.env.user.email or None},
            "company": self.env.company.name,
        }

    @api.model
    def post(self, payload):
        """POST the payload. Returns the HTTP status (0 when nothing answered).

        Never logs or returns the webhook key."""
        config = self._get_config()
        url = "https://%s%s" % (config["host"], config["path"])
        try:
            response = requests.post(
                url,
                json=payload,
                headers={
                    "x-automation-secret": config["key"],
                    "Content-Type": "application/json",
                    "User-Agent": "fieldproxy-odoo-connector/1.0",
                },
                timeout=TIMEOUT,
            )
        except requests.exceptions.RequestException as exc:
            _logger.warning("Fieldproxy webhook call failed: %s", type(exc).__name__)
            return 0
        _logger.info("Fieldproxy webhook answered HTTP %s for %s",
                     response.status_code, payload.get("model"))
        return response.status_code


class FieldproxyMixin(models.AbstractModel):
    """Adds action_send_to_fieldproxy() to a mail.thread model.

    Inheriting models implement _fieldproxy_record_values()."""

    _name = "fieldproxy.mixin"
    _description = "Send to Fieldproxy"

    def _fieldproxy_record_values(self):
        raise NotImplementedError()

    def action_send_to_fieldproxy(self):
        service = self.env["fieldproxy.service"]
        for record in self:
            payload = service.build_payload(record, record._fieldproxy_record_values())
            status = service.post(payload)
            ok, message = outcome_message(status)
            if not ok:
                raise UserError(message)
            record.message_post(body=message, subtype_xmlid="mail.mt_note")
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "success",
                "title": _("Fieldproxy"),
                "message": outcome_message(202)[1],
                "sticky": False,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }
