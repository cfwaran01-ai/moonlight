"""Online approval boundary; native Odoo performs all invoice/payment accounting."""
import hashlib
import hmac
import math
import re
import secrets
from contextvars import ContextVar
from datetime import timedelta

from odoo import api, Command, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

# Never accept a context flag from RPC as proof of administrator approval.
_APPROVAL = ContextVar("moonlight_credit_approval", default=None)
_FINAL = ("paid", "done", "invoiced")
_ITERATIONS = 600_000


def _hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), _ITERATIONS).hex()


def _matches(pin, value):
    if not value:
        return False
    salt, digest = value.split(":", 1)
    return hmac.compare_digest(_hash_pin(pin, salt), digest)


class ResUsers(models.Model):
    _inherit = "res.users"

    moonlight_credit_pin_hash = fields.Char(copy=False, groups="base.group_system")

    @api.model
    def _moonlight_pin_is_employee_pin(self, pin):
        return bool(self.env["hr.employee"].sudo().with_context(active_test=False).search_count([
            ("pin", "=", pin), ("company_id", "in", self.env.companies.ids),
        ], limit=1))


class CreditPinWizard(models.TransientModel):
    _name = "moonlight.credit.pin.wizard"
    _description = "Configure own administrator approval PIN"

    pin = fields.Char(required=True)
    confirm_pin = fields.Char(required=True)

    @api.model
    def _encode(self, vals):
        user = self.env.user
        if not user.has_group("base.group_system"):
            raise AccessError(_("Only system administrators may enroll approval PINs."))
        pin = vals.get("pin") or ""
        if not re.fullmatch(r"[0-9]{6,12}", pin) or pin != vals.get("confirm_pin"):
            raise ValidationError(_("Enter the same 6–12 digit approval PIN twice."))
        users = self.env["res.users"]
        if users._moonlight_pin_is_employee_pin(pin):
            raise ValidationError(_("Choose a PIN different from every ordinary employee POS PIN."))
        admins = users.sudo().search([("id", "!=", user.id), ("active", "=", True)])
        if any(_matches(pin, admin.moonlight_credit_pin_hash) for admin in admins):
            raise ValidationError(_("Choose a unique approval PIN."))
        salt = secrets.token_hex(16)
        # Even a saved but abandoned transient must not contain a plaintext PIN.
        return dict(vals, pin=salt + ":" + _hash_pin(pin, salt), confirm_pin="verified")

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._encode(vals) for vals in vals_list])

    def write(self, vals):
        if {"pin", "confirm_pin"} & vals.keys():
            vals = self._encode(vals)
        return super().write(vals)

    def action_set_pin(self):
        self.ensure_one()
        if not self.env.user.has_group("base.group_system") or self.create_uid != self.env.user:
            raise AccessError(_("Only the enrolling administrator can set their approval PIN."))
        self.env.user.sudo().moonlight_credit_pin_hash = self.pin
        self.unlink()
        return {"type": "ir.actions.act_window_close"}


class PosConfig(models.Model):
    _inherit = "pos.config"

    moonlight_credit_enabled = fields.Boolean(copy=False, readonly=True)
    moonlight_credit_method_id = fields.Many2one("pos.payment.method", copy=False, readonly=True)

    def action_enable_moonlight_credit(self):
        self.ensure_one()
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Administrator access required."))
        if self.current_session_id:
            raise UserError(_("Close this register's session normally before enabling Customer Credit."))
        if not self.invoice_journal_id:
            raise UserError(_("Configure a sales invoice journal first."))
        method = self.moonlight_credit_method_id
        if not method:
            method = self.env["pos.payment.method"].create({
                "name": "Customer Credit / Invoice", "company_id": self.company_id.id,
                "journal_id": False, "split_transactions": True,
                "moonlight_credit_protected": True,
            })
        if method.type != "pay_later" or not method.split_transactions:
            raise UserError(_("The credit payment method must be a customer account without a cash or bank journal."))
        self.write({
            "payment_method_ids": [Command.link(method.id)],
            "moonlight_credit_enabled": True, "moonlight_credit_method_id": method.id,
        })

    def write(self, vals):
        if {"moonlight_credit_enabled", "moonlight_credit_method_id"} & vals.keys():
            if not self.env.user.has_group("base.group_system"):
                raise AccessError(_("Administrator access required."))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        if any({"moonlight_credit_enabled", "moonlight_credit_method_id"} & v.keys() for v in vals_list):
            if not self.env.user.has_group("base.group_system"):
                raise AccessError(_("Administrator access required."))
        return super().create(vals_list)

    @api.model
    def _load_pos_data_fields(self, config):
        fields_list = super()._load_pos_data_fields(config)
        return list(dict.fromkeys([*fields_list, "moonlight_credit_enabled"])) if fields_list else fields_list


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    moonlight_credit_protected = fields.Boolean(copy=False, groups="base.group_system")

    @api.model_create_multi
    def create(self, vals_list):
        if any("moonlight_credit_protected" in v for v in vals_list) and not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Administrator access required."))
        return super().create(vals_list)

    def write(self, vals):
        if "moonlight_credit_protected" in vals or (
            {"journal_id", "split_transactions", "company_id"} & vals.keys()
            and self.sudo().filtered("moonlight_credit_protected")
        ):
            if not self.env.user.has_group("base.group_system"):
                raise AccessError(_("Administrator access required."))
        return super().write(vals)


