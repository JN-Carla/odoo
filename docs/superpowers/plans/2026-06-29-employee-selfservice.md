# Employee Self-Service Portal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create the `hr_portal_employee` Odoo addon so employees can view their own personal data, leaves, and attendance via the Odoo portal using email-invitation authentication.

**Architecture:** New Odoo addon following the `*_portal` pattern. A `CustomerPortal` controller exposes three read-only routes (`/my/employee`, `/my/employee/leaves`, `/my/employee/attendance`). An ORM record rule for `base.group_portal` on `hr.employee` enforces data isolation. Leaves and attendance data for `hr_holidays`/`hr_attendance` is fetched via `sudo()` with explicit user-scoped domain, since portal users lack direct ACL access to those models.

**Tech Stack:** Python 3, Odoo 18 (ORM, HTTP routing, QWeb templates), XML (security rules, views), CSV (access rights).

## Global Constraints

- Odoo branch: 18.0
- Module lives at: `addons/hr_portal_employee/`
- Hard dependencies: `hr`, `portal`, `auth_signup`
- Optional runtime deps (NOT in `depends`): `hr_holidays`, `hr_attendance` — presence checked via `'hr.leave' in request.env.registry`
- All pages are read-only — no write/create/unlink permissions granted to portal users
- Record rule domain for `hr.employee` portal group: `[('user_id', '=', user.id)]`
- Test command: `python odoo-bin --test-enable -i hr_portal_employee -d <db> --stop-after-init --addons-path=addons,odoo/addons` (run from repo root `C:\Users\sales\Documents\GitHub\odoo`)
- License: LGPL-3

---

### Task 1: Module scaffold

**Files:**
- Create: `addons/hr_portal_employee/__manifest__.py`
- Create: `addons/hr_portal_employee/__init__.py`
- Create: `addons/hr_portal_employee/controllers/__init__.py`
- Create: `addons/hr_portal_employee/models/__init__.py`
- Create: `addons/hr_portal_employee/tests/__init__.py`

**Interfaces:**
- Produces: installable Odoo module skeleton; all subsequent tasks add files into this structure

- [ ] **Step 1: Create `__manifest__.py`**

```python
# addons/hr_portal_employee/__manifest__.py
{
    'name': 'Employee Self-Service Portal',
    'version': '1.0',
    'category': 'Human Resources',
    'summary': 'Employees view their own data via the Odoo portal',
    'depends': ['hr', 'portal', 'auth_signup'],
    'data': [
        'security/ir.model.access.csv',
        'security/hr_portal_security.xml',
        'views/portal_my_home.xml',
        'views/portal_templates.xml',
    ],
    'installable': True,
    'license': 'LGPL-3',
}
```

- [ ] **Step 2: Create remaining scaffold files**

`addons/hr_portal_employee/__init__.py`:
```python
from . import controllers
from . import models
```

`addons/hr_portal_employee/controllers/__init__.py`:
```python
from . import portal
```

`addons/hr_portal_employee/models/__init__.py`:
```python
from . import hr_employee
```

`addons/hr_portal_employee/tests/__init__.py`:
```python
from . import test_access
from . import test_controllers
```

- [ ] **Step 3: Commit**

```bash
git add addons/hr_portal_employee/
git commit -m "feat(hr_portal_employee): scaffold module"
```

---

### Task 2: Security — ACL and record rule for `hr.employee`

**Files:**
- Create: `addons/hr_portal_employee/security/ir.model.access.csv`
- Create: `addons/hr_portal_employee/security/hr_portal_security.xml`
- Create: `addons/hr_portal_employee/tests/test_access.py`
- Create: `addons/hr_portal_employee/models/hr_employee.py` (stub to satisfy `__init__.py`)

**Interfaces:**
- Consumes: `hr.model_hr_employee` external ID (from `hr` module), `base.group_portal` group
- Produces: `hr_portal_employee.hr_employee_portal_rule` record rule; portal users can read `hr.employee` records where `user_id = uid`

