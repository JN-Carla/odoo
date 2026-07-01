from unittest.mock import patch
from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install')
class TestOtpController(HttpCase):

    def setUp(self):
        super().setUp()
        portal_group = self.env.ref('base.group_portal')
        self.portal_user = self.env['res.users'].create({
            'name': 'OTP Test Employee',
            'login': 'otp_test@test.com',
            'email': 'otp_test@test.com',
            'password': 'temp_pass_123',
            'groups_id': [(6, 0, [portal_group.id])],
        })
        self.employee = self.env['hr.employee'].create({
            'name': 'OTP Test Employee',
            'user_id': self.portal_user.id,
        })
        self.partner = self.portal_user.partner_id
        self.partner.sudo().signup_prepare()
        self.token = self.partner.sudo().signup_token

    def _get_otp(self):
        return self.env['hr.portal.otp'].search([
            ('partner_id', '=', self.partner.id),
            ('used', '=', False),
        ], limit=1)

    def test_verify_landing_returns_200(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            res = self.url_open('/portal/verify/%s' % self.token)
        self.assertEqual(res.status_code, 200)

    def test_verify_landing_creates_otp_record(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        self.assertTrue(otp)
        self.assertEqual(len(otp.code), 6)

    def test_invalid_token_returns_200_with_error_page(self):
        res = self.url_open('/portal/verify/invalid_token_xyz')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Link inv', res.content)

    def _get_csrf(self, res):
        import re
        match = re.search(r'name="csrf_token" value="([^"]+)"', res.text)
        return match.group(1) if match else ''

    def test_wrong_code_increments_attempts(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            landing = self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        csrf = self._get_csrf(landing)
        self.url_open('/portal/verify/%s/check' % self.token,
                      data={'otp_code': '000000', 'csrf_token': csrf})
        otp.invalidate_recordset()
        self.assertEqual(otp.attempts, 1)

    def test_three_wrong_codes_invalidates_otp(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            landing = self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        csrf = self._get_csrf(landing)
        for _ in range(3):
            self.url_open('/portal/verify/%s/check' % self.token,
                          data={'otp_code': '000000', 'csrf_token': csrf})
        otp.invalidate_recordset()
        self.assertTrue(otp.used)

    def test_correct_code_sets_verified_and_redirects(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            landing = self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        csrf = self._get_csrf(landing)
        res = self.url_open('/portal/verify/%s/check' % self.token,
                            data={'otp_code': otp.code, 'csrf_token': csrf})
        otp.invalidate_recordset()
        self.assertTrue(otp.verified)
        self.assertIn('/portal/set-password/%s' % self.token, res.url)

    def test_set_password_without_verified_otp_redirects(self):
        res = self.url_open('/portal/set-password/%s' % self.token)
        self.assertIn('/portal/verify/%s' % self.token, res.url)

    def test_set_password_get_shows_form(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, self.token)
        otp.verified = True
        res = self.url_open('/portal/set-password/%s' % self.token)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'password', res.content.lower())

    def test_password_mismatch_shows_error(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, self.token)
        otp.verified = True
        get_res = self.url_open('/portal/set-password/%s' % self.token)
        csrf = self._get_csrf(get_res)
        res = self.url_open('/portal/set-password/%s' % self.token,
                            data={'password': 'NewPass123', 'confirm_password': 'Different1', 'csrf_token': csrf})
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'n\xc3\xa3o coincidem', res.content)

    def test_password_too_short_shows_error(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, self.token)
        otp.verified = True
        get_res = self.url_open('/portal/set-password/%s' % self.token)
        csrf = self._get_csrf(get_res)
        res = self.url_open('/portal/set-password/%s' % self.token,
                            data={'password': 'abc', 'confirm_password': 'abc', 'csrf_token': csrf})
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'8 caracteres', res.content)

    def test_valid_password_sets_and_redirects_to_employee(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, self.token)
        otp.verified = True
        get_res = self.url_open('/portal/set-password/%s' % self.token)
        csrf = self._get_csrf(get_res)
        res = self.url_open('/portal/set-password/%s' % self.token,
                            data={'password': 'NewPass123', 'confirm_password': 'NewPass123', 'csrf_token': csrf})
        self.assertIn('/my/employee', res.url)
        otp.invalidate_recordset()
        self.assertTrue(otp.used)
        self.partner.invalidate_recordset()
        self.assertFalse(self.partner.signup_token)
