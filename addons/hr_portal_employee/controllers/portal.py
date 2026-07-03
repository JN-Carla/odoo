from datetime import datetime, timedelta

from odoo import http
from odoo.exceptions import UserError, ValidationError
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
    def portal_my_employee_leaves(self, error=None, success=None, **kwargs):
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
            'error': error,
            'success': success,
        })

    @http.route('/my/employee/leaves/request', type='http', auth='user', website=True, methods=['POST'])
    def portal_employee_leave_request(self, date_from=None, date_to=None, **kwargs):
        employee = self._get_employee()
        if not employee or not self._is_module_installed('hr_holidays'):
            return request.not_found()

        try:
            d_from = datetime.strptime(date_from, '%Y-%m-%d').date()
            d_to = datetime.strptime(date_to, '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return request.redirect('/my/employee/leaves?error=invalid_dates')

        if d_from > d_to:
            return request.redirect('/my/employee/leaves?error=invalid_range')

        leave_type = request.env['hr.leave.type'].sudo().with_context(employee_id=employee.id).search([
            ('requires_allocation', '=', 'yes'),
            ('active', '=', True),
        ], limit=1)
        if not leave_type:
            return request.redirect('/my/employee/leaves?error=no_leave_type')

        try:
            request.env['hr.leave'].sudo().create({
                'employee_id': employee.id,
                'holiday_status_id': leave_type.id,
                'request_date_from': d_from,
                'request_date_to': d_to,
            })
            request.env.flush_all()
        except (UserError, ValidationError):
            request.env.cr.rollback()
            return request.redirect('/my/employee/leaves?error=request_failed')

        return request.redirect('/my/employee/leaves?success=1')

    @http.route('/my/leave-requests', type='http', auth='user', website=True)
    def portal_leave_requests(self, **kwargs):
        if not request.env.user.has_group('base.group_user'):
            return request.redirect('/my')
        if not self._is_module_installed('hr_holidays'):
            return request.not_found()
        leaves = request.env['hr.leave'].sudo().search([
            ('state', 'not in', ['draft', 'cancel']),
        ], order='create_date desc')
        return request.render('hr_portal_employee.portal_leave_requests_admin', {
            'leaves': leaves,
            'page_name': 'leave_requests',
        })

    @http.route('/my/leave-requests/<int:leave_id>/approve', type='http', auth='user', website=True, methods=['POST'])
    def portal_leave_request_approve(self, leave_id, **kwargs):
        if not request.env.user.has_group('base.group_user'):
            return request.redirect('/my')
        leave = request.env['hr.leave'].sudo().browse(leave_id)
        if leave.exists() and leave.state == 'confirm':
            try:
                leave.action_approve()
                if leave.state == 'validate1':
                    leave.action_validate()
                request.env.flush_all()
            except (UserError, ValidationError):
                request.env.cr.rollback()
        return request.redirect('/my/leave-requests')

    @http.route('/my/leave-requests/<int:leave_id>/refuse', type='http', auth='user', website=True, methods=['POST'])
    def portal_leave_request_refuse(self, leave_id, reason='', **kwargs):
        if not request.env.user.has_group('base.group_user'):
            return request.redirect('/my')
        leave = request.env['hr.leave'].sudo().browse(leave_id)
        reason = (reason or '').strip()
        if leave.exists() and reason and leave.state in ('confirm', 'validate', 'validate1'):
            leave.write({'refuse_reason': reason})
            try:
                leave.action_refuse()
                request.env.flush_all()
            except (UserError, ValidationError):
                request.env.cr.rollback()
        return request.redirect('/my/leave-requests')

    @http.route('/my/employees', type='http', auth='user', website=True)
    def portal_employees_list(self, **kwargs):
        if not request.env.user.has_group('base.group_user'):
            return request.redirect('/my')
        employees = request.env['hr.employee'].sudo().search([
            ('user_id', '!=', False),
            ('user_id.state', '=', 'active'),
        ], order='name asc')
        return request.render('hr_portal_employee.portal_employees_list', {
            'employees': employees,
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