- [ ] **Step 1: Create stub model file** (required so `models/__init__.py` import succeeds)

`addons/hr_portal_employee/models/hr_employee.py`:
```python
from odoo import models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'
```

- [ ] **Step 2: Write the failing test**

`addons/hr_portal_employee/tests/test_access.py`:
```python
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
```

- [ ] **Step 3: Run test to verify it fails**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee.TestEmployeePortalAccess
```

Expected: FAIL — portal user can currently read all employee records (no record rule yet)

- [ ] **Step 4: Create `security/ir.model.access.csv`**

```csv
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_hr_employee_portal,hr.employee.portal,hr.model_hr_employee,base.group_portal,1,0,0,0
```

- [ ] **Step 5: Create `security/hr_portal_security.xml`**

```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <data noupdate="1">
        <record id="hr_employee_portal_rule" model="ir.rule">
            <field name="name">Employee: portal users see only own record</field>
            <field name="model_id" ref="hr.model_hr_employee"/>
            <field name="domain_force">[('user_id', '=', user.id)]</field>
            <field name="perm_read" eval="True"/>
            <field name="perm_write" eval="False"/>
            <field name="perm_create" eval="False"/>
            <field name="perm_unlink" eval="False"/>
            <field name="groups" eval="[(4, ref('base.group_portal'))]"/>
        </record>
    </data>
</odoo>
```

- [ ] **Step 6: Run test to verify it passes**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee.TestEmployeePortalAccess
```

Expected: PASS — all three access tests green

- [ ] **Step 7: Commit**

```bash
git add addons/hr_portal_employee/
git commit -m "feat(hr_portal_employee): add ACL and record rule for hr.employee portal access"
```

---

### Task 3: Controller + personal data page

**Files:**
- Create: `addons/hr_portal_employee/controllers/portal.py`
- Create: `addons/hr_portal_employee/views/portal_my_home.xml`
- Create: `addons/hr_portal_employee/views/portal_templates.xml`
- Create: `addons/hr_portal_employee/tests/test_controllers.py`

**Interfaces:**
- Consumes: `hr_employee_portal_rule` (Task 2), `portal.portal_layout` template, `portal.portal_my_home` template, `portal.portal_docs_entry` template
- Produces:
  - `GET /my/employee` → 200 with employee data, or redirect to `/my` if no linked employee
  - `EmployeePortal._get_employee()` → `hr.employee` recordset (single record or empty)
  - Template `hr_portal_employee.portal_my_employee`
  - Template `hr_portal_employee.portal_my_home_employee` (home card)

- [ ] **Step 1: Write the failing controller tests**

`addons/hr_portal_employee/tests/test_controllers.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee.TestEmployeePortalController
```

Expected: FAIL — routes do not exist yet

- [ ] **Step 3: Create the controller**

`addons/hr_portal_employee/controllers/portal.py`:
```python
from odoo import http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class EmployeePortal(CustomerPortal):

    def _get_employee(self):
        return request.env['hr.employee'].search(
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
            'employee': employee,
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
        leave_types = request.env['hr.leave.type'].with_context(
            employee_id=employee.id
        ).sudo().search([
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

    @http.route('/my/employee/attendance', type='http', auth='user', website=True)
    def portal_my_employee_attendance(self, **kwargs):
        employee = self._get_employee()
        if not employee or not self._is_module_installed('hr_attendance'):
            return request.not_found()
        from datetime import datetime, timedelta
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
```

- [ ] **Step 4: Create the portal home card**

`addons/hr_portal_employee/views/portal_my_home.xml`:
```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <template id="portal_my_home_employee" name="My Employee Data"
              inherit_id="portal.portal_my_home" customize_show="False" priority="30">
        <xpath expr="//div[@id='portal_common_category']" position="before">
            <div class="o_portal_category row g-2 mt-3" id="portal_hr_employee_category">
                <t t-call="portal.portal_docs_entry">
                    <t t-set="title">My Data</t>
                    <t t-set="url" t-value="'/my/employee'"/>
                    <t t-set="config_card" t-value="True"/>
                </t>
            </div>
        </xpath>
    </template>
</odoo>
```

