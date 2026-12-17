"""Check English Odoo CSV exports locally. Keep output private."""
import csv
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path


def index(rows, key='ID'):
    result = {}
    for row in rows:
        value = row[key]
        if not value or value in result:
            raise ValueError(f'Missing or repeated {key}')
        result[value] = row
    return result


def lines(rows):
    parent = None
    for row in rows:
        parent = row['ID'] or parent
        if not parent:
            raise ValueError('Line without header')
        if row['Order Lines/ID']:
            yield dict(row, ID=parent)


def check(folder):
    def read(name):
        with (folder / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f, strict=True))

    orders = index(read('pos_orders'))
    payments = index(read('pos_payments'))
    items = index(lines(read('pos_lines')), 'Order Lines/ID')
    paid, totals = defaultdict(Decimal), defaultdict(Decimal)
    for row in payments.values():
        paid[row['Order/ID']] += Decimal(row['Amount'])
    for row in items.values():
        totals[row['ID']] += Decimal(row['Order Lines/Tax Incl.'])
    differences = defaultdict(list)
    for key, row in orders.items():
        for field, amount in [('Paid', paid.get(key, 0)), ('Total', totals.get(key, 0))]:
            if abs(Decimal(row[field]) - amount) >= Decimal('0.005'):
                differences[field + ' ' + row['Status']].append(key)
    ledger = index(read('ledger'))
    links = index(read('transactions'))
    if ledger.keys() != links.keys():
        raise ValueError('Journal item ID sets differ')
    balances = defaultdict(Decimal)
    for key, row in ledger.items():
        entry = row['Journal Entry/ID']
        if not entry or links[key]['Journal Entry/ID'] != entry:
            raise ValueError('Inconsistent journal entry link')
        balances[entry] += Decimal(row['Debit']) - Decimal(row['Credit'])
    return {
        'orders': Counter(r['Status'] for r in orders.values()),
        'lines': len(items), 'payments': len(payments),
        'order_differences_by_field_and_status': dict(differences),
        'missing_order_ids': sorted((paid.keys() | totals.keys()) - orders.keys()),
        'missing_sessions': sorted({r['Session/ID'] for r in orders.values()} - index(read('sessions')).keys()),
        'journal_items': len(ledger), 'entries': len(balances),
        'unbalanced_entries': [k for k, v in balances.items() if v],
        'missing_accounts': sorted({r['Account/ID'] for r in links.values()} - index(read('accounts')).keys()),
        'stock_lines': len(index(read('stock_moves'))),
        'purchase_orders': len(index(r for r in read('purchases') if r['ID'])),
    }


if __name__ == '__main__':
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
