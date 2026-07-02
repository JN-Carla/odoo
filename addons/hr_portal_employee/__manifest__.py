{
    'name': 'Employee Self-Service Portal',
    'version': '1.0',
    'category': 'Human Resources',
    'summary': 'Employees view their own data via the Odoo portal',
    'depends': ['hr', 'portal', 'auth_signup'],
    'data': [
        'security/ir.model.access.csv',
        'security/hr_portal_security.xml',
        'data/mail_template_otp.xml',
        'views/hr_employee_portal_action.xml',
        'views/portal_my_home.xml',
        'views/portal_templates.xml',
        'views/portal_employees_admin.xml',
        'views/otp_templates.xml',
    ],
    'installable': True,
    'license': 'LGPL-3',
}
