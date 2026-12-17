from odoo import fields, models


class History(models.Model):
    _name = "moonlight.history"
    _description = "Historical source record"
    _order = "id"
    _log_access = False

    dataset = fields.Char(required=True, index=True)
    source_id = fields.Char(required=True, index=True)
    parent_ref = fields.Char(index=True)
    name = fields.Char()
    source_date = fields.Char()
    status = fields.Char()
    amount = fields.Char()
    review = fields.Boolean()
    details = fields.Text(required=True)

    _unique_source = models.Constraint("unique(dataset, source_id)", "Duplicate source record")
