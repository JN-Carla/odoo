# OTP Portal Verification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a 6-digit OTP email verification step to the employee portal first-access flow, so employees verify ownership of their email before setting a password.

**Architecture:** Override `res.partner._get_signup_url()` to redirect employees to `/portal/verify/<token>` instead of the default Odoo signup URL. A new `hr.portal.otp` model stores the OTP code with expiry and attempt tracking. Three new HTTP routes handle code delivery, validation, and password setup.

**Tech Stack:** Odoo 18.0, Python 3, QWeb XML templates, `mail.template` for OTP email.

## Global Constraints

- Module: `addons/hr_portal_employee/`
- Odoo version: 18.0
- No new Python dependencies — only Odoo ORM and stdlib (`random`, `datetime`)
- OTP: 6 digits, valid 15 minutes, max 3 wrong attempts
- Password minimum: 8 characters
- All routes: `auth='public'`, `website=True`

---

### Task 1: `hr.portal.otp` model

**Files:**
- Create: `addons/hr_portal_employee/models/hr_portal_otp.py`
- Modify: `addons/hr_portal_employee/models/__init__.py`
- Modify: `addons/hr_portal_employee/security/ir.model.access.csv`

**Interfaces:**
- Produces:
  - `HrPortalOtp.generate_for_partner(partner, signup_token) → hr.portal.otp record`
  - `otp.is_valid_for_check() → bool` (not used, not verified, attempts < 3, not expired)
  - `otp.is_verified_for_password() → bool` (verified=True, used=False)
  - Fields: `code`, `expiry`, `used`, `verified`, `attempts`, `partner_id`, `signup_token`

- [ ] **Step 1: Write the failing test**

Create `addons/hr_portal_employee/tests/test_otp_model.py`:

```python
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
```

- [ ] **Step 2: Run test to confirm it fails**

```bash
python odoo-bin -c odoo.conf --test-enable --stop-after-init -d testdb \
  --test-tags /hr_portal_employee:TestHrPortalOtp
```

Expected: `AttributeError: 'hr.portal.otp' not found` or similar.

- [ ] **Step 3: Create `hr_portal_otp.py`**

```python
import random
from datetime import timedelta
from odoo import api, fields, models

_MAX_ATTEMPTS = 3
_VALIDITY_MINUTES = 15


class HrPortalOtp(models.Model):
    _name = 'hr.portal.otp'
    _description = 'Portal Employee OTP Verification'

    partner_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    code = fields.Char(required=True)
    expiry = fields.Datetime(required=True)
    used = fields.Boolean(default=False)
    verified = fields.Boolean(default=False)
    signup_token = fields.Char(required=True, index=True)
    attempts = fields.Integer(default=0)

    @api.model
    def generate_for_partner(self, partner, signup_token):
        self.search([('partner_id', '=', partner.id), ('used', '=', False)]).write({'used': True})
        return self.create({
            'partner_id': partner.id,
            'code': '%06d' % random.randint(0, 999999),
            'expiry': fields.Datetime.now() + timedelta(minutes=_VALIDITY_MINUTES),
            'signup_token': signup_token,
        })

    def is_valid_for_check(self):
        self.ensure_one()
        return (
            not self.used
            and not self.verified
            and self.attempts < _MAX_ATTEMPTS
            and fields.Datetime.now() <= self.expiry
        )

    def is_verified_for_password(self):
        self.ensure_one()
        return self.verified and not self.used
```

- [ ] **Step 4: Update `models/__init__.py`**

```python
from . import hr_employee
from . import hr_portal_otp
from . import portal_wizard
```

(Note: `res_partner` is added in Task 2 after that file is created.)

- [ ] **Step 5: Add ACL to `security/ir.model.access.csv`**

Add line at end of existing file:
```
access_hr_portal_otp_system,hr.portal.otp system,hr_portal_employee.model_hr_portal_otp,base.group_system,1,1,1,1
```

- [ ] **Step 6: Run tests to confirm they pass**

```bash
python odoo-bin -c odoo.conf --test-enable --stop-after-init -d testdb \
  --test-tags /hr_portal_employee:TestHrPortalOtp
```

Expected: 8 tests PASS.

- [ ] **Step 7: Commit**

