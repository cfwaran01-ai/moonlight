"""Prepare station tickets for one order. No automatic dispatch."""
from collections import defaultdict


def tickets(lines, routes):
    grouped = defaultdict(list)
    seen = set()
    for line in lines:
        if line['id'] in seen:
            raise ValueError('Repeated order line')
        seen.add(line['id'])
        stations = {routes[key] for key in line['categories'] if routes.get(key)}
        station = stations.pop() if len(stations) == 1 and line['qty'] > 0 else 'REVIEW'
        grouped[station].append({k: line[k] for k in ('id', 'product', 'qty', 'note')})
    return dict(grouped)


def changes(before, after):
    """Compare stable POS line identities, preserving the original cancellation text."""
    pages = {}
    for key in sorted(before.keys() | after.keys()):
        old, new = before.get(key), after.get(key)
        same = old and new and old['section'] == new['section'] and old['product_id'] == new['product_id']
        shared = min(old['qty'], new['qty']) if same else 0
        for row, sign in ((old, -1), (new, 1)):
            if row and row['qty'] > shared:
                pages.setdefault(row['section'], []).append({
                    'product': row['product'], 'note': row['note'],
                    'qty': round(row['qty'] - shared, 8), 'cancel': sign < 0,
                })
    return pages


def partial_baseline(before, after, delivered):
    """A failed printer may have delivered only the first section."""
    kept = {k: v for k, v in before.items() if v['section'] != delivered}
    kept.update({k: v for k, v in after.items() if v['section'] == delivered})
    return kept


def full_pages(rows):
    """Copy the current quantities without changing the preparation baseline."""
    pages = {}
    for key, row in sorted(rows.items()):
        pages.setdefault(row['section'], []).append({
            'product': row['product'], 'note': row['note'], 'qty': row['qty'],
            'cancel': False, 'previous': False,
        })
    return pages


def with_previous(before, after, pages):
    """Add display-only crossed-out quantities to stations with real changes."""
    result = {}
    for section, items in pages.items():
        previous = []
        for key, old in sorted(before.items()):
            new = after.get(key)
            if (old['section'] == section and new and new['section'] == section
                    and old['product_id'] == new['product_id']):
                shared = min(old['qty'], new['qty'])
                if shared > 0:
                    previous.append(dict(product=old['product'], note=old['note'],
                                         qty=shared, cancel=False, previous=True))
        result[section] = previous + [dict(item, previous=False) for item in items]
    return result
