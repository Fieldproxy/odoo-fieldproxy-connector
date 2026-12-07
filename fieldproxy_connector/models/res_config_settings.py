# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .fieldproxy import (
    PARAM_DASHBOARD, PARAM_HOST, PARAM_KEY, PARAM_PATH,
    dashboard_error, host_error, key_error, normalise_host, normalise_path,
    path_error,
)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    fieldproxy_host = fields.Char(
        string="Fieldproxy host",
        config_parameter=PARAM_HOST,
        help="Your Fieldproxy host name, ending with .fieldproxy.ai.")
    fieldproxy_webhook_path = fields.Char(
        string="Webhook path",
        config_parameter=PARAM_PATH,
        help="The path of your Fieldproxy automation rule, like "
             "/automation/hooks/<org>/<rule id>.")
    # Never loaded back into the form: the saved key stays on the server.
    fieldproxy_webhook_key = fields.Char(
        string="Webhook key",
        groups="base.group_system",
        help="Leave empty to keep the saved key.")
    fieldproxy_key_saved = fields.Boolean(
        string="Webhook key saved",
        compute="_compute_fieldproxy_key_saved")
    fieldproxy_dashboard_url = fields.Char(
        string="Dashboard link (optional)",
        config_parameter=PARAM_DASHBOARD,
        help="Optional link to your Fieldproxy dashboard.")

    @api.depends("fieldproxy_webhook_key")
    def _compute_fieldproxy_key_saved(self):
        saved = bool(self.env["ir.config_parameter"].sudo().get_param(PARAM_KEY))
        for settings in self:
            settings.fieldproxy_key_saved = saved

    def set_values(self):
        for settings in self:
            host = normalise_host(settings.fieldproxy_host)
            path = normalise_path(settings.fieldproxy_webhook_path)
            dashboard = (settings.fieldproxy_dashboard_url or "").strip()
            key = (settings.sudo().fieldproxy_webhook_key or "").strip()
            touched = host or path or key
            if touched:
                for error in (host_error(host), path_error(path),
                              key_error(key) if key else None,
                              dashboard_error(dashboard)):
                    if error:
                        raise ValidationError(error)
            elif dashboard_error(dashboard):
                raise ValidationError(dashboard_error(dashboard))
            settings.fieldproxy_host = host or False
            settings.fieldproxy_webhook_path = path or False
            settings.fieldproxy_dashboard_url = dashboard or False
        super().set_values()
        params = self.env["ir.config_parameter"].sudo()
        for settings in self:
            key = (settings.sudo().fieldproxy_webhook_key or "").strip()
            if key:
                params.set_param(PARAM_KEY, key)
                settings.sudo().fieldproxy_webhook_key = False
            if (settings.fieldproxy_host or settings.fieldproxy_webhook_path) \
                    and not params.get_param(PARAM_KEY):
                raise ValidationError(key_error(""))

    def action_fieldproxy_clear_key(self):
        self.env["ir.config_parameter"].sudo().set_param(PARAM_KEY, False)
        return {"type": "ir.actions.client", "tag": "reload"}
