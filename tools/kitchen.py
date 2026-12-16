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
