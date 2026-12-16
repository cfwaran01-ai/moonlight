import hashlib
import json


def notes(*values):
    result = []
    for value in values:
        if isinstance(value, str) and value.startswith('['):
            try:
                value = json.loads(value)
            except ValueError:
                pass
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, dict):
                item = item.get('text') or item.get('name')
            if isinstance(item, str) and item.strip():
                result.append(item.strip())
    return ' · '.join(result)


def snapshot(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return
    if not isinstance(raw, dict) or not isinstance(raw.get('lines'), dict):
        return
    items = []
    for line in raw['lines'].values():
        if not isinstance(line, dict):
            continue
        qty = line.get('quantity')
        if isinstance(qty, (float, int)) and qty > 0 and line.get('name'):
            items.append(dict(name=line['name'], qty=qty,
                              note=notes(line.get('note'), line.get('customer_note'))))
    if items:
        return dict(items=items, note=notes(raw.get('internal_note'),raw.get('general_customer_note')),
                    revision=hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest())
