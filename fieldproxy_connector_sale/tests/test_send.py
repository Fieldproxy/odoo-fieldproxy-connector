# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.fieldproxy_connector.tests.common import FieldproxyCase


@tagged("post_install", "-at_install")
class TestSendSaleOrder(FieldproxyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env["res.partner"].create({
            "name": "Example Bakery", "email": "owner@example.com", "phone": "+1 555 0101",
            "street": "10 Example Street", "city": "Springfield", "zip": "12345",
        })
        cls.product = cls.env["product.product"].create({"name": "Oven service visit", "list_price": 180.0})
        cls.order = cls.env["sale.order"].create({
            "partner_id": cls.customer.id,
            "client_order_ref": "PO-EXAMPLE-1",
            "order_line": [
                (0, 0, {"product_id": cls.product.id, "product_uom_qty": 2, "price_unit": 180.0}),
                (0, 0, {"display_type": "line_note", "name": "Back door access only"}),
            ],
        })

    def test_send_posts_and_logs_note(self):
        with self.mock_post(202) as post:
            action = self.order.action_send_to_fieldproxy()
        body = self.assertPosted(post, "sale.order")
        record = body["record"]
        self.assertEqual(record["name"], self.order.name)
        self.assertEqual(record["reference"], "PO-EXAMPLE-1")
        self.assertEqual(record["customer"]["name"], "Example Bakery")
        self.assertEqual(record["customer"]["email"], "owner@example.com")
        self.assertEqual(record["site"]["address"]["street"], "10 Example Street")
        product_lines = [l for l in record["lines"] if l["type"] == "product"]
        self.assertEqual(len(product_lines), 1)
        self.assertEqual(product_lines[0]["quantity"], 2)
        self.assertTrue(product_lines[0]["uom"])
        self.assertIn({"type": "line_note", "text": "Back door access only"}, record["lines"])
        self.assertEqual(action["tag"], "display_notification")
        note = self.last_note(self.order)
        self.assertIn("Sent to Fieldproxy for dispatch.", note.body)
        self.assertEqual(note.subtype_id, self.env.ref("mail.mt_note"))

    def test_rejected_key_raises_and_logs_nothing(self):
        before = len(self.order.message_ids)
        with self.mock_post(401), self.assertRaises(UserError) as error:
            self.order.action_send_to_fieldproxy()
        self.assertIn("webhook key", str(error.exception))
        self.assertEqual(len(self.order.message_ids), before)

    def test_unreachable_raises(self):
        with self.mock_post(exc=self.CONNECTION_ERROR), self.assertRaises(UserError):
            self.order.action_send_to_fieldproxy()