- [ ] **Step 5: Create the personal data QWeb template**

`addons/hr_portal_employee/views/portal_templates.xml`:
```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>

    <!-- Personal data page -->
    <template id="portal_my_employee" name="My Employee Data">
        <t t-call="portal.portal_layout">
            <div class="container mt-4">
                <div class="row">
                    <div class="col-12">
                        <h2 class="mb-4">My Data</h2>
                    </div>
                </div>

                <!-- Navigation tabs -->
                <div class="row mb-4">
                    <div class="col-12">
                        <ul class="nav nav-tabs">
                            <li class="nav-item">
                                <a class="nav-link active" href="/my/employee">Personal Information</a>
                            </li>
                            <li t-if="show_leaves" class="nav-item">
                                <a class="nav-link" href="/my/employee/leaves">Time Off</a>
                            </li>
                            <li t-if="show_attendance" class="nav-item">
                                <a class="nav-link" href="/my/employee/attendance">Attendance</a>
                            </li>
                        </ul>
                    </div>
                </div>

                <!-- Personal info card -->
                <div class="row">
                    <div class="col-md-3 mb-4">
                        <img t-attf-src="/web/image/hr.employee/#{employee.id}/image_128"
                             class="img img-fluid rounded-circle"
                             alt="Employee Photo"/>
                    </div>
                    <div class="col-md-9">
                        <table class="table table-borderless">
                            <tr>
                                <th class="w-25">Name</th>
                                <td><t t-out="employee.name"/></td>
                            </tr>
                            <tr>
                                <th>Job Title</th>
                                <td><t t-out="employee.job_title or '-'"/></td>
                            </tr>
                            <tr>
                                <th>Department</th>
                                <td><t t-out="employee.department_id.name or '-'"/></td>
                            </tr>
                            <tr>
                                <th>Work Email</th>
                                <td><t t-out="employee.work_email or '-'"/></td>
                            </tr>
                            <tr>
                                <th>Work Phone</th>
                                <td><t t-out="employee.work_phone or '-'"/></td>
                            </tr>
                            <tr>
                                <th>Work Location</th>
                                <td><t t-out="employee.work_location_id.name or '-'"/></td>
                            </tr>
                        </table>
                    </div>
                </div>
            </div>
        </t>
    </template>

</odoo>
```

- [ ] **Step 6: Run tests to verify they pass**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee.TestEmployeePortalController
```

Expected: PASS — all three controller tests green

- [ ] **Step 7: Commit**

```bash
git add addons/hr_portal_employee/
git commit -m "feat(hr_portal_employee): add personal data page at /my/employee"
```

---

### Task 4: Leaves page (`/my/employee/leaves`)

**Files:**
- Modify: `addons/hr_portal_employee/views/portal_templates.xml` (add leaves template)
- Modify: `addons/hr_portal_employee/tests/test_controllers.py` (add leaves tests)

**Interfaces:**
- Consumes: `EmployeePortal.portal_my_employee_leaves()` route (Task 3), `hr.leave` model (optional), `hr.leave.type` model (optional)
- Produces: Template `hr_portal_employee.portal_my_employee_leaves`; graceful 404 when `hr_holidays` absent

- [ ] **Step 1: Add leaves tests to `test_controllers.py`**

Add these methods inside `TestEmployeePortalController`:

```python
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
```

- [ ] **Step 2: Run tests to verify new tests fail**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee.TestEmployeePortalController
```

Expected: FAIL on the new leaves tests — template `portal_my_employee_leaves` does not exist yet

- [ ] **Step 3: Add leaves template to `portal_templates.xml`**

Add this template after the `portal_my_employee` closing `</template>` tag:

```xml
    <!-- Leaves page -->
    <template id="portal_my_employee_leaves" name="My Time Off">
        <t t-call="portal.portal_layout">
            <div class="container mt-4">
                <div class="row">
                    <div class="col-12">
                        <h2 class="mb-4">My Data</h2>
                    </div>
                </div>

                <!-- Navigation tabs -->
                <div class="row mb-4">
                    <div class="col-12">
                        <ul class="nav nav-tabs">
                            <li class="nav-item">
                                <a class="nav-link" href="/my/employee">Personal Information</a>
                            </li>
                            <li class="nav-item">
                                <a class="nav-link active" href="/my/employee/leaves">Time Off</a>
                            </li>
                            <li t-if="show_attendance" class="nav-item">
                                <a class="nav-link" href="/my/employee/attendance">Attendance</a>
                            </li>
                        </ul>
                    </div>
                </div>

                <!-- Leave balances -->
                <div t-if="leave_types" class="row mb-4">
                    <div class="col-12">
                        <h4>Available Balance</h4>
                        <div class="row">
                            <t t-foreach="leave_types" t-as="lt">
                                <div class="col-md-3 mb-3">
                                    <div class="card text-center">
                                        <div class="card-body">
                                            <h5 class="card-title"><t t-out="lt.name"/></h5>
                                            <p class="card-text display-6">
                                                <t t-out="lt.virtual_remaining_leaves"/>
                                            </p>
                                            <small class="text-muted">days remaining</small>
                                        </div>
                                    </div>
                                </div>
                            </t>
                        </div>
                    </div>
                </div>

                <!-- Leave requests table -->
                <div class="row">
                    <div class="col-12">
                        <h4>My Leave Requests</h4>
                        <t t-if="not leaves">
                            <p class="text-muted">No leave requests found.</p>
                        </t>
                        <t t-else="">
                            <table class="table table-striped">
                                <thead>
                                    <tr>
                                        <th>Type</th>
                                        <th>From</th>
                                        <th>To</th>
                                        <th>Days</th>
                                        <th>Status</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    <t t-foreach="leaves" t-as="leave">
                                        <tr>
                                            <td><t t-out="leave.holiday_status_id.name"/></td>
                                            <td><t t-out="leave.date_from.strftime('%d/%m/%Y')"/></td>
                                            <td><t t-out="leave.date_to.strftime('%d/%m/%Y')"/></td>
                                            <td><t t-out="leave.number_of_days"/></td>
                                            <td>
                                                <span t-attf-class="badge #{
                                                    'bg-success' if leave.state == 'validate' else
                                                    'bg-danger' if leave.state == 'refuse' else
                                                    'bg-warning text-dark'}">
                                                    <t t-out="leave.state_selection_display if hasattr(leave, 'state_selection_display') else leave.state"/>
                                                </span>
                                            </td>
                                        </tr>
                                    </t>
                                </tbody>
                            </table>
                        </t>
                    </div>
                </div>
            </div>
        </t>
    </template>
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee.TestEmployeePortalController
```

Expected: PASS — leaves tests skip or pass depending on whether `hr_holidays` is installed

- [ ] **Step 5: Commit**

```bash
git add addons/hr_portal_employee/
git commit -m "feat(hr_portal_employee): add leaves page at /my/employee/leaves"
```

---

### Task 5: Attendance page (`/my/employee/attendance`)

**Files:**
- Modify: `addons/hr_portal_employee/views/portal_templates.xml` (add attendance template)
- Modify: `addons/hr_portal_employee/tests/test_controllers.py` (add attendance tests)

**Interfaces:**
- Consumes: `EmployeePortal.portal_my_employee_attendance()` route (Task 3), `hr.attendance` model (optional)
- Produces: Template `hr_portal_employee.portal_my_employee_attendance`; graceful 404 when `hr_attendance` absent

- [ ] **Step 1: Add attendance tests to `test_controllers.py`**

Add these methods inside `TestEmployeePortalController`:

```python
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
```

