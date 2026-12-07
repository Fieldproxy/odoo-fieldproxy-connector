# Fieldproxy Connector for Odoo

Send Odoo **sales orders**, **project / field service tasks** and **helpdesk tickets** to
[Fieldproxy](https://www.fieldproxy.ai/integrations/odoo) field service dispatch with one click.

| Branch | Odoo |
|---|---|
| `17.0` | Odoo 17.0 |
| `18.0` | Odoo 18.0 |
| `19.0` | Odoo 19.0 |

## Modules

| Module | Depends on | What it adds |
|---|---|---|
| `fieldproxy_connector` | base, mail | Settings > Fieldproxy (host, webhook path, webhook key, dashboard link) and the webhook client |
| `fieldproxy_connector_sale` | sale | **Send to Fieldproxy** on sales orders (auto-installs) |
| `fieldproxy_connector_project` | project | **Send to Fieldproxy** on tasks, incl. Field Service tasks (auto-installs) |
| `fieldproxy_connector_helpdesk` | helpdesk (Enterprise) | **Send to Fieldproxy** on helpdesk tickets (auto-installs) |

Install `fieldproxy_connector`; the Sales, Project and Helpdesk parts install on their own
when those apps are installed.

## What happens on a click

The Odoo server posts the record to your Fieldproxy automation webhook:

```
POST https://<your host>.fieldproxy.ai/automation/hooks/<org>/<rule id>
x-automation-secret: <webhook key>
Content-Type: application/json

{"source": "odoo", "model": "sale.order", "record": {...}, "sent_by": {...}, "company": "..."}
```

A 2xx answer posts the internal note "Sent to Fieldproxy for dispatch." on the record.
Any other answer shows an error (wrong key, unknown path, Fieldproxy unreachable) and
logs nothing. The webhook key is stored in `ir.config_parameter` (administrators only),
never sent to the browser and never logged.

## Tests

```
odoo-bin -d test_db -i sale_management,project,fieldproxy_connector --test-enable \
  --test-tags=/fieldproxy_connector,/fieldproxy_connector_sale,/fieldproxy_connector_project \
  --stop-after-init
```

Requests are mocked; no test calls the network.

## Support

swaroop@fieldproxy.com · Privacy: https://www.fieldproxy.ai/privacy-policy · License: LGPL-3
