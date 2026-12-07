# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
{
    "name": "Fieldproxy Connector - Project",
    "version": "18.0.1.0.0",
    "summary": "Send to Fieldproxy button on Project and Field Service tasks",
    "author": "Fieldproxy",
    "website": "https://www.fieldproxy.ai/integrations/odoo",
    "support": "swaroop@fieldproxy.com",
    "category": "Hidden",
    "license": "LGPL-3",
    "depends": ["fieldproxy_connector", "project"],
    "data": ["views/project_task_views.xml"],
    "installable": True,
    "auto_install": True,
}
