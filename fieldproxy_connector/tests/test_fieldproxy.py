# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from ..models import fieldproxy as fp
from .common import TEST_HOST, TEST_KEY, TEST_PATH, FieldproxyCase


@tagged("post_install", "-at_install")
class TestFieldproxyService(FieldproxyCase):

    def test_host_rules(self):
        self.assertEqual(fp.normalise_host(" HTTPS://Acme.Fieldproxy.ai/ "), "acme.fieldproxy.ai")
        self.assertIsNone(fp.host_error("acme.fieldproxy.ai"))
        self.assertIsNone(fp.host_error("api-eu.fieldproxy.ai"))
        for bad in ("", "fieldproxy.ai", ".fieldproxy.ai", "acme.fieldproxy.ai.evil.com",
                    "evil.com", "acme.fieldproxy.ai:8443", "acme.fieldproxy.ai/x",
                    "user@acme.fieldproxy.ai", "-acme.fieldproxy.ai"):
            self.assertTrue(fp.host_error(fp.normalise_host(bad)), bad)

    def test_path_rules(self):
        self.assertEqual(fp.normalise_path("automation/hooks/acme/12/"), "/automation/hooks/acme/12")
        self.assertEqual(fp.normalise_path("https://acme.fieldproxy.ai/automation/hooks/acme/12"),
                         "/automation/hooks/acme/12")
        self.assertIsNone(fp.path_error("/automation/hooks/acme_1/12"))
        for bad in ("", "/automation/hooks/acme", "/automation/hooks/acme/x",
                    "/other/hooks/acme/1", "/automation/hooks/../1"):
            self.assertTrue(fp.path_error(bad), bad)

    def test_key_and_dashboard_rules(self):
        self.assertIsNone(fp.key_error("abcdefgh"))
        self.assertTrue(fp.key_error("short"))
        self.assertTrue(fp.key_error("has a space"))
        self.assertIsNone(fp.dashboard_error(""))
        self.assertIsNone(fp.dashboard_error("https://acme.fieldproxy.ai/dashboard"))
        self.assertTrue(fp.dashboard_error("http://acme.fieldproxy.ai"))
        self.assertTrue(fp.dashboard_error("https://fieldproxy.ai.evil.com"))

    def test_outcome_messages(self):
        self.assertEqual(fp.outcome_message(202), (True, "Sent to Fieldproxy for dispatch."))
        for status in (0, 400, 401, 403, 404, 429, 500, 302):
            ok, message = fp.outcome_message(status)
            self.assertFalse(ok)
            self.assertTrue(message)
        self.assertIn("webhook key", fp.outcome_message(401)[1])

    def test_post_sends_contract(self):
        payload = {"source": "odoo", "model": "res.partner", "record": {"id": 1}}
        with self.mock_post(202) as post:
            status = self.env["fieldproxy.service"].post(payload)
        self.assertEqual(status, 202)
        body = self.assertPosted(post, "res.partner")
        self.assertEqual(body, payload)

    def test_post_network_error_returns_zero(self):
        with self.mock_post(exc=self.CONNECTION_ERROR):
            self.assertEqual(self.env["fieldproxy.service"].post({"model": "x"}), 0)

    def test_post_without_settings(self):
        self.env["ir.config_parameter"].sudo().set_param("fieldproxy_connector.webhook_key", False)
        with self.mock_post() as post, self.assertRaises(UserError):
            self.env["fieldproxy.service"].post({"model": "x"})
        post.assert_not_called()

    def test_payload_envelope(self):
        partner = self.env["res.partner"].create({
            "name": "Example Site", "email": "site@example.com", "phone": "+1 555 0100",
            "street": "1 Example Way", "city": "Springfield", "zip": "12345",
        })
        svc = self.env["fieldproxy.service"]
        body = svc.build_payload(partner, {"customer": svc._partner_values(partner)})
        self.assertEqual(body["source"], "odoo")
        self.assertEqual(body["model"], "res.partner")
        self.assertEqual(body["record"]["id"], partner.id)
        self.assertIn("/web#id=%s&model=res.partner" % partner.id, body["record"]["url"])
        self.assertEqual(body["record"]["customer"]["address"]["city"], "Springfield")
        self.assertEqual(body["sent_by"]["name"], self.env.user.name)

    def test_settings_save_validates_and_hides_key(self):
        params = self.env["ir.config_parameter"].sudo()
        settings = self.env["res.config.settings"].create({
            "fieldproxy_host": "https://Acme.fieldproxy.ai/",
            "fieldproxy_webhook_path": "automation/hooks/acme/12",
            "fieldproxy_webhook_key": "new-key-abcdefgh",
        })
        settings.execute()
        self.assertEqual(params.get_param("fieldproxy_connector.host"), "acme.fieldproxy.ai")
        self.assertEqual(params.get_param("fieldproxy_connector.webhook_path"), "/automation/hooks/acme/12")
        self.assertEqual(params.get_param("fieldproxy_connector.webhook_key"), "new-key-abcdefgh")
        # The key is never loaded back into the settings form.
        fresh = self.env["res.config.settings"].create({})
        self.assertFalse(fresh.fieldproxy_webhook_key)
        self.assertTrue(fresh.fieldproxy_key_saved)
        # Saving again with an empty key keeps the saved one.
        fresh.execute()
        self.assertEqual(params.get_param("fieldproxy_connector.webhook_key"), "new-key-abcdefgh")

    def test_settings_reject_foreign_host(self):
        settings = self.env["res.config.settings"].create({
            "fieldproxy_host": "hooks.example.com",
            "fieldproxy_webhook_path": TEST_PATH,
            "fieldproxy_webhook_key": TEST_KEY,
        })
        with self.assertRaises(ValidationError):
            settings.execute()
        self.assertEqual(self.env["ir.config_parameter"].sudo().get_param("fieldproxy_connector.host"), TEST_HOST)

    def test_key_param_not_readable_by_normal_users(self):
        user = self.env["res.users"].create({
            "name": "Example Agent", "login": "fp_agent_example",
            "groups_id" if "groups_id" in self.env["res.users"]._fields else "group_ids":
                [(6, 0, [self.env.ref("base.group_user").id])],
        })
        with self.assertRaises(Exception):
            self.env["ir.config_parameter"].with_user(user).search(
                [("key", "=", "fieldproxy_connector.webhook_key")]).read(["value"])
