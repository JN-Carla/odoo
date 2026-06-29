from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install')
class TestEmployeePortalController(HttpCase):

    def setUp(self):
        super().setUp()
        portal_group = self.env.ref('base.group_portal')
        self.portal_user = self.env['res.users'].create({
            'name': 'Portal Employee',
            'login': 'emp_portal@test.com',
            'email': 'emp_portal@test.com',
            'password': 'portal123',
            'groups_id': [(6, 0, [portal_group.id])],
        })
        self.employee = self.env['hr.employee'].create({
            'name': 'Portal Employee',
            'user_id': self.portal_user.id,
        })
        self.portal_no_emp = self.env['res.users'].create({
            'name': 'No Employee User',
            'login': 'no_emp_portal@test.com',
            'email': 'no_emp_portal@test.com',
            'password': 'portal123',
            'groups_id': [(6, 0, [portal_group.id])],
        })

    def test_unauthenticated_redirects_to_login(self):
        """Unauthenticated GET /my/employee redirects to login."""
        res = self.url_open('/my/employee')
        self.assertIn('/web/login', res.url, "Unauthenticated access must redirect to login")

    def test_portal_user_with_employee_gets_200(self):
        """Portal user with a linked employee sees the personal data page."""
        self.authenticate('emp_portal@test.com', 'portal123')
        res = self.url_open('/my/employee')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Portal Employee', res.content)

    def test_portal_user_without_employee_redirects(self):
        """Portal user with no linked employee is redirected from /my/employee."""
        self.authenticate('no_emp_portal@test.com', 'portal123')
        res = self.url_open('/my/employee')
        self.assertNotEqual(res.status_code, 200, "User without employee must not get 200")
