import copy
import secrets

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestMoonlightCredit(TestPoSCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = new_test_user(
            cls.env, login="credit_test_administrator", groups="base.group_system,point_of_sale.group_pos_manager",
            company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
        )
        cls.cashier = new_test_user(
            cls.env, login="credit_test_cashier", groups="base.group_user,point_of_sale.group_pos_user",
            company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
        )
        cls.pin = str(secrets.randbelow(90000000) + 10000000)
        cls.env["moonlight.credit.pin.wizard"].with_user(cls.admin).create({
            "pin": cls.pin, "confirm_pin": cls.pin,
        }).action_set_pin()
        cls.basic_config.with_user(cls.admin).action_enable_moonlight_credit()
        cls.credit_pm = cls.basic_config.moonlight_credit_method_id
        cls.product = cls.create_product("Credit test item", cls.categ_basic, 10)

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.open_new_session()

    def _payload(self, method=None):
        return self.create_ui_order_data(
            [(self.product, 2)], {"state": "paid"},
            customer=self.customer, payments=[(method or self.credit_pm, 20)],
        )

    def test_credit_flow(self):
        payload = self._payload()
        orders = self.env["pos.order"].with_user(self.cashier)
        bad_pin = str(int(self.pin) + 1)
        result = orders.moonlight_credit_checkout(copy.deepcopy(payload), bad_pin)
        self.assertIn("error", result)
        self.assertFalse(self.env["pos.order"].search([("uuid", "=", payload["uuid"])]))
        with self.assertRaises(AccessError), self.cr.savepoint():
            orders.with_context(moonlight_credit_approved=True).sync_from_ui([copy.deepcopy(payload)])
        first = orders.moonlight_credit_checkout(copy.deepcopy(payload), self.pin)
        self.assertIn("data", first)
        order = self.env["pos.order"].search([("uuid", "=", payload["uuid"])])
        invoice = order.account_move
        self.assertEqual(invoice.state, "posted")
        self.assertEqual(invoice.payment_state, "not_paid")
        self.assertEqual(invoice.amount_residual, 20)
        self.assertFalse(order.payment_ids.account_move_id)
        approval = self.env["moonlight.credit.approval"].search([("order_id", "=", order.id)])
        self.assertEqual(approval.administrator_id, self.admin)
        self.assertEqual(approval.operator_id, self.cashier)
        # Retry with the same UUID after a lost RPC response.
        self.assertIn("data", orders.moonlight_credit_checkout(copy.deepcopy(payload), ""))
        self.assertEqual(order.account_move, invoice)
        self.assertEqual(self.env["moonlight.credit.approval"].search_count([("order_id", "=", order.id)]), 1)
        self.assertEqual(orders.moonlight_credit_summary(self.pos_session.id, self.customer.id)["balance"], 20)
        for amount, expected in [(8, 12), (12, 0)]:
            self.env["account.payment.register"].with_context(
                active_model="account.move", active_ids=invoice.ids,
            ).create({
                "journal_id": self.company_data["default_journal_bank"].id,
                "amount": amount,
            }).action_create_payments()
            self.assertEqual(invoice.amount_residual, expected)
            self.assertEqual(orders.moonlight_credit_summary(self.pos_session.id, self.customer.id)["balance"], expected)
        history = orders.moonlight_credit_summary(self.pos_session.id, self.customer.id)["invoices"]
        self.assertEqual(len(history[0]["payments"]), 2)
        with self.assertRaises(AccessError), self.cr.savepoint():
            order.payment_ids.with_user(self.cashier).write({"amount": 1})
        self.pos_session.post_closing_cash_details(0)
        self.pos_session.close_session_from_ui()
        self.assertEqual(self.pos_session.state, "closed")
        self.assertEqual(order.account_move, invoice)
        self.assertEqual(invoice.amount_residual, 0)
        self.assertEqual(self.env["moonlight.credit.approval"].search_count([("order_id", "=", order.id)]), 1)

    def test_altered_total_rejected(self):
        payload = self._payload()
        uuid = payload["uuid"]
        payload["amount_total"] += 1
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env["pos.order"].with_user(self.cashier).moonlight_credit_checkout(payload, self.pin)
        self.assertFalse(self.env["pos.order"].search([("uuid", "=", uuid)]))

    def test_approval_rate_limit(self):
        payload = self._payload()
        orders = self.env["pos.order"].with_user(self.cashier)
        bad_pin = str(int(self.pin) + 1)
        for _attempt in range(5):
            self.assertIn("error", orders.moonlight_credit_checkout(copy.deepcopy(payload), bad_pin))
        self.assertIn("error", orders.moonlight_credit_checkout(copy.deepcopy(payload), self.pin))
        self.assertFalse(self.env["pos.order"].search([("uuid", "=", payload["uuid"])]))

    def test_existing_pay_later_method_still_works_with_approval(self):
        payload = self._payload(self.pay_later_pm)
        result = self.env["pos.order"].with_user(self.cashier).moonlight_credit_checkout(
            copy.deepcopy(payload), self.pin,
        )
        self.assertIn("data", result)
        order = self.env["pos.order"].search([("uuid", "=", payload["uuid"])])
        self.assertEqual(order.account_move.amount_residual, 20)

    def test_no_pin_enrollment_by_cashier(self):
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env["moonlight.credit.pin.wizard"].with_user(self.cashier).create({
                "pin": self.pin, "confirm_pin": self.pin,
            })

    def test_cash_unchanged(self):
        payload = self._payload(self.cash_pm1)
        order_model = self.env["pos.order"].with_user(self.cashier)
        order_model.sync_from_ui([payload])
        order = self.env["pos.order"].search([("uuid", "=", payload["uuid"])])
        self.assertIn(order.state, ("paid", "done"))
        self.assertFalse(order.account_move)