```bash
git add addons/hr_portal_employee/models/hr_portal_otp.py \
        addons/hr_portal_employee/models/__init__.py \
        addons/hr_portal_employee/security/ir.model.access.csv \
        addons/hr_portal_employee/tests/test_otp_model.py
git commit -m "feat(hr_portal_employee): add hr.portal.otp model with generate/validate helpers"
```

---

### Task 2: Override `res.partner._get_signup_url` for employees

**Files:**
- Create: `addons/hr_portal_employee/models/res_partner.py`
- Modify: `addons/hr_portal_employee/models/__init__.py` (already updated in Task 1)

**Interfaces:**
- Consumes: `hr.employee` search by `user_id.partner_id`
- Produces: `res.partner._get_signup_url()` returns `/portal/verify/<token>` for employees, super() result for everyone else

- [ ] **Step 1: Write the failing test**

Add to `addons/hr_portal_employee/tests/test_otp_model.py`:

```python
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
```

- [ ] **Step 2: Run test to confirm it fails**

```bash
python odoo-bin -c odoo.conf --test-enable --stop-after-init -d testdb \
  --test-tags /hr_portal_employee:TestSignupUrlOverride
```

Expected: FAIL — `_get_signup_url` returns the default Odoo URL, not `/portal/verify/`.

- [ ] **Step 3: Create `models/res_partner.py`**

```python
from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def _get_signup_url(self):
        self.ensure_one()
        employee = self.env['hr.employee'].sudo().search(
            [('user_id.partner_id', '=', self.id)], limit=1
        )
        if not employee:
            return super()._get_signup_url()
        super()._get_signup_url()
        token = self.sudo().signup_token
        return '%s/portal/verify/%s' % (self.get_base_url(), token)
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
python odoo-bin -c odoo.conf --test-enable --stop-after-init -d testdb \
  --test-tags /hr_portal_employee:TestSignupUrlOverride
```

Expected: 2 tests PASS.

- [ ] **Step 5: Update `models/__init__.py`** to add `res_partner`

```python
from . import hr_employee
from . import hr_portal_otp
from . import portal_wizard
from . import res_partner
```

- [ ] **Step 6: Commit**

```bash
git add addons/hr_portal_employee/models/res_partner.py \
        addons/hr_portal_employee/models/__init__.py \
        addons/hr_portal_employee/tests/test_otp_model.py
git commit -m "feat(hr_portal_employee): redirect employee portal invite link to OTP verify route"
```

---

### Task 3: OTP email template

**Files:**
- Create: `addons/hr_portal_employee/data/mail_template_otp.xml`
- Modify: `addons/hr_portal_employee/__manifest__.py`

**Interfaces:**
- Produces: `ref('hr_portal_employee.mail_template_portal_otp')` — a `mail.template` on `res.partner` that reads `ctx.get('otp_code')` from context

- [ ] **Step 1: Create `data/mail_template_otp.xml`**

```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <data noupdate="1">
        <record id="mail_template_portal_otp" model="mail.template">
            <field name="name">Portal: OTP Verification Code</field>
            <field name="model_id" ref="base.model_res_partner"/>
            <field name="subject">O teu código de verificação</field>
            <field name="email_to">{{ object.email_formatted }}</field>
            <field name="body_html" type="html">
<table border="0" cellpadding="0" cellspacing="0" style="background-color:#FFFFFF;font-family:Verdana,Arial,sans-serif;color:#454748;width:100%;border-collapse:separate;">
<tr><td align="center">
<table border="0" cellpadding="0" cellspacing="0" width="590" style="padding:16px;background-color:#FFFFFF;border-collapse:separate;">
<tbody>
    <tr><td style="font-size:13px;padding:16px;">
        <p>Olá <t t-out="object.name or ''"/>,</p>
        <p>O teu código de verificação de acesso ao portal é:</p>
        <div style="margin:24px 0;text-align:center;">
            <span style="font-size:36px;font-weight:bold;letter-spacing:10px;color:#875A7B;">
                {{ ctx.get('otp_code', '') }}
            </span>
        </div>
        <p>Este código é válido durante <strong>15 minutos</strong>.</p>
        <p style="color:#888;">Se não pediste este código, ignora este email.</p>
    </td></tr>
</tbody>
</table>
</td></tr>
</table>
            </field>
            <field name="lang">{{ object.lang }}</field>
            <field name="auto_delete" eval="True"/>
        </record>
    </data>
</odoo>
```

