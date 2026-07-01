from datetime import timedelta
from odoo import fields
from odoo.tests.common import TransactionCase
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestHrPortalOtp(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Test Employee', 'email': 'emp@test.com'})

    def test_generate_creates_otp(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        self.assertEqual(len(otp.code), 6)
        self.assertTrue(otp.code.isdigit())
        self.assertFalse(otp.used)
        self.assertFalse(otp.verified)
        self.assertEqual(otp.attempts, 0)
        self.assertEqual(otp.signup_token, 'tok1')

    def test_generate_invalidates_previous_otps(self):
        otp1 = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        otp2 = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        self.assertTrue(otp1.used)
        self.assertFalse(otp2.used)

    def test_is_valid_for_check_true_when_fresh(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        self.assertTrue(otp.is_valid_for_check())

    def test_is_valid_for_check_false_when_used(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        otp.used = True
        self.assertFalse(otp.is_valid_for_check())

    def test_is_valid_for_check_false_when_expired(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        otp.expiry = fields.Datetime.now() - timedelta(seconds=1)
        self.assertFalse(otp.is_valid_for_check())

    def test_is_valid_for_check_false_when_max_attempts(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        otp.attempts = 3
        self.assertFalse(otp.is_valid_for_check())

    def test_is_verified_for_password_true(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        otp.verified = True
        self.assertTrue(otp.is_verified_for_password())

    def test_is_verified_for_password_false_when_used(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, 'tok1')
        otp.verified = True
        otp.used = True
        self.assertFalse(otp.is_verified_for_password())


@tagged('post_install', '-at_install')
class TestSignupUrlOverride(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        portal_group = cls.env.ref('base.group_portal')
        cls.portal_user = cls.env['res.users'].create({
            'name': 'Portal Emp',
            'login': 'portal_emp_url@test.com',
            'email': 'portal_emp_url@test.com',
            'password': 'test123',
            'groups_id': [(6, 0, [portal_group.id])],
        })
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Portal Emp',
            'user_id': cls.portal_user.id,
        })
        cls.partner = cls.portal_user.partner_id

    def test_employee_gets_verify_url(self):
        self.partner.sudo().signup_prepare()
        url = self.partner._get_signup_url()
        self.assertIn('/portal/verify/', url)
        self.assertIn(self.partner.sudo().signup_token, url)

    def test_non_employee_partner_gets_standard_url(self):
        plain_partner = self.env['res.partner'].create({'name': 'Plain', 'email': 'plain@test.com'})
        plain_partner.sudo().signup_prepare()
        url = plain_partner._get_signup_url()
        self.assertNotIn('/portal/verify/', url)
