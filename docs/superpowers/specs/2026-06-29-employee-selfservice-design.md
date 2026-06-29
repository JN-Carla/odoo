# Employee Self-Service Portal — Design Spec

**Date:** 2026-06-29
**Status:** Approved
**Author:** JN-Carla

## Overview

A new Odoo addon (`hr_portal_employee`) that exposes employee data to employees themselves via the Odoo portal. Each employee can only see their own data. Access is granted by HR via email invitation; the employee creates a password and logs in. The app is read-only — no editing of data is supported.

## Scope

**In scope:**
- Personal data: name, photo, job title, department, work email, phone, work location
- Operational data: leave/absence requests with balances, attendance history (last 30 days)
- Email-based invitation flow (HR invites, employee sets password)
- Graceful degradation if optional modules (`hr_holidays`, `hr_attendance`) are not installed

**Out of scope:**
- Editing or submitting any data
- Salary or contract information
- Mobile app (web portal only)
- Custom authentication — uses Odoo's native `auth_signup` flow

## Architecture

### Module: `hr_portal_employee`

**Dependencies:**
- `hr` — employee model and data
- `portal` — portal user group, layout, home menu
- `auth_signup` — email invitation + password creation flow

**Optional dependencies (soft checks at runtime):**
- `hr_holidays` — leave/absence data
- `hr_attendance` — attendance records

The module follows the standard Odoo `*_portal` pattern (same as `sale_portal`, `hr_expense`, etc.). It does not modify any existing module — only inherits and extends.

### File structure

```
hr_portal_employee/
├── __manifest__.py
├── __init__.py
├── controllers/
│   ├── __init__.py
│   └── portal.py          # HTTP routes and rendering logic
├── models/
│   ├── __init__.py
│   └── hr_employee.py     # _compute_access_url, portal mixin
├── security/
│   ├── ir.model.access.csv
│   └── hr_portal_security.xml   # Record rules
├── views/
│   ├── portal_templates.xml     # QWeb pages
│   └── portal_my_home.xml       # Portal home menu entry
└── data/
    └── mail_template_invite.xml  # (reuses auth_signup template)
```

## Access Flow

1. HR admin opens employee record → clicks "Grant Portal Access" (standard `portal.wizard`)
2. Odoo sends invitation email via `auth_signup`
3. Employee clicks link → sets password → session created
4. Employee navigates to `/my/employee` and sees their data

The `hr.employee.user_id` field links the Odoo user to the employee record. This field is populated automatically when portal access is granted.

## Pages and Routes

| Route | Page | Data shown |
|---|---|---|
| `/my/employee` | Personal data | Photo, name, job title, department, work email, phone, work location |
| `/my/employee/leaves` | Leaves & absences | List of leave requests (type, dates, state: approved/refused/pending) + available balance per leave type |
| `/my/employee/attendance` | Attendance | Entry/exit history for last 30 days, weekly hour totals |

Navigation entries appear in the portal sidebar under "My Data" (`portal.portal_my_home` extension), alongside standard entries like "My Orders" and "My Invoices".

Leave and attendance menu entries only render if the corresponding module is installed (checked via `self.env['ir.module.module']` at controller level).

## Security

### Record Rules (group: `base.group_portal`)

| Model | Domain | Effect |
|---|---|---|
| `hr.employee` | `[('user_id', '=', user.id)]` | Employee sees only their own record |
| `hr.leave` | `[('employee_id.user_id', '=', user.id)]` | Employee sees only their own leaves |
| `hr.attendance` | `[('employee_id.user_id', '=', user.id)]` | Employee sees only their own attendance |

Record rules operate at the ORM/SQL level — they cannot be bypassed by URL manipulation. A query for another employee's data returns an empty recordset; the controller returns HTTP 404.

### Controller-level checks

Every controller route:
1. Verifies the user is authenticated (`request.env.user`)
2. Checks that `hr.employee` exists with `user_id = uid`
3. If no employee record found: redirects to `/my` with message "You do not have access to employee data. Please contact HR."

## Error Handling and Edge Cases

| Situation | Behaviour |
|---|---|
| Portal user with no linked `hr.employee` | Redirect to `/my` with informational message |
| `hr_holidays` not installed | Leaves menu entry hidden; `/my/employee/leaves` returns 404 |
| `hr_attendance` not installed | Attendance menu entry hidden; `/my/employee/attendance` returns 404 |
| Direct URL access to another employee's data | ORM record rule blocks query; controller returns 404 |
| Employee account deactivated in Odoo | Standard Odoo session invalidation applies; user is logged out |

## Testing Criteria

- A portal user linked to employee A cannot retrieve any data belonging to employee B (verify via direct URL and ORM query)
- HR invitation email is received and password creation flow completes successfully
- All three pages render correctly with real data when all optional modules are installed
- Pages degrade gracefully (no errors) when optional modules are absent
- Unauthenticated access to any `/my/employee/*` route redirects to login
