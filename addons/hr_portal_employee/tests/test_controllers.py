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

    def test_portal_user_with_department_and_location_gets_200(self):
        """Employee page must not crash when department and work_location are set (sudo access)."""
        department = self.env['hr.department'].create({'name': 'Test Dept'})
        work_location = self.env['hr.work.location'].create({
            'name': 'Test Location',
            'location_type': 'office',
        })
        self.employee.sudo().write({
            'department_id': department.id,
            'work_location_id': work_location.id,
        })
        self.authenticate('emp_portal@test.com', 'portal123')
        res = self.url_open('/my/employee')
        self.assertEqual(res.status_code, 200)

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

    def test_leaves_page_404_when_hr_holidays_not_installed(self):
        """If hr_holidays is not installed, /my/employee/leaves returns 404."""
        # This test only verifies the graceful fallback path.
        # If hr_holidays IS installed in the test DB, the route returns 200 — skip.
        self.authenticate('emp_portal@test.com', 'portal123')
        if 'hr_holidays' in self.env.registry._init_modules:
            self.skipTest('hr_holidays is installed — 404 path not active')
        res = self.url_open('/my/employee/leaves')
        self.assertEqual(res.status_code, 404)

    def test_leaves_page_200_when_hr_holidays_installed(self):
        """If hr_holidays is installed, /my/employee/leaves returns 200 for a portal user with an employee."""
        self.authenticate('emp_portal@test.com', 'portal123')
        if 'hr_holidays' not in self.env.registry._init_modules:
            self.skipTest('hr_holidays is not installed — 200 path not active')
        res = self.url_open('/my/employee/leaves')
        self.assertEqual(res.status_code, 200)

    def test_attendance_page_404_when_hr_attendance_not_installed(self):
        """If hr_attendance is not installed, /my/employee/attendance returns 404."""
        self.authenticate('emp_portal@test.com', 'portal123')
        if 'hr_attendance' in self.env.registry._init_modules:
            self.skipTest('hr_attendance is installed — 404 path not active')
        res = self.url_open('/my/employee/attendance')
        self.assertEqual(res.status_code, 404)

    def test_attendance_page_200_when_hr_attendance_installed(self):
        """If hr_attendance is installed, /my/employee/attendance returns 200."""
        self.authenticate('emp_portal@test.com', 'portal123')
        if 'hr_attendance' not in self.env.registry._init_modules:
            self.skipTest('hr_attendance is not installed — 200 path not active')
        res = self.url_open('/my/employee/attendance')
        self.assertEqual(res.status_code, 200)
