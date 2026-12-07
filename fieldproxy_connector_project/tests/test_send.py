# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.fieldproxy_connector.tests.common import FieldproxyCase


@tagged("post_install", "-at_install")
class TestSendTask(FieldproxyCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env["res.partner"].create({"name": "Example Clinic", "city": "Springfield"})
        cls.project = cls.env["project.project"].create({"name": "Example Maintenance"})
        cls.task = cls.env["project.task"].create({
            "name": "Replace HVAC filter",
            "project_id": cls.project.id,
            "partner_id": cls.customer.id,
            "description": "<p>Unit on the <b>roof</b></p>",
        })

    def test_send_task(self):
        with self.mock_post(200) as post:
            self.task.action_send_to_fieldproxy()
        record = self.assertPosted(post, "project.task")["record"]
        self.assertEqual(record["name"], "Replace HVAC filter")
        self.assertEqual(record["project"], "Example Maintenance")
        self.assertEqual(record["customer"]["name"], "Example Clinic")
        self.assertIn("roof", record["description"])
        self.assertNotIn("<b>", record["description"])
        self.assertIn("Sent to Fieldproxy for dispatch.", self.last_note(self.task).body)

    def test_server_error(self):
        with self.mock_post(503), self.assertRaises(UserError):
            self.task.action_send_to_fieldproxy()
