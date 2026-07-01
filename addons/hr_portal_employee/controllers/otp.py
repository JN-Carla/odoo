from odoo import fields, http
from odoo.http import request


class OtpPortalController(http.Controller):

    def _get_partner_by_token(self, token):
        return request.env['res.partner'].sudo().search(
            [('signup_token', '=', token)], limit=1
        )

    def _send_otp_email(self, partner, otp_code):
        template = request.env.ref('hr_portal_employee.mail_template_portal_otp')
        template.sudo().with_context(otp_code=otp_code).send_mail(partner.id, force_send=True)

    @http.route('/portal/verify/<string:token>', type='http', auth='public', website=True)
    def verify_otp_landing(self, token, **kwargs):
        partner = self._get_partner_by_token(token)
        if not partner:
            return request.render('hr_portal_employee.otp_invalid_token')

        otp = request.env['hr.portal.otp'].sudo().generate_for_partner(partner, token)
        self._send_otp_email(partner, otp.code)

        return request.render('hr_portal_employee.otp_sent', {
            'token': token,
            'partner_name': partner.name,
        })

    @http.route('/portal/verify/<string:token>/check', type='http', auth='public', website=True, methods=['POST'])
    def verify_otp_check(self, token, otp_code='', **kwargs):
        partner = self._get_partner_by_token(token)
        if not partner:
            return request.render('hr_portal_employee.otp_invalid_token')

        otp = request.env['hr.portal.otp'].sudo().search([
            ('partner_id', '=', partner.id),
            ('signup_token', '=', token),
            ('used', '=', False),
            ('verified', '=', False),
        ], limit=1)

        if not otp or fields.Datetime.now() > otp.expiry:
            if otp:
                otp.write({'used': True})
            return request.render('hr_portal_employee.otp_sent', {
                'token': token,
                'partner_name': partner.name,
                'error': 'expired',
            })

        if otp_code.strip() != otp.code:
            new_attempts = otp.attempts + 1
            otp.write({'attempts': new_attempts})
            if new_attempts >= 3:
                otp.write({'used': True})
                return request.render('hr_portal_employee.otp_sent', {
                    'token': token,
                    'partner_name': partner.name,
                    'error': 'max_attempts',
                })
            return request.render('hr_portal_employee.otp_sent', {
                'token': token,
                'partner_name': partner.name,
                'error': 'wrong_code',
                'attempts_left': 3 - new_attempts,
            })

        otp.write({'verified': True})
        return request.redirect('/portal/set-password/%s' % token)

    @http.route('/portal/set-password/<string:token>', type='http', auth='public', website=True, methods=['GET', 'POST'])
    def set_password(self, token, **kwargs):
        partner = self._get_partner_by_token(token)
        if not partner:
            return request.render('hr_portal_employee.otp_invalid_token')

        otp = request.env['hr.portal.otp'].sudo().search([
            ('partner_id', '=', partner.id),
            ('signup_token', '=', token),
            ('verified', '=', True),
            ('used', '=', False),
        ], limit=1)

        if not otp:
            return request.redirect('/portal/verify/%s' % token)

        if request.httprequest.method == 'GET':
            return request.render('hr_portal_employee.set_password', {
                'token': token,
                'partner_name': partner.name,
            })

        password = kwargs.get('password', '')
        confirm = kwargs.get('confirm_password', '')

        if len(password) < 8:
            return request.render('hr_portal_employee.set_password', {
                'token': token,
                'partner_name': partner.name,
                'error': 'too_short',
            })

        if password != confirm:
            return request.render('hr_portal_employee.set_password', {
                'token': token,
                'partner_name': partner.name,
                'error': 'mismatch',
            })

        users = partner.user_ids.filtered(lambda u: u.active)
        if not users:
            return request.redirect('/portal/verify/%s' % token)

        user = users[0].sudo()
        user.write({'password': password})
        otp.write({'used': True})
        partner.sudo().write({
            'signup_token': False,
            'signup_type': False,
            'signup_expiration': False,
        })

        request.session.authenticate(request.db, {
            'login': user.login,
            'password': password,
            'type': 'password',
        })
        return request.redirect('/my/employee')
