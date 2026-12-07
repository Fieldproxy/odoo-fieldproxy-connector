# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.fieldproxy_connector.tests.common import FieldproxyCase


@tagged("post_install", "-at_install")
class TestSendTicket(FieldproxyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        team = cls.env["helpdesk.team"].search([], limit=1) or \
            cls.env["helpdesk.team"].create({"name": "Example Support"})
        cls.ticket = cls.env["helpdesk.ticket"].create({
            "name": "Freezer not cooling",
            "team_id": team.id,
            "partner_name": "Example Grocer",
            "partner_email": "manager@example.com",
            "description": "<p>Walk-in freezer at 2 C</p>",
        })

    def test_send_ticket(self):
        with self.mock_post(202) as post:
            self.ticket.action_send_to_fieldproxy()
        record = self.assertPosted(post, "helpdesk.ticket")["record"]
        self.assertEqual(record["name"], "Freezer not cooling")
        self.assertEqual(record["customer"]["email"], "manager@example.com")
        self.assertIn("Sent to Fieldproxy for dispatch.", self.last_note(self.ticket).body)

    def test_not_found(self):
        with self.mock_post(404), self.assertRaises(UserError):
            self.ticket.action_send_to_fieldproxy()