- [ ] **Step 2: Update `__manifest__.py`**

```python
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
        'views/portal_my_home.xml',
        'views/portal_templates.xml',
        'views/otp_templates.xml',
    ],
    'installable': True,
    'license': 'LGPL-3',
}
```

- [ ] **Step 3: Verify template loads (manual)**

After module upgrade, go to **Definições → Técnico → Email → Templates** and search for "OTP Verification Code". It should appear.

- [ ] **Step 4: Commit**

```bash
git add addons/hr_portal_employee/data/mail_template_otp.xml \
        addons/hr_portal_employee/__manifest__.py
git commit -m "feat(hr_portal_employee): add OTP email template"
```

---

### Task 4: QWeb templates (3 pages)

**Files:**
- Create: `addons/hr_portal_employee/views/otp_templates.xml`

**Interfaces:**
- Consumes: context variables `token`, `partner_name`, `error`, `attempts_left` (from controller)
- Produces: 3 templates: `hr_portal_employee.otp_sent`, `hr_portal_employee.otp_invalid_token`, `hr_portal_employee.set_password`

- [ ] **Step 1: Create `views/otp_templates.xml`**

```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>

    <!-- Page shown after landing on /portal/verify/<token> -->
    <!-- Also used for error states (expired, max_attempts, wrong_code) -->
    <template id="otp_sent" name="OTP Verification">
        <t t-call="portal.portal_layout">
            <div class="container mt-5">
                <div class="row justify-content-center">
                    <div class="col-md-6">
                        <div class="card shadow-sm">
                            <div class="card-body p-4">
                                <h3 class="card-title mb-4">Verificação de identidade</h3>

                                <!-- Error: max attempts reached -->
                                <t t-if="error == 'max_attempts'">
                                    <div class="alert alert-danger">
                                        Demasiadas tentativas falhadas. O código foi invalidado.
                                    </div>
                                    <a t-attf-href="/portal/verify/{{ token }}" class="btn btn-primary">
                                        Receber novo código
                                    </a>
                                </t>

                                <!-- Error: code expired -->
                                <t t-elif="error == 'expired'">
                                    <div class="alert alert-warning">
                                        O código expirou.
                                    </div>
                                    <a t-attf-href="/portal/verify/{{ token }}" class="btn btn-primary">
                                        Receber novo código
                                    </a>
                                </t>

                                <!-- Normal flow: enter code -->
                                <t t-else="">
                                    <p>Enviámos um código de 6 dígitos para o teu email.</p>
                                    <t t-if="error == 'wrong_code'">
                                        <div class="alert alert-danger">
                                            Código incorreto.
                                            Tens ainda <strong><t t-esc="attempts_left"/></strong>
                                            tentativa(s).
                                        </div>
                                    </t>
                                    <form t-attf-action="/portal/verify/{{ token }}/check" method="post">
                                        <input type="hidden" name="csrf_token" t-att-value="request.csrf_token()"/>
                                        <div class="mb-3">
                                            <label class="form-label">Código de verificação</label>
                                            <input type="text" name="otp_code" class="form-control form-control-lg text-center"
                                                   maxlength="6" autocomplete="one-time-code"
                                                   inputmode="numeric" pattern="[0-9]{6}"
                                                   placeholder="000000" autofocus="autofocus"/>
                                        </div>
                                        <button type="submit" class="btn btn-primary w-100">
                                            Verificar
                                        </button>
                                    </form>
                                </t>

                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </t>
    </template>

    <!-- Invalid or expired invite link -->
    <template id="otp_invalid_token" name="OTP Invalid Token">
        <t t-call="portal.portal_layout">
            <div class="container mt-5">
                <div class="row justify-content-center">
                    <div class="col-md-6">
                        <div class="alert alert-danger">
                            <h4>Link inválido ou expirado</h4>
                            <p>Este link de convite não é válido. Contacta o administrador para receber um novo convite.</p>
                        </div>
                    </div>
                </div>
            </div>
        </t>
    </template>

    <!-- Set password page -->
    <template id="set_password" name="Define Password">
        <t t-call="portal.portal_layout">
            <div class="container mt-5">
                <div class="row justify-content-center">
                    <div class="col-md-6">
                        <div class="card shadow-sm">
                            <div class="card-body p-4">
                                <h3 class="card-title mb-4">Define a tua password</h3>

                                <t t-if="error == 'mismatch'">
                                    <div class="alert alert-danger">As passwords não coincidem.</div>
                                </t>
                                <t t-if="error == 'too_short'">
                                    <div class="alert alert-danger">A password deve ter pelo menos 8 caracteres.</div>
                                </t>

                                <form t-attf-action="/portal/set-password/{{ token }}" method="post">
                                    <input type="hidden" name="csrf_token" t-att-value="request.csrf_token()"/>
                                    <div class="mb-3">
                                        <label class="form-label">Password</label>
                                        <input type="password" name="password" class="form-control"
                                               minlength="8" required="required"/>
                                    </div>
                                    <div class="mb-3">
                                        <label class="form-label">Confirmar password</label>
                                        <input type="password" name="confirm_password" class="form-control"
                                               minlength="8" required="required"/>
                                    </div>
                                    <button type="submit" class="btn btn-primary w-100">
                                        Definir password
                                    </button>
                                </form>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </t>
    </template>

</odoo>
```