class PosSession(models.Model):
    _inherit = "pos.session"

    moonlight_credit_attempts = fields.Integer(copy=False, groups="base.group_system")
    moonlight_credit_blocked_until = fields.Datetime(copy=False, groups="base.group_system")


class CreditApproval(models.Model):
    _name = "moonlight.credit.approval"
    _description = "POS credit administrator approval"
    _order = "create_date desc, id desc"

    order_id = fields.Many2one("pos.order", required=True, ondelete="restrict")
    invoice_id = fields.Many2one("account.move", required=True, ondelete="restrict")
    administrator_id = fields.Many2one("res.users", required=True, ondelete="restrict")
    operator_id = fields.Many2one("res.users", required=True, ondelete="restrict")
    employee_id = fields.Many2one("hr.employee")
    partner_id = fields.Many2one("res.partner", required=True, ondelete="restrict")
    company_id = fields.Many2one("res.company", required=True)
    session_id = fields.Many2one("pos.session", required=True, ondelete="restrict")
    currency_id = fields.Many2one("res.currency", required=True)
    amount = fields.Monetary(required=True)

    _order_unique = models.Constraint("UNIQUE(order_id)", "An order can only be approved once.")
    _invoice_unique = models.Constraint("UNIQUE(invoice_id)", "An invoice can only be approved once.")


