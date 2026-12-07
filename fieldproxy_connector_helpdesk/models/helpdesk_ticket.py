# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo import models


class HelpdeskTicket(models.Model):
    _name = "helpdesk.ticket"
    _inherit = ["helpdesk.ticket", "fieldproxy.mixin"]

    def _fieldproxy_record_values(self):
        self.ensure_one()
        svc = self.env["fieldproxy.service"]
        ticket = self
        customer = svc._partner_values(ticket.partner_id) or {}
        # Tickets can carry contact details without a linked partner.
        for key, field_name in (("name", "partner_name"), ("email", "partner_email"),
                                ("phone", "partner_phone")):
            value = svc._value(ticket, field_name)
            if value and not customer.get(key):
                customer[key] = value
        return {
            "id": ticket.id,
            "name": ticket.name,
            "reference": svc._value(ticket, "ticket_ref"),
            "team": svc._value(ticket, "team_id"),
            "stage": svc._value(ticket, "stage_id"),
            "priority": svc._value(ticket, "priority"),
            "type": svc._value(ticket, "ticket_type_id"),
            "assigned_to": svc._value(ticket, "user_id"),
            "tags": svc._value(ticket, "tag_ids") or [],
            "description": svc._value(ticket, "description"),
            "customer": customer or None,
        }
