from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest

spec = spec_from_file_location("statements", Path(__file__).resolve().parents[1] /
                               "addons/moonlight_accounting/statements.py")
engine = module_from_spec(spec)
spec.loader.exec_module(engine)


def money(n):
    return round(n, 2)


class Statements(unittest.TestCase):
    def test_prior_earnings_credit_notes_and_equity(self):
        accounts = [(n, n, n) for n in ("asset_cash", "income", "expense", "equity",
                    "liability_payable", "asset_receivable", "expense_direct_cost", "income_other")]
        old = {"asset_cash": 125, "equity": -100, "income": -30, "expense": 5}
        movements = {"income": (10, 90), "asset_receivable": (90, 10),
                     "expense_direct_cost": (74, 0), "liability_payable": (40, 74),
                     "asset_cash": (4.95, 40), "income_other": (0, 4.95)}
        t, rows = engine.summarize(accounts, old, movements, money)
        self.assertEqual(t["profit"], 10.95)
        self.assertEqual(t["income"], 84.95)
        self.assertEqual(t["expense"], 74)
        self.assertEqual(t["assets"], 169.95)
        self.assertEqual(t["equity"], 135.95)
        self.assertEqual(t["payable"], 34)
        self.assertEqual(t["receivable"], 80)
        self.assertEqual(t["cash_close"], 89.95)
        self.assertEqual(t["debit"], t["credit"])
        self.assertEqual(t["difference"], 0)
        self.assertEqual(rows[0], ("asset_cash", 125, 4.95, 40, 89.95))

    def test_cash_classification(self):
        groups = engine.cash_flows([(0, set(), None), (12, {"asset_receivable"}, None),
            (-8, {"liability_payable"}, None), (-20, {"asset_fixed"}, None),
            (80, {"liability_non_current"}, None), (-5, {"expense", "asset_fixed"}, None),
            (-2, {"liability_payable"}, "investing")], money)
        self.assertEqual(groups, {"operating": (12, 8), "financing": (80, 0),
                                  "investing": (0, 22), "review": (0, 5)})

    def test_no_activity_and_overpayment(self):
        totals, rows = engine.summarize([], {}, {}, money)
        self.assertEqual((totals["profit"], totals["difference"], rows), (0, 0, []))
        t, _ = engine.summarize([(1, "liability_payable", "Vendor"), (2, "asset_cash", "Cash")],
                                {}, {1: (90, 74), 2: (74, 90)}, money)
        self.assertEqual(t["payable"], -16)
        self.assertEqual(t["difference"], 0)