- [ ] **Step 2: Run tests to verify new tests fail**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee.TestEmployeePortalController
```

Expected: FAIL — template `portal_my_employee_attendance` does not exist yet

- [ ] **Step 3: Add attendance template to `portal_templates.xml`**

Add this template after the `portal_my_employee_leaves` closing `</template>` tag, before the closing `</odoo>`:

```xml
    <!-- Attendance page -->
    <template id="portal_my_employee_attendance" name="My Attendance">
        <t t-call="portal.portal_layout">
            <div class="container mt-4">
                <div class="row">
                    <div class="col-12">
                        <h2 class="mb-4">My Data</h2>
                    </div>
                </div>

                <!-- Navigation tabs -->
                <div class="row mb-4">
                    <div class="col-12">
                        <ul class="nav nav-tabs">
                            <li class="nav-item">
                                <a class="nav-link" href="/my/employee">Personal Information</a>
                            </li>
                            <li t-if="show_leaves" class="nav-item">
                                <a class="nav-link" href="/my/employee/leaves">Time Off</a>
                            </li>
                            <li class="nav-item">
                                <a class="nav-link active" href="/my/employee/attendance">Attendance</a>
                            </li>
                        </ul>
                    </div>
                </div>

                <!-- Attendance table (last 30 days) -->
                <div class="row">
                    <div class="col-12">
                        <h4>Attendance — Last 30 Days</h4>
                        <t t-if="not attendances">
                            <p class="text-muted">No attendance records found for the last 30 days.</p>
                        </t>
                        <t t-else="">
                            <table class="table table-striped">
                                <thead>
                                    <tr>
                                        <th>Date</th>
                                        <th>Check In</th>
                                        <th>Check Out</th>
                                        <th>Hours Worked</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    <t t-foreach="attendances" t-as="att">
                                        <tr>
                                            <td><t t-out="att.check_in.strftime('%d/%m/%Y')"/></td>
                                            <td><t t-out="att.check_in.strftime('%H:%M')"/></td>
                                            <td>
                                                <t t-if="att.check_out">
                                                    <t t-out="att.check_out.strftime('%H:%M')"/>
                                                </t>
                                                <t t-else="">
                                                    <span class="badge bg-warning text-dark">In progress</span>
                                                </t>
                                            </td>
                                            <td>
                                                <t t-if="att.worked_hours">
                                                    <t t-out="'%.1f h' % att.worked_hours"/>
                                                </t>
                                                <t t-else="">—</t>
                                            </td>
                                        </tr>
                                    </t>
                                </tbody>
                            </table>
                        </t>
                    </div>
                </div>
            </div>
        </t>
    </template>
```

- [ ] **Step 4: Run full test suite to verify all tests pass**

```bash
python odoo-bin --test-enable -i hr_portal_employee -d odoo_test --stop-after-init \
  --addons-path=addons,odoo/addons \
  --test-tags hr_portal_employee
```

Expected: PASS — all tests in `TestEmployeePortalAccess` and `TestEmployeePortalController` pass or skip

- [ ] **Step 5: Commit**

```bash
git add addons/hr_portal_employee/
git commit -m "feat(hr_portal_employee): add attendance page at /my/employee/attendance"
```

---

## Self-Review

**Spec coverage check:**

| Spec requirement | Covered by |
|---|---|
| Personal data: name, photo, job title, department, work email, phone, work location | Task 3 template |
| Leave requests + balances (when hr_holidays installed) | Task 4 template + controller |
| Attendance history last 30 days (when hr_attendance installed) | Task 5 template + controller |
| Email invitation flow | `auth_signup` built-in — no code needed; covered by `depends` |
| Portal user sees only own employee (record rule) | Task 2 security + test |
| Redirect to `/my` if no linked employee | Task 3 controller + test |
| 404 if optional module not installed | Task 4/5 controller + test |
| Unauthenticated redirects to login | Task 3 test (Odoo handles via `auth='user'`) |

**Placeholder scan:** None found.

**Type consistency:** `_get_employee()` returns `hr.employee` recordset; all three routes call it consistently. `_is_module_installed(name)` returns bool; all `show_leaves`/`show_attendance` template vars are bool. No inconsistencies.