- [ ] **Step 2: Verify `otp_templates.xml` is listed in `__manifest__.py`**

Confirm `'views/otp_templates.xml'` appears in the `data` list (added in Task 3).

- [ ] **Step 3: Commit**

```bash
git add addons/hr_portal_employee/views/otp_templates.xml
git commit -m "feat(hr_portal_employee): add QWeb templates for OTP flow (sent, invalid, set-password)"
```

---

### Task 5: OTP controller

**Files:**
- Create: `addons/hr_portal_employee/controllers/otp.py`
- Modify: `addons/hr_portal_employee/controllers/__init__.py`

**Interfaces:**
- Consumes:
  - `hr.portal.otp.generate_for_partner(partner, token)` → otp record
  - `otp.is_valid_for_check()` → bool
  - `otp.is_verified_for_password()` → bool
  - `ref('hr_portal_employee.mail_template_portal_otp')` with context `{'otp_code': code}`
  - Templates: `hr_portal_employee.otp_sent`, `hr_portal_employee.otp_invalid_token`, `hr_portal_employee.set_password`
- Produces: routes `/portal/verify/<token>`, `/portal/verify/<token>/check`, `/portal/set-password/<token>`

- [ ] **Step 1: Write the failing controller tests**

Create `addons/hr_portal_employee/tests/test_otp_controller.py`:

