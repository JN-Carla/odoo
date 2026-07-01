from odoo import api, models


class PortalWizardUser(models.TransientModel):
    _inherit = 'portal.wizard.user'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            partner_id = vals.get('partner_id')
            if partner_id:
                employee = self.env['hr.employee'].sudo().search(
                    [('user_id.partner_id', '=', partner_id)], limit=1
                )
                if employee and employee.private_email:
                    vals['email'] = employee.private_email
        return super().create(vals_list)
