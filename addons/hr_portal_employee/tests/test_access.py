from odoo.tests.common import TransactionCase
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestEmployeePortalAccess(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        portal_group = cls.env.ref('base.group_portal')

        cls.portal_user_a = cls.env['res.users'].create({
            'name': 'Portal User A',
            'login': 'portal_a@test.com',
            'email': 'portal_a@test.com',
            'groups_id': [(6, 0, [portal_group.id])],
        })
        cls.portal_user_b = cls.env['res.users'].create({
            'name': 'Portal User B',
            'login': 'portal_b@test.com',
            'email': 'portal_b@test.com',
            'groups_id': [(6, 0, [portal_group.id])],
        })
        cls.employee_a = cls.env['hr.employee'].create({
            'name': 'Employee A',
            'user_id': cls.portal_user_a.id,
        })
        cls.employee_b = cls.env['hr.employee'].create({
            'name': 'Employee B',
            'user_id': cls.portal_user_b.id,
        })

    def test_portal_user_sees_only_own_employee(self):
        """Portal user A can read their own employee record and not employee B."""
        seen = self.env['hr.employee'].with_user(self.portal_user_a).search([])
        self.assertIn(self.employee_a, seen, "User A should see their own employee")
        self.assertNotIn(self.employee_b, seen, "User A must not see employee B")

    def test_portal_user_cannot_write(self):
        """Portal user cannot write to their employee record."""
        with self.assertRaises(Exception):
            self.employee_a.with_user(self.portal_user_a).write({'name': 'Hacked'})

    def test_portal_user_without_employee_sees_nothing(self):
        """Portal user with no linked employee record sees empty recordset."""
        portal_no_emp = self.env['res.users'].create({
            'name': 'No Employee',
            'login': 'no_emp@test.com',
            'email': 'no_emp@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_portal').id])],
        })
        seen = self.env['hr.employee'].with_user(portal_no_emp).search([])
        self.assertFalse(seen, "User with no employee record should see nothing")
