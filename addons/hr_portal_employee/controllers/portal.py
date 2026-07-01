from datetime import datetime, timedelta

from odoo import http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class EmployeePortal(CustomerPortal):

    def _get_employee(self):
        return request.env['hr.employee'].sudo().search(
            [('user_id', '=', request.env.uid)], limit=1
        )

    def _is_module_installed(self, module_name):
        return module_name in request.env.registry._init_modules

    @http.route('/my/employee', type='http', auth='user', website=True)
    def portal_my_employee(self, **kwargs):
        employee = self._get_employee()
        if not employee:
            return request.redirect('/my')
        return request.render('hr_portal_employee.portal_my_employee', {
            'employee': employee.sudo(),
            'page_name': 'employee',
            'show_leaves': self._is_module_installed('hr_holidays'),
            'show_attendance': self._is_module_installed('hr_attendance'),
        })

    @http.route('/my/employee/leaves', type='http', auth='user', website=True)
    def portal_my_employee_leaves(self, **kwargs):
        employee = self._get_employee()
        if not employee or not self._is_module_installed('hr_holidays'):
            return request.not_found()
        leaves = request.env['hr.leave'].sudo().search([
            ('employee_id.user_id', '=', request.env.uid),
            ('state', 'not in', ['draft', 'cancel']),
        ], order='date_from desc')
        leave_types = request.env['hr.leave.type'].sudo().with_context(
            employee_id=employee.id
        ).search([
            ('requires_allocation', '=', 'yes'),
            ('active', '=', True),
        ])
        return request.render('hr_portal_employee.portal_my_employee_leaves', {
            'employee': employee,
            'leaves': leaves,
            'leave_types': leave_types,
            'page_name': 'employee_leaves',
            'show_leaves': True,
            'show_attendance': self._is_module_installed('hr_attendance'),
        })

    @http.route('/my/employees', type='http', auth='user', website=True)
    def portal_employees_list(self, **kwargs):
        if not request.env.user.has_group('base.group_user'):
            return request.redirect('/my')
        employees = request.env['hr.employee'].sudo().search([], order='name asc')
        return request.render('hr_portal_employee.portal_employees_list', {
            'employees': employees,
            'page_name': 'employees',
        })

    @http.route('/my/employees/<int:employee_id>', type='http', auth='user', website=True)
    def portal_employee_detail(self, employee_id, **kwargs):
        if not request.env.user.has_group('base.group_user'):
            return request.redirect('/my')
        employee = request.env['hr.employee'].sudo().browse(employee_id)
        if not employee.exists():
            return request.not_found()
        return request.render('hr_portal_employee.portal_employee_detail', {
            'employee': employee,
            'page_name': 'employees',
        })

    @http.route('/my/employee/attendance', type='http', auth='user', website=True)
    def portal_my_employee_attendance(self, **kwargs):
        employee = self._get_employee()
        if not employee or not self._is_module_installed('hr_attendance'):
            return request.not_found()
        date_from = datetime.now() - timedelta(days=30)
        attendances = request.env['hr.attendance'].sudo().search([
            ('employee_id.user_id', '=', request.env.uid),
            ('check_in', '>=', date_from),
        ], order='check_in desc')
        return request.render('hr_portal_employee.portal_my_employee_attendance', {
            'employee': employee,
            'attendances': attendances,
            'page_name': 'employee_attendance',
            'show_leaves': self._is_module_installed('hr_holidays'),
            'show_attendance': True,
        })