class PosOrder(models.Model):
    _inherit = "pos.order"

    def _moonlight_credit_required(self):
        self.ensure_one()
        return any(p.payment_method_id.sudo().moonlight_credit_protected or (
            self.config_id.moonlight_credit_enabled and p.payment_method_id.type == "pay_later"
        ) for p in self.payment_ids)

    def _moonlight_has_approval(self):
        self.ensure_one()
        return bool(self.env["moonlight.credit.approval"].sudo().search_count(
            [("order_id", "=", self.id)], limit=1))

    def _moonlight_trusted(self):
        self.ensure_one()
        scope = _APPROVAL.get()
        return bool(scope and scope["cr"] is self.env.cr and scope["uuid"] == self.uuid
                    and scope["session"] == self.session_id.id)

    def _moonlight_require_approval(self, allow_existing=False):
        for order in self:
            if order._moonlight_credit_required() and not order._moonlight_trusted():
                if not (allow_existing and order._moonlight_has_approval()):
                    raise AccessError(_("Customer credit requires online administrator approval."))

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.filtered(lambda o: o.state in _FINAL)._moonlight_require_approval()
        return orders

    def write(self, vals):
        material = {"payment_ids", "lines", "partner_id", "session_id", "company_id", "account_move",
                    "to_invoice", "amount_total", "amount_paid", "amount_tax", "amount_return", "uuid"}
        if material & vals.keys():
            self.filtered(lambda o: o.state in _FINAL)._moonlight_require_approval()
        result = super().write(vals)
        if material & vals.keys() or "state" in vals:
            self.filtered(lambda o: o.state in _FINAL)._moonlight_require_approval(
                allow_existing=not bool(material & vals.keys()))
        return result

    def action_pos_order_paid(self):
        self._moonlight_require_approval()
        return super().action_pos_order_paid()

    def action_pos_order_invoice(self):
        self._moonlight_require_approval(allow_existing=True)
        return super().action_pos_order_invoice()

    def _process_saved_order(self, draft):
        self.ensure_one()
        if draft or not self._moonlight_credit_required():
            return super()._process_saved_order(draft)
        self._moonlight_require_approval()
        scope = _APPROVAL.get()
        self._compute_prices()
        currency = self.currency_id
        if (not self.partner_id or self.partner_id.id != scope["partner"]
                or self.company_id.id != scope["company"] or self.is_refund
                or currency.compare_amounts(self.amount_total, 0) <= 0
                or currency.compare_amounts(self.amount_total, scope["amount"]) != 0
                or len(self.payment_ids) != 1
                or self.payment_ids.payment_method_id not in self.config_id.payment_method_ids
                or self.payment_ids.payment_method_id.type != "pay_later"
                or currency.compare_amounts(self.amount_paid, self.amount_total) != 0
                or self.amount_return or not self.config_id.invoice_journal_id):
            raise ValidationError(_("Credit requires one customer, one full credit payment, and an unchanged positive order total."))
        self.to_invoice = True
        result = super()._process_saved_order(draft)
        invoice = self.account_move.sudo()
        if (not invoice or invoice.state != "posted" or invoice.move_type != "out_invoice"
                or currency.compare_amounts(invoice.amount_residual, self.amount_total) != 0
                or self.payment_ids.account_move_id):
            raise ValidationError(_("The unpaid customer invoice could not be verified. Nothing was finalized."))
        self.env["moonlight.credit.approval"].sudo().create({
            "order_id": self.id, "invoice_id": invoice.id,
            "administrator_id": scope["administrator"], "operator_id": self.env.uid,
            "employee_id": self.employee_id.id, "partner_id": self.partner_id.id,
            "company_id": self.company_id.id, "session_id": self.session_id.id,
            "currency_id": currency.id, "amount": self.amount_total,
        })
        return result

    @api.model
    def _moonlight_session(self, session_id, partner_id):
        if not self.env.user.has_group("point_of_sale.group_pos_user"):
            raise AccessError(_("POS access required."))
        if not isinstance(session_id, int) or not isinstance(partner_id, int):
            raise UserError(_("An existing register and customer are required."))
        session = self.env["pos.session"].browse(session_id).exists()
        partner = self.env["res.partner"].browse(partner_id).exists()
        if not session or not partner:
            raise UserError(_("An existing register and customer are required."))
        session.check_access("read")
        partner.check_access("read")
        if (session.company_id not in self.env.companies
                or partner.company_id and partner.company_id != session.company_id
                or not session.config_id.moonlight_credit_enabled):
            raise AccessError(_("Credit is not available for this register or customer."))
        return session, partner

    @api.model
    def moonlight_credit_summary(self, session_id, partner_id):
        session, partner = self._moonlight_session(session_id, partner_id)
        commercial = partner.commercial_partner_id
        company = session.company_id
        # Limit privileged accounting reads to the selected customer and session company.
        moves = self.env["account.move"].sudo().with_company(company).search([
            ("company_id", "=", company.id), ("commercial_partner_id", "=", commercial.id),
            ("move_type", "in", ["out_invoice", "out_refund"]), ("state", "=", "posted"),
        ], order="invoice_date desc, id desc", limit=10)
        receivables = self.env["account.move.line"].sudo().with_company(company).search([
            ("company_id", "=", company.id), ("parent_state", "=", "posted"),
            ("partner_id", "=", commercial.id), ("account_id.account_type", "=", "asset_receivable"),
            ("reconciled", "=", False),
        ])
        return {
            "balance": company.currency_id.round(sum(receivables.mapped("amount_residual"))),
            "currency": company.currency_id.name,
            "invoices": [{
                "name": m.name, "date": fields.Date.to_string(m.invoice_date),
                "total": m.amount_total, "residual": m.amount_residual,
                "currency": m.currency_id.name, "state": m.payment_state,
                "payments": [{
                    "date": str(p.get("date") or ""),
                    "amount": p.get("amount"),
                    "label": p.get("journal_name") or p.get("ref") or "",
                } for p in (m.invoice_payments_widget or {}).get("content", [])],
            } for m in moves],
        }

    @api.model
    def moonlight_credit_checkout(self, payload, pin):
        """Only synchronous online entry point; core sync handles idempotency and accounting."""
        session, partner = self._moonlight_session(payload.get("session_id"), payload.get("partner_id"))
        uuid = payload.get("uuid")
        amount = payload.get("amount_total")
        if not isinstance(uuid, str) or not uuid or len(uuid) > 128 or not isinstance(amount, (float, int)) or not math.isfinite(amount):
            raise ValidationError(_("Invalid credit request."))
        # Serialize concurrent attempts, including lost-response retries.
        self.env.cr.execute("SELECT id FROM pos_session WHERE id = %s FOR UPDATE", (session.id,))
        session.invalidate_recordset()
        existing = self.search([("uuid", "=", uuid)], limit=1)
        if existing and existing.state in _FINAL:
            approval = self.env["moonlight.credit.approval"].sudo().search([("order_id", "=", existing.id)], limit=1)
            if (not approval or approval.session_id != session or approval.partner_id != partner
                    or existing.currency_id.compare_amounts(approval.amount, amount) != 0):
                raise AccessError(_("This order reference is already in use."))
            return {"data": existing.read_pos_data([], session.config_id)}
        if session.state != "opened" or session.config_id.current_session_id != session:
            raise UserError(_("Credit requires the currently open register session."))
        if existing and existing.session_id != session:
            raise AccessError(_("The draft belongs to another register session."))
        privileged = session.sudo()
        now = fields.Datetime.now()
        if privileged.moonlight_credit_blocked_until and privileged.moonlight_credit_blocked_until > now:
            return {"error": _("Too many invalid approvals. Wait five minutes.")}
        if privileged.moonlight_credit_blocked_until:
            privileged.write({"moonlight_credit_attempts": 0, "moonlight_credit_blocked_until": False})
        admins = self.env["res.users"].sudo().search([
            ("active", "=", True), ("share", "=", False),
            ("company_ids", "in", [session.company_id.id]),
            ("moonlight_credit_pin_hash", "!=", False),
        ]).filtered(lambda u: u._has_group("base.group_system"))
        matched = admins.filtered(lambda u: _matches(pin, u.moonlight_credit_pin_hash)) if (
            isinstance(pin, str) and re.fullmatch(r"[0-9]{6,12}", pin)
            and not self.env["res.users"]._moonlight_pin_is_employee_pin(pin)
        ) else admins.browse([])
        if len(matched) != 1:
            attempts = privileged.moonlight_credit_attempts + 1
            privileged.write({"moonlight_credit_attempts": attempts,
                              "moonlight_credit_blocked_until": now + timedelta(minutes=5) if attempts >= 5 else False})
            return {"error": _("No unique administrator authorization. Check the approval PIN or administrator enrollment.")}
        privileged.write({"moonlight_credit_attempts": 0, "moonlight_credit_blocked_until": False})
        # Reject an arbitrary caller payload which might otherwise use non-credit accounting.
        allowed_ids = session.config_id.payment_method_ids.filtered(lambda m: m.type == "pay_later").ids
        for command in payload.get("payment_ids", []):
            if len(command) >= 3 and command[0] in (0, 1) and command[2].get("payment_method_id") not in [None, *allowed_ids]:
                raise ValidationError(_("Mixed checkout payments are not supported for credit sales."))
        scope = {"cr": self.env.cr, "uuid": uuid, "session": session.id, "partner": partner.id,
                 "company": session.company_id.id, "amount": amount, "administrator": matched.id}
        token = _APPROVAL.set(scope)
        try:
            payload = dict(payload, state="paid", to_invoice=True)
            result = self.with_context(generate_pdf=False, current_order_uuid=uuid).sync_from_ui([payload])
            approved = self.search([("uuid", "=", uuid)], limit=1)
            if not approved or not approved._moonlight_has_approval():
                raise ValidationError(_("Credit approval did not create an unpaid invoice."))
            return {"data": result}
        finally:
            _APPROVAL.reset(token)


