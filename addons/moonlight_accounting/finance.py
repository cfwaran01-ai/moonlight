from collections import defaultdict

from markupsafe import Markup
from odoo import api, fields, models, _
from odoo.exceptions import AccessError
from odoo.tools import format_amount

from .statements import summarize, cash_flows

ROLES = ("account.group_account_user", "account.group_account_manager")
FLOW = [("operating", "Operating"), ("investing", "Investing"),
        ("financing", "Financing"), ("review", "Needs classification")]
REPORTS = [("dashboard", "Dashboard"), ("profit", "Profit and Loss"),
           ("balance", "Balance Sheet"), ("cash", "Cash Flow Statement"),
           ("trial", "Trial Balance"), ("ledger", "General Ledger")]


class Move(models.Model):
    _inherit = "account.move"

    moonlight_flow = fields.Selection(
        FLOW, string="Cash flow override", copy=False, groups=",".join(ROLES),
        help="Leave blank for automatic classification. Applies to the net cash movement only.")


def period_bounds(period, anchor):
    if period == "day":
        return anchor, anchor
    return fields.Date.start_of(anchor, period), fields.Date.end_of(anchor, period)


class Finance(models.TransientModel):
    _name = "moonlight.finance"
    _description = "Moonlight Accounting"

    report = fields.Selection(REPORTS, required=True, default="dashboard")
    period = fields.Selection([("day", "Daily"), ("month", "Monthly"), ("year", "Yearly")],
                              default="month", required=True)
    anchor = fields.Date(required=True, default=fields.Date.context_today, string="Date")
    account_id = fields.Many2one("account.account", string="Ledger account")
    output = fields.Html(compute="_compute_output", readonly=True)

    @api.depends("report")
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = dict(REPORTS).get(rec.report, "Moonlight Accounting")

    def _scope(self):
        self.ensure_one()
        if not any(self.env.user.has_group(role) for role in ROLES):
            raise AccessError(_("Accounting access required."))
        start, stop = period_bounds(self.period, self.anchor)
        domain = [("company_id", "=", self.env.company.id), ("parent_state", "=", "posted"),
                  ("account_id", "!=", False), ("account_id.account_type", "!=", "off_balance")]
        return domain, start, stop

    def _figures(self):
        domain, start, stop = self._scope()
        lines = self.env["account.move.line"]
        opening = {a: v for a, v in lines._read_group(
            domain + [("date", "<", start)], ["account_id"], ["balance:sum"]) if v}
        period = {a: (d, c) for a, d, c in lines._read_group(
            domain + [("date", ">=", start), ("date", "<=", stop)],
            ["account_id"], ["debit:sum", "credit:sum"])}
        accounts = sorted(opening.keys() | period.keys(), key=lambda a: a.code or "")
        totals, rows = summarize([(a, a.account_type, a.display_name) for a in accounts],
                                 opening, period, self.env.company.currency_id.round)
        return totals, list(zip(accounts, rows))

    def _cash(self):
        domain, start, stop = self._scope()
        domain += [("date", ">=", start), ("date", "<=", stop)]
        lines = self.env["account.move.line"]
        cash = {m: v for m, v in lines._read_group(
            domain + [("account_id.account_type", "=", "asset_cash")],
            ["move_id"], ["balance:sum"]) if v}
        kinds = defaultdict(set)
        if cash:
            for move, account in lines._read_group(
                    domain + [("move_id", "in", [m.id for m in cash]),
                              ("account_id.account_type", "!=", "asset_cash")],
                    ["move_id", "account_id"], []):
                kinds[move].add(account.account_type)
        return cash_flows(((magnitude, kinds[m], m.moonlight_flow) for m, magnitude in cash.items()),
                          self.env.company.currency_id.round), [m.id for m in cash]

    def action_lines(self):
        domain, start, stop = self._scope()
        domain += [("date", "<=", stop)]
        if self.report != "balance":
            domain += [("date", ">=", start)]
        if self.report == "ledger" and self.account_id:
            domain.append(("account_id", "=", self.account_id.id))
        if self.report == "cash":
            return dict(type="ir.actions.act_window", name="Cash flow classification",
                        res_model="account.move", domain=[("id", "in", self._cash()[1])],
                        views=[(self.env.ref("moonlight_accounting.flow_list").id, "list"), (False, "form")])
        return dict(type="ir.actions.act_window", name="Posted journal items",
                    res_model="account.move.line", domain=domain,
                    views=[(False, "list"), (False, "form")], context={"group_by": "account_id"})

    def action_refresh(self):
        self._scope()
        return dict(type="ir.actions.act_window", name="Moonlight Accounting",
                    res_model=self._name, res_id=self.id, views=[(False, "form")])

    @api.depends("period", "anchor", "report", "account_id")
    @api.depends_context("company", "uid")
    def _compute_output(self):
        for rec in self:
            rec.output = rec._render() if rec.anchor and rec.period and rec.report else False

    def _render(self):
        domain, start, stop = self._scope()
        company = self.env.company
        totals, pairs = self._figures()
        money = lambda n: format_amount(self.env, n, company.currency_id)
        cards = []
        fragments = []
        def table(name, columns, rows):
            headers = Markup("").join(Markup("<th>%s</th>") % x for x in columns)
            body = Markup("").join(Markup("<tr>%s</tr>") % Markup("").join(
                Markup("<td>%s</td>") % x for x in row) for row in rows)
            fragments.append(Markup("<h3>%s</h3><div class='table-responsive'><table class='table'><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>") % (name, headers, body))
        def card(label, key):
            cards.append(Markup("<div><small>%s</small><strong>%s</strong></div>") % (label, money(totals[key])))
        def detail(title, prefix, sign, index, key):
            values = [(r[0], money(sign * (r[2] - r[3] if index == 2 else r[4])))
                      for a, r in pairs if a.account_type.startswith(prefix)
                      and (r[2] or r[3] if index == 2 else r[4])]
            if prefix == "equity":
                values.append(("Unallocated cumulative result", money(totals["earnings"])))
            table(title, ("Account", "Amount"), values + [("Total", money(totals[key]))])
        if self.report in ("dashboard", "profit"):
            card("Income", "income")
            card("Expenses", "expense")
            card("Net profit", "profit")
            if self.report == "dashboard":
                card("Cash and bank", "cash_close")
                card("Receivable · net", "receivable")
                card("Payable · net", "payable")
                fragments.append(Markup("<p>Income and expenses cover the selected period. Balances are at period end. POS sales appear when posted, normally at session close or invoicing. Purchases appear when posted to the ledger.</p>"))
            else:
                detail("Income", "income", -1, 2, "income")
                detail("Expenses", "expense", 1, 2, "expense")
        elif self.report == "balance":
            for label, key, prefix, sign in (("Assets", "assets", "asset", 1),
                                              ("Liabilities", "liabilities", "liability", -1),
                                              ("Equity", "equity", "equity", -1)):
                card(label, key)
                detail(label, prefix, sign, 4, key)
            card("Difference", "difference")
        elif self.report == "cash":
            groups, _ids = self._cash()
            rows = []
            net = 0
            for key, label in FLOW:
                incoming, outgoing = groups.get(key, (0, 0))
                net += incoming - outgoing
                rows.append((label, money(incoming), money(outgoing), money(incoming - outgoing)))
            totals["net"] = net
            totals["check"] = totals["cash_open"] + net - totals["cash_close"]
            for label, key in (("Opening", "cash_open"), ("Net change", "net"), ("Closing", "cash_close"), ("Difference", "check")):
                card(label, key)
            table("Cash and bank movements", ("Activity", "In", "Out", "Net"), rows)
            fragments.append(Markup("<p>Net cash per posted move. Excludes outstanding clearing accounts until cash or bank is posted. Review automatic classifications, especially asset purchases paid via payables, transfers and mixed entries.</p>"))
        elif self.report == "trial":
            table("Trial balance", ("Account", "Opening ±", "Debit", "Credit", "Closing ±"),
                  [(r[0], *map(money, r[1:])) for a, r in pairs] +
                  [("Total", *(money(totals[k]) for k in ("opening", "debit", "credit", "closing")))])
        elif self.report == "ledger":
            if not self.account_id:
                fragments.append(Markup("<p>Select an account above for its running balance, or open all posted journal items.</p>"))
            else:
                account = self.account_id
                balance = next((r[1] for a, r in pairs if a == account), 0)
                rows = [("", "Opening", "", "", money(balance))]
                items = self.env["account.move.line"].search(domain + [
                    ("account_id", "=", account.id), ("date", ">=", start), ("date", "<=", stop)],
                    order="date, move_id, id")
                for line in items:
                    balance += line.balance
                    rows.append((line.date, line.move_id.name, money(line.debit), money(line.credit), money(balance)))
                rows.append(("", "Closing", "", "", money(balance)))
                table(account.display_name, ("Date", "Entry", "Debit", "Credit", "Balance ±"), rows)
        return Markup("<div class='ml-statements'><header><h2>%s</h2>%s · %s · %s – %s · Posted only</header><section>%s</section>%s</div>") % (
            dict(REPORTS)[self.report], company.name, company.currency_id.name, start, stop,
            Markup("").join(cards), Markup("").join(fragments))
