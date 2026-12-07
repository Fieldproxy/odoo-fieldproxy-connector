# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo import models


class SaleOrder(models.Model):
    _name = "sale.order"
    _inherit = ["sale.order", "fieldproxy.mixin"]

    def _fieldproxy_record_values(self):
        self.ensure_one()
        svc = self.env["fieldproxy.service"]
        order = self
        lines = []
        for line in order.order_line:
            if line.display_type:
                lines.append({"type": line.display_type, "text": line.name or None})
                continue
            lines.append({
                "type": "product",
                "product": line.product_id.display_name or None,
                "product_code": line.product_id.default_code or None,
                "description": line.name or None,
                "quantity": line.product_uom_qty,
                "uom": svc._value(line, "product_uom_id", "product_uom"),
                "unit_price": line.price_unit,
                "subtotal": line.price_subtotal,
            })
        return {
            "id": order.id,
            "name": order.name,
            "reference": order.client_order_ref or None,
            "state": order.state,
            "date_order": svc._value(order, "date_order"),
            "commitment_date": svc._value(order, "commitment_date"),
            "currency": order.currency_id.name,
            "amount_untaxed": order.amount_untaxed,
            "amount_total": order.amount_total,
            "salesperson": order.user_id.name or None,
            "description": svc._plain(order.note),
            "customer": svc._partner_values(order.partner_id),
            "site": svc._partner_values(order.partner_shipping_id),
            "lines": lines,
        }
