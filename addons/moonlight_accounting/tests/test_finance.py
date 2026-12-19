from datetime import date

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.addons.point_of_sale.tests.common import TestPoSCommon
from ..finance import period_bounds


@tagged("post_install", "-at_install")
class TestFinance(TestPoSCommon):
    def setUp(self):
        super().setUp()
        self.day = date(2025, 3, 9)
        self.report = self.env["moonlight.finance"].with_company(self.company).create({
            "period": "day", "anchor": self.day,
        })

    def invoice(self, kind, amount):
        key = "expense" if kind == "in_invoice" else "revenue"
        inv = self.env["account.move"].with_company(self.company).create({
            "move_type": kind, "partner_id": self.customer.id, "invoice_date": self.day,
            "date": self.day, "invoice_line_ids": [Command.create({
                "name": "Test goods", "quantity": 1, "price_unit": amount,
                "account_id": self.company_data["default_account_" + key].id,
                "tax_ids": [Command.clear()],
            })],
        })
        return inv

    def pay(self, inv, amount, day):
        self.env["account.payment.register"].with_company(self.company).with_context(
            active_model="account.move", active_ids=inv.ids).create({
                "journal_id": self.company_data["default_journal_bank"].id,
                "payment_date": day, "amount": amount,
            }).action_create_payments()

    def figures(self):
        totals, _pairs = self.report._figures()
        self.assertAlmostEqual(totals["difference"], 0)
        self.assertAlmostEqual(totals["debit"], totals["credit"])
        return totals

    def test_supplier_installments(self):
        before = self.figures()
        bill = self.invoice("in_invoice", 74)
        self.assertEqual(self.figures()["expense"], before["expense"])
        bill.action_post()
        self.assertEqual(bill.amount_residual, 74)
        self.assertEqual(self.figures()["expense"] - before["expense"], 74)
        for day, amount, expected in [(9, 0, 74), (10, 40, 34), (12, 34, 0)]:
            self.report.anchor = self.day.replace(day=day)
            if amount:
                self.pay(bill, amount, self.report.anchor)
            self.assertEqual(bill.amount_residual, expected)
            self.assertEqual(self.figures()["payable"] - before["payable"], expected)
        self.report.anchor = self.day
        self.assertEqual(self.figures()["payable"] - before["payable"], 74)
        self.assertEqual(len(bill._get_reconciled_payments()), 2)

    def test_receivable_and_views(self):
        start = self.figures()
        invoice = self.invoice("out_invoice", 74)
        invoice.action_post()
        self.assertEqual(self.figures()["profit"] - start["profit"], 74)
        self.pay(invoice, 40, self.day)
        self.assertEqual(self.figures()["receivable"] - start["receivable"], 34)
        self.pay(invoice, 34, self.day)
        self.assertEqual(invoice.amount_residual, 0)
        count = self.env["account.move"].search_count([])
        self.report.account_id = self.company_data["default_account_revenue"]
        for view in ("dashboard", "profit", "balance", "trial", "ledger", "cash"):
            self.report.report = view
            self.assertIn("Posted only", self.report.output)
            self.assertTrue(self.report.action_lines()["domain"])
        self.assertEqual(self.env["account.move"].search_count([]), count)
        self.assertEqual(self.figures()["profit"] - start["profit"], 74)

    def test_cash(self):
        bank = self.company_data["default_journal_bank"]
        before = self.figures()
        move = self.env["account.move"].with_company(self.company).create({
            "date": self.day, "journal_id": self.company_data["default_journal_misc"].id,
            "line_ids": [
                Command.create({"account_id": bank.default_account_id.id, "debit": 74}),
                Command.create({"account_id": self.company_data["default_account_revenue"].id, "credit": 74}),
            ]})
        move.action_post()
        self.assertEqual(self.figures()["cash_close"] - before["cash_close"], 74)
        self.assertEqual(self.report._cash()[0]["operating"], (74, 0))
        move.moonlight_flow = "financing"
        self.assertEqual(self.report._cash()[0]["financing"], (74, 0))

    def test_periods_and_access(self):
        self.assertEqual(period_bounds("month", date(2024, 2, 2))[1], date(2024, 2, 29))
        self.assertEqual(period_bounds("year", self.day), (date(2025, 1, 1), date(2025, 12, 31)))
        cashier = new_test_user(self.env, login="finance_cashier", groups="point_of_sale.group_pos_user")
        with self.assertRaises(AccessError):
            self.report.with_user(cashier).action_lines()
        with self.assertRaises(AccessError):
            self.env["moonlight.finance"].with_user(cashier).create({})
        for group in ("user", "manager"):
            accountant = new_test_user(self.env, login="finance_" + group, groups="account.group_account_" + group)
            self.assertIn("Posted only", self.env["moonlight.finance"].with_user(accountant).create({}).output)

    def test_pos_session_once(self):
        import copy
        self.config = self.basic_config
        self.open_new_session()
        product = self.create_product("Test tea", self.categ_basic, 10)
        payload = self.create_ui_order_data([(product, 2)], {"state": "paid"},
                                            customer=self.customer, payments=[(self.cash_pm1, 20)])
        self.report.anchor = date.today()
        self.report.period = "year"
        initial = self.figures()["income"]
        for attempt in range(2):
            self.env["pos.order"].sync_from_ui([copy.deepcopy(payload)])
        self.assertEqual(self.env["pos.order"].search_count([("uuid", "=", payload["uuid"])]), 1)
        self.pos_session.post_closing_cash_details(20)
        self.pos_session.close_session_from_ui()
        self.assertEqual(self.pos_session.state, "closed")
        self.assertEqual(self.figures()["income"] - initial, 20)

    def test_purchase_to_bill(self):
        product = self.env["product.product"].create({
            "name": "Purchase test", "type": "consu", "purchase_method": "purchase",
            "supplier_taxes_id": [Command.clear()],
        })
        po = self.env["purchase.order"].with_company(self.company).create({
            "partner_id": self.customer.id, "order_line": [Command.create({
                "product_id": product.id, "product_qty": 1, "price_unit": 74,
            })]})
        po.button_confirm()
        self.assertTrue(po.picking_ids)
        po.action_create_invoice()
        bill = po.invoice_ids
        self.assertEqual(len(bill), 1)
        bill.invoice_date = self.day
        bill.date = self.day
        initial = self.figures()["payable"]
        bill.action_post()
        self.assertEqual(bill.amount_residual, 74)
        self.assertEqual(self.figures()["payable"] - initial, 74)

    def test_period_totals_and_credit_note(self):
        for period in ("day", "month", "year"):
            self.report.period = period
            before = self.figures()["income"]
            invoice = self.invoice("out_invoice", 100)
            invoice.action_post()
            refund = self.invoice("out_refund", 25)
            refund.action_post()
            self.assertEqual(self.figures()["income"] - before, 75)
        self.report.anchor = date(2026, 1, 1)
        self.assertEqual(self.figures()["income"], 0)
        self.assertEqual(self.figures()["receivable"], 225)

    def test_other_company_excluded(self):
        invoice = self.invoice("in_invoice", 74)
        invoice.action_post()
        other = self.env["res.company"].create({"name": "Separate test entity"})
        report = self.report.sudo().with_company(other)
        totals, rows = report._figures()
        self.assertEqual(totals["payable"], 0)
        self.assertFalse(rows)
