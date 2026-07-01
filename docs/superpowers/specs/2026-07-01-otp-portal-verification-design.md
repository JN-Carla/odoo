# OTP Portal Verification — Design Spec

**Date:** 2026-07-01
**Module:** `hr_portal_employee`
**Status:** Approved

---

## Objetivo

Adicionar verificação por OTP (código de 6 dígitos enviado por email) ao fluxo de primeiro acesso ao portal pelos funcionários. O funcionário só define a password após verificar que controla o endereço de email.

---

## Fluxo completo

```
Admin envia convite (email com link)
        ↓
Funcionário clica no link → /portal/verify/<token>
        ↓
Sistema gera OTP (6 dígitos, válido 15 min) e envia por email
Página mostra: "Enviámos um código para o teu email"
        ↓
Funcionário introduz o código → POST /portal/verify/<token>/check
        ↓
Código correto? → /portal/set-password/<token>
        ↓
Funcionário define password → utilizador portal criado/ativado
        ↓
Login automático → /my/employee
```

---

## Modelo de dados

### `hr.portal.otp`

| Campo | Tipo | Descrição |
|---|---|---|
| `partner_id` | Many2one `res.partner` | A quem pertence o OTP |
| `code` | Char | Código de 6 dígitos gerado aleatoriamente |
| `expiry` | Datetime | Data/hora de expiração (criação + 15 minutos) |
| `used` | Boolean | `True` após validação bem-sucedida |
| `signup_token` | Char | Token original do Odoo para continuar o fluxo após validação |
| `attempts` | Integer | Número de tentativas erradas (máximo 3) |
| `verified` | Boolean | `True` após o código ser validado com sucesso (permite acesso a set-password) |

**Regras:**
- Ao gerar novo OTP para o mesmo partner, os OTPs anteriores são invalidados (`used = True`)
- Máximo 3 tentativas erradas — após isso o OTP é invalidado
- Um OTP só pode ser usado uma vez

---

## Rotas

### `GET /portal/verify/<token>`
- Valida o token de convite do Odoo
- Se token inválido → página de erro "link inválido ou expirado"
- Se utilizador já tem password → redireciona para `/web/login`
- Gera OTP de 6 dígitos e guarda em `hr.portal.otp`
- Invalida OTPs anteriores do mesmo partner
- Envia email com o código
- Mostra página "código enviado para o teu email"

### `POST /portal/verify/<token>/check`
- Recebe o código introduzido pelo funcionário
- Valida: código correto + não expirado + não usado
- Código errado: incrementa tentativas, mostra erro (até 3 tentativas)
- Após 3 tentativas erradas: invalida OTP, mostra "demasiadas tentativas — pede novo código"
- Código expirado: mostra "código expirado" com botão para reenviar
- Código correto: marca como `used = True`, redireciona para `/portal/set-password/<token>`

### `GET + POST /portal/set-password/<token>`
- GET: mostra formulário para definir password (2 campos: password + confirmação)
- Valida que o OTP correspondente foi validado (senão redireciona para `/portal/verify/<token>`)
- POST: valida passwords coincidem e têm mínimo 8 caracteres
- Cria/ativa o utilizador portal com a password definida
- Faz login automático
- Redireciona para `/my/employee`

### Override do link de convite
- O email de convite do Odoo aponta para `/web/signup?token=xxx`
- Override do template de email `auth_signup.set_password_email` para apontar para `/portal/verify/<token>`

---

## Templates QWeb

| Template | Rota | Conteúdo |
|---|---|---|
| `otp_sent` | `/portal/verify/<token>` | Mensagem "código enviado", campo para introduzir código, botão submeter |
| `otp_check` | `/portal/verify/<token>/check` (erro) | Campo de código + mensagem de erro + tentativas restantes |
| `set_password` | `/portal/set-password/<token>` | Campos password + confirmação |

---

## Email OTP

**Assunto:** O teu código de verificação

**Corpo:**
> Olá [Nome],
>
> O teu código de verificação é:
>
> **[CÓDIGO]**
>
> Este código é válido durante 15 minutos.
> Se não pediste este código, ignora este email.

---

## Tratamento de erros

| Situação | Comportamento |
|---|---|
| Código errado | Mensagem de erro, tentativas restantes visíveis |
| 3 tentativas erradas | OTP invalidado, botão "reenviar código" |
| Código expirado | Mensagem "expirado", botão "reenviar código" |
| Código já usado | Redireciona para `/web/login` |
| Token inválido | Página de erro "link inválido ou expirado" |
| Utilizador já tem password | Redireciona para `/web/login` |
| Passwords não coincidem | Mensagem de erro no formulário |
| Password com menos de 8 caracteres | Mensagem de erro no formulário |

---

## Ficheiros a criar/modificar

**Novos:**
- `models/hr_portal_otp.py` — modelo `hr.portal.otp`
- `controllers/otp.py` — 3 rotas OTP
- `views/otp_templates.xml` — 3 templates QWeb
- `data/mail_template_otp.xml` — email template OTP
- `security/ir.model.access.csv` — atualizar com acesso ao novo modelo

**Modificados:**
- `models/__init__.py` — importar `hr_portal_otp`
- `controllers/__init__.py` — importar `otp`
- `__manifest__.py` — adicionar novos ficheiros de dados
- Override do template de email de convite do `auth_signup`
