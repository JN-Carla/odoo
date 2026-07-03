from odoo import fields, models


class HrLeave(models.Model):
    _inherit = 'hr.leave'

    refuse_reason = fields.Text('Motivo da Recusa')
