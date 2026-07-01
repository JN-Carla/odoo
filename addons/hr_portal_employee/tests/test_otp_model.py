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
