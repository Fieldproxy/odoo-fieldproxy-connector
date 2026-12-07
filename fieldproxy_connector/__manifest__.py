# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
{
    "name": "Fieldproxy Connector",
    "version": "19.0.1.0.0",
    "summary": "Send Odoo sales orders, tickets and tasks to Fieldproxy "
               "field service dispatch with one click",
    "author": "Fieldproxy",
    "maintainer": "Fieldproxy",
    "website": "https://www.fieldproxy.ai/integrations/odoo",
    "support": "swaroop@fieldproxy.com",
    "category": "Services/Field Service",
    "license": "LGPL-3",
    "depends": ["base", "base_setup", "mail"],
    "data": [
        "views/res_config_settings_views.xml",
    ],
    "images": [
        "static/description/banner.png",
        "static/description/main_screenshot.png",
    ],
    "external_dependencies": {"python": ["requests"]},
    "installable": True,
    "application": False,
    "auto_install": False,
}