class PosPayment(models.Model):
    _inherit = "pos.payment"

    def _moonlight_check_final(self):
        for payment in self:
            order = payment.pos_order_id
            if order.state in _FINAL and (
                payment.payment_method_id.sudo().moonlight_credit_protected
                or order._moonlight_credit_required()
            ) and not order._moonlight_trusted():
                raise AccessError(_("Approved credit payments cannot be edited. Register payments on the invoice instead."))

    @api.model_create_multi
    def create(self, vals_list):
        payments = super().create(vals_list)
        payments._moonlight_check_final()
        return payments

    def write(self, vals):
        if {"amount", "payment_method_id", "pos_order_id", "is_change", "account_move_id"} & vals.keys():
            self._moonlight_check_final()
            result = super().write(vals)
            self._moonlight_check_final()
            return result
        return super().write(vals)

    def unlink(self):
        self._moonlight_check_final()
        return super().unlink()


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.order_id.filtered(lambda o: o.state in _FINAL)._moonlight_require_approval()
        return lines

    def write(self, vals):
        if {"order_id", "product_id", "qty", "price_unit", "discount", "tax_ids", "price_subtotal", "price_subtotal_incl"} & vals.keys():
            self.order_id.filtered(lambda o: o.state in _FINAL)._moonlight_require_approval()
            result = super().write(vals)
            self.order_id.filtered(lambda o: o.state in _FINAL)._moonlight_require_approval()
            return result
        return super().write(vals)

    def unlink(self):
        self.order_id.filtered(lambda o: o.state in _FINAL)._moonlight_require_approval()
        return super().unlink()