```python
from unittest.mock import patch
from odoo import fields
from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install')
class TestOtpController(HttpCase):

    def setUp(self):
        super().setUp()
        portal_group = self.env.ref('base.group_portal')
        self.portal_user = self.env['res.users'].create({
            'name': 'OTP Test Employee',
            'login': 'otp_test@test.com',
            'email': 'otp_test@test.com',
            'password': 'temp_pass_123',
            'groups_id': [(6, 0, [portal_group.id])],
        })
        self.employee = self.env['hr.employee'].create({
            'name': 'OTP Test Employee',
            'user_id': self.portal_user.id,
        })
        self.partner = self.portal_user.partner_id
        self.partner.sudo().signup_prepare()
        self.token = self.partner.sudo().signup_token

    def _get_otp(self):
        return self.env['hr.portal.otp'].search([
            ('partner_id', '=', self.partner.id),
            ('used', '=', False),
        ], limit=1)

    def test_verify_landing_returns_200(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            res = self.url_open('/portal/verify/%s' % self.token)
        self.assertEqual(res.status_code, 200)

    def test_verify_landing_creates_otp_record(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        self.assertTrue(otp)
        self.assertEqual(len(otp.code), 6)

    def test_invalid_token_returns_200_with_error_page(self):
        res = self.url_open('/portal/verify/invalid_token_xyz')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Link inv', res.content)

    def _get_csrf(self, res):
        import re
        match = re.search(r'name="csrf_token" value="([^"]+)"', res.text)
        return match.group(1) if match else ''

    def test_wrong_code_increments_attempts(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            landing = self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        csrf = self._get_csrf(landing)
        self.url_open('/portal/verify/%s/check' % self.token,
                      data={'otp_code': '000000', 'csrf_token': csrf})
        otp.invalidate_recordset()
        self.assertEqual(otp.attempts, 1)

    def test_three_wrong_codes_invalidates_otp(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            landing = self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        csrf = self._get_csrf(landing)
        for _ in range(3):
            self.url_open('/portal/verify/%s/check' % self.token,
                          data={'otp_code': '000000', 'csrf_token': csrf})
        otp.invalidate_recordset()
        self.assertTrue(otp.used)

    def test_correct_code_sets_verified_and_redirects(self):
        with patch('odoo.addons.hr_portal_employee.controllers.otp.OtpPortalController._send_otp_email'):
            landing = self.url_open('/portal/verify/%s' % self.token)
        otp = self._get_otp()
        csrf = self._get_csrf(landing)
        res = self.url_open('/portal/verify/%s/check' % self.token,
                            data={'otp_code': otp.code, 'csrf_token': csrf})
        otp.invalidate_recordset()
        self.assertTrue(otp.verified)
        self.assertIn('/portal/set-password/%s' % self.token, res.url)

    def test_set_password_without_verified_otp_redirects(self):
        res = self.url_open('/portal/set-password/%s' % self.token)
        self.assertIn('/portal/verify/%s' % self.token, res.url)

    def test_set_password_get_shows_form(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, self.token)
        otp.verified = True
        res = self.url_open('/portal/set-password/%s' % self.token)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'password', res.content.lower())

    def test_password_mismatch_shows_error(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, self.token)
        otp.verified = True
        get_res = self.url_open('/portal/set-password/%s' % self.token)
        csrf = self._get_csrf(get_res)
        res = self.url_open('/portal/set-password/%s' % self.token,
                            data={'password': 'NewPass123', 'confirm_password': 'Different1', 'csrf_token': csrf})
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'n\xc3\xa3o coincidem', res.content)

    def test_password_too_short_shows_error(self):
        otp = self.env['hr.portal.otp'].generate_for_partner(self.partner, self.token)
        otp.verified = True
        get_res = self.url_open('/portal/set-password/%s' % self.token)
        csrf = self._get_csrf(get_res)
        res = self.url_open('/portal/set-password/%s' % self.token,
                            data={'password': 'abc', 'confirm_password': 'abc', 'csrf_token': csrf})
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'8 caracteres', res.content)
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
python odoo-bin -c odoo.conf --test-enable --stop-after-init -d testdb \
  --test-tags /hr_portal_employee:TestOtpController
```

Expected: import error or 404 on routes.

- [ ] **Step 3: Create `controllers/otp.py`**

```python
from odoo import fields, http
from odoo.http import request


class OtpPortalController(http.Controller):

    def _get_partner_by_token(self, token):
        return request.env['res.partner'].sudo().search(
            [('signup_token', '=', token)], limit=1
        )

    def _send_otp_email(self, partner, otp_code):
        template = request.env.ref('hr_portal_employee.mail_template_portal_otp')
        template.sudo().with_context(otp_code=otp_code).send_mail(partner.id, force_send=True)

    @http.route('/portal/verify/<string:token>', type='http', auth='public', website=True)
    def verify_otp_landing(self, token, **kwargs):
        partner = self._get_partner_by_token(token)
        if not partner:
            return request.render('hr_portal_employee.otp_invalid_token')

        otp = request.env['hr.portal.otp'].sudo().generate_for_partner(partner, token)
        self._send_otp_email(partner, otp.code)

        return request.render('hr_portal_employee.otp_sent', {
            'token': token,
            'partner_name': partner.name,
        })

    @http.route('/portal/verify/<string:token>/check', type='http', auth='public', website=True, methods=['POST'])
    def verify_otp_check(self, token, otp_code='', **kwargs):
        partner = self._get_partner_by_token(token)
        if not partner:
            return request.render('hr_portal_employee.otp_invalid_token')

        otp = request.env['hr.portal.otp'].sudo().search([
            ('partner_id', '=', partner.id),
            ('signup_token', '=', token),
            ('used', '=', False),
            ('verified', '=', False),
        ], limit=1)

        if not otp or fields.Datetime.now() > otp.expiry:
            if otp:
                otp.write({'used': True})
            return request.render('hr_portal_employee.otp_sent', {
                'token': token,
                'partner_name': partner.name,
                'error': 'expired',
            })

        if otp_code.strip() != otp.code:
            new_attempts = otp.attempts + 1
            otp.write({'attempts': new_attempts})
            if new_attempts >= 3:
                otp.write({'used': True})
                return request.render('hr_portal_employee.otp_sent', {
                    'token': token,
                    'partner_name': partner.name,
                    'error': 'max_attempts',
                })
            return request.render('hr_portal_employee.otp_sent', {
                'token': token,
                'partner_name': partner.name,
                'error': 'wrong_code',
                'attempts_left': 3 - new_attempts,
            })

        otp.write({'verified': True})
        return request.redirect('/portal/set-password/%s' % token)

    @http.route('/portal/set-password/<string:token>', type='http', auth='public', website=True, methods=['GET', 'POST'])
    def set_password(self, token, **kwargs):
        partner = self._get_partner_by_token(token)
        if not partner:
            return request.render('hr_portal_employee.otp_invalid_token')

        otp = request.env['hr.portal.otp'].sudo().search([
            ('partner_id', '=', partner.id),
            ('signup_token', '=', token),
            ('verified', '=', True),
            ('used', '=', False),
        ], limit=1)

        if not otp:
            return request.redirect('/portal/verify/%s' % token)

        if request.httprequest.method == 'GET':
            return request.render('hr_portal_employee.set_password', {
                'token': token,
                'partner_name': partner.name,
            })

        password = kwargs.get('password', '')
        confirm = kwargs.get('confirm_password', '')

        if len(password) < 8:
            return request.render('hr_portal_employee.set_password', {
                'token': token,
                'partner_name': partner.name,
                'error': 'too_short',
            })

        if password != confirm:
            return request.render('hr_portal_employee.set_password', {
                'token': token,
                'partner_name': partner.name,
                'error': 'mismatch',
            })

        users = partner.user_ids.filtered(lambda u: u.active)
        if not users:
            return request.redirect('/portal/verify/%s' % token)

        user = users[0].sudo()
        user.write({'password': password})
        otp.write({'used': True})
        partner.sudo().write({
            'signup_token': False,
            'signup_type': False,
            'signup_expiration': False,
        })

        request.session.authenticate(request.db, user.login, password)
        return request.redirect('/my/employee')
```

