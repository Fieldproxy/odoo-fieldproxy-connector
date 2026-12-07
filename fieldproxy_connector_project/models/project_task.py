# Part of Fieldproxy Connector. License LGPL-3 (see LICENSE file).
from odoo import models


class ProjectTask(models.Model):
    _name = "project.task"
    _inherit = ["project.task", "fieldproxy.mixin"]

    def _fieldproxy_record_values(self):
        self.ensure_one()
        svc = self.env["fieldproxy.service"]
        task = self
        return {
            "id": task.id,
            "name": task.name,
            "project": task.project_id.display_name or None,
            "stage": task.stage_id.display_name or None,
            "priority": task.priority,
            "is_field_service": bool(svc._value(task, "is_fsm")),
            "planned_start": svc._value(task, "planned_date_begin"),
            "planned_end": svc._value(task, "date_end"),
            "deadline": svc._value(task, "date_deadline"),
            "assignees": svc._value(task, "user_ids") or [],
            "tags": svc._value(task, "tag_ids") or [],
            "description": svc._plain(task.description),
            "customer": svc._partner_values(task.partner_id),
            "sale_order": svc._value(task, "sale_order_id"),
        }
