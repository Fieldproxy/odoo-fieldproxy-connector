# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import requests

from odoo.tests.common import TransactionCase

TEST_HOST = "example.fieldproxy.ai"
TEST_PATH = "/automation/hooks/exampleorg/7"
TEST_KEY = "test-key-0123456789"
POST_TARGET = "odoo.addons.fieldproxy_connector.models.fieldproxy.requests.post"


class FieldproxyCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        params = cls.env["ir.config_parameter"].sudo()
        params.set_param("fieldproxy_connector.host", TEST_HOST)
        params.set_param("fieldproxy_connector.webhook_path", TEST_PATH)
        params.set_param("fieldproxy_connector.webhook_key", TEST_KEY)

    @contextmanager
    def mock_post(self, status=202, exc=None):
        response = MagicMock(status_code=status)
        with patch(POST_TARGET, side_effect=exc, return_value=response) as post:
            yield post

    def assertPosted(self, post, model):
        self.assertEqual(post.call_count, 1)
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://%s%s" % (TEST_HOST, TEST_PATH))
        self.assertEqual(kwargs["headers"]["x-automation-secret"], TEST_KEY)
        self.assertTrue(kwargs["timeout"])
        body = kwargs["json"]
        self.assertEqual(body["source"], "odoo")
        self.assertEqual(body["model"], model)
        self.assertIsInstance(body["record"], dict)
        return body

    def last_note(self, record):
        return record.message_ids.sorted("id")[-1:]

    CONNECTION_ERROR = requests.exceptions.ConnectionError("boom")