- [ ] **Step 4: Update `controllers/__init__.py`**

```python
from . import portal
from . import otp
```

- [ ] **Step 4b: Update `tests/__init__.py`** to include new test file

```python
from . import test_access
from . import test_controllers
from . import test_otp_model
from . import test_otp_controller
```

- [ ] **Step 5: Run tests**

```bash
python odoo-bin -c odoo.conf --test-enable --stop-after-init -d testdb \
  --test-tags /hr_portal_employee:TestOtpController
```

Expected: all tests PASS.

- [ ] **Step 6: Commit**

```bash
git add addons/hr_portal_employee/controllers/otp.py \
        addons/hr_portal_employee/controllers/__init__.py \
        addons/hr_portal_employee/tests/test_otp_controller.py
git commit -m "feat(hr_portal_employee): add OTP controller routes (verify, check, set-password)"
```

---

### Task 6: Upgrade module and manual end-to-end test

**Files:** none (verification only)

- [ ] **Step 1: Upgrade the module in Odoo**

Em Odoo: Apps → Employee Self-Service Portal → **Upgrade**

- [ ] **Step 2: Create a test employee with private email**

1. Vai a **Funcionários → Novo**
2. Preenche nome
3. Separador **Informação Privada** → **Private Email**: usa um email real que controles
4. Guarda

- [ ] **Step 3: Link employee to portal user and send invite**

1. No registo do funcionário, separador **Definições RH** → **Utilizador Relacionado** → cria novo utilizador portal
2. Vai a **Contactos** → encontra o contacto do funcionário
3. **Ação → Grant Portal Access** → confirma

- [ ] **Step 4: Verify invite email contains /portal/verify/ URL**

Abre o email recebido. O botão "Activate Account" deve apontar para `http://localhost:8069/portal/verify/<token>`.

- [ ] **Step 5: Complete the full flow**

1. Clica no link do email → página "Enviámos um código"
2. Verifica que recebeste o email com o código de 6 dígitos
3. Introduz o código → redirecionamento para "Define a tua password"
4. Define password (mínimo 8 caracteres) → redirecionamento para `/my/employee`
5. Confirma que estás autenticado e vês os dados do funcionário

- [ ] **Step 6: Commit final**

```bash
git add .
git commit -m "feat(hr_portal_employee): complete OTP first-access flow for portal employees"
```
