import random
from datetime import timedelta
from odoo import api, fields, models

_MAX_ATTEMPTS = 3
_VALIDITY_MINUTES = 15


class HrPortalOtp(models.Model):
    _name = 'hr.portal.otp'
    _description = 'Portal Employee OTP Verification'

    partner_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    code = fields.Char(required=True)
    expiry = fields.Datetime(required=True)
    used = fields.Boolean(default=False)
    verified = fields.Boolean(default=False)
    signup_token = fields.Char(required=True, index=True)
    attempts = fields.Integer(default=0)

    @api.model
    def generate_for_partner(self, partner, signup_token):
        self.search([('partner_id', '=', partner.id), ('used', '=', False)]).write({'used': True})
        return self.create({
            'partner_id': partner.id,
            'code': '%06d' % random.randint(0, 999999),
            'expiry': fields.Datetime.now() + timedelta(minutes=_VALIDITY_MINUTES),
            'signup_token': signup_token,
        })

    def is_valid_for_check(self):
        self.ensure_one()
        return (
            not self.used
            and not self.verified
            and self.attempts < _MAX_ATTEMPTS
            and fields.Datetime.now() <= self.expiry
        )

    def is_verified_for_password(self):
        self.ensure_one()
        return self.verified and not self.used
