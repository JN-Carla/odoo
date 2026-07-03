from odoo import api, models


class PortalWizardUser(models.TransientModel):
    _inherit = 'portal.wizard.user'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            partner_id = vals.get('partner_id')
            if partner_id:
                employee = self.env['hr.employee'].sudo().search(
                    ['|',
                     ('work_contact_id', '=', partner_id),
                     ('user_id.partner_id', '=', partner_id)],
                    limit=1
                )
                if employee and employee.private_email:
                    vals['email'] = employee.private_email
        return super().create(vals_list)

    def action_grant_access(self):
        partner = self.partner_id
        result = super().action_grant_access()
        # Auto-link the new portal user to the employee record
        user = partner.with_context(active_test=False).user_ids[:1]
        if user:
            employee = self.env['hr.employee'].sudo().search(
                [('work_contact_id', '=', partner.id)],
                limit=1
            )
            if employee and not employee.user_id:
                employee.sudo().write({'user_id': user.id})
        return result
