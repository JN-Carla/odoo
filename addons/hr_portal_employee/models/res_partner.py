from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _get_signup_url(self):
        self.ensure_one()
        employee = self.env['hr.employee'].sudo().search(
            [('user_id.partner_id', '=', self.id)], limit=1
        )
        if not employee:
            return super()._get_signup_url()
        super()._get_signup_url()
        token = self.sudo().signup_token
        return '%s/portal/verify/%s' % (self.get_base_url(), token)
