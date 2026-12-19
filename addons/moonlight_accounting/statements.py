"""Read account totals in company currency. Debit balances are positive."""
from collections import defaultdict


def summarize(accounts, opening, period, rounding):
    totals = defaultdict(float)
    rows = []
    for key, kind, label in accounts:
        start = rounding(opening.get(key, 0.0))
        debit, credit = map(rounding, period.get(key, (0.0, 0.0)))
        change = rounding(debit - credit)
        end = rounding(start + change)
        rows.append((label, start, debit, credit, end))
        totals["debit"] += debit
        totals["credit"] += credit
        totals["opening"] += start
        totals["closing"] += end
        if kind.startswith("income"):
            totals["income"] -= change
            totals["earnings"] -= end
        elif kind.startswith("expense"):
            totals["expense"] += change
            totals["earnings"] -= end
        elif kind.startswith("asset"):
            totals["assets"] += end
        elif kind.startswith("liability"):
            totals["liabilities"] -= end
        elif kind.startswith("equity"):
            totals["equity"] -= end
        else:
            raise ValueError("Unsupported account type: " + kind)
        if kind == "asset_cash":
            totals["cash_open"] += start
            totals["cash_close"] += end
        elif kind == "asset_receivable":
            totals["receivable"] += end
        elif kind == "liability_payable":
            totals["payable"] -= end
    totals["profit"] = totals["income"] - totals["expense"]
    totals["equity"] += totals["earnings"]
    totals["difference"] = totals["assets"] - totals["liabilities"] - totals["equity"]
    return defaultdict(float, {k: rounding(v) for k, v in totals.items()}), rows


def cash_flows(movements, rounding):
    """Use net liquidity per move, excluding transfers between cash accounts."""
    groups = defaultdict(lambda: [0.0, 0.0])
    for amount, kinds, override in movements:
        amount = rounding(amount)
        if not amount:
            continue
        categories = set()
        for kind in kinds:
            if kind in ("asset_fixed", "asset_non_current"):
                categories.add("investing")
            elif kind in ("equity", "equity_unaffected", "liability_non_current"):
                categories.add("financing")
            elif kind in ("asset_receivable", "liability_payable") or kind.startswith(("income", "expense")):
                categories.add("operating")
            else:
                categories.add("review")
        group = override or (categories.pop() if len(categories) == 1 else "review")
        groups[group][int(amount < 0)] += abs(amount)
    return {k: (rounding(v[0]), rounding(v[1])) for k, v in groups.items()}
