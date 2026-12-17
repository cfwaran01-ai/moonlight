"""Run in a fresh, isolated training archive via Odoo shell. No operational writes."""
import csv
import hashlib
import io
import json
import os
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

LABELS = {
    'pos_orders':'Order Ref', 'pos_lines':'Order Lines/Full Product Name',
    'pos_payments':'Order', 'sessions':'Session ID', 'stock':'Display Name',
    'stock_moves':'Reference', 'purchases':'Order Reference', 'contacts':'Display Name',
    'ledger':'Account', 'transactions':'Journal Entry/Number', 'accounts':'Account Name',
    'journals':'Journal Name', 'taxes':'Tax Name', 'account_payments':'Number',
    'invoices':'Number', 'bills':'Number', 'order_differences':'Order ID',
}


def records(path, digest):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Archive digest mismatch')
    csv.field_size_limit(16000000)
    with ZipFile(io.BytesIO(raw)) as archive:
        def read(key):
            with archive.open(key+'.csv') as stream:
                reader = csv.reader(io.TextIOWrapper(stream, encoding='utf-8-sig', newline=''), strict=True)
                header = next(reader)
                names = [v if v not in header[:i] else v+str(i) for i,v in enumerate(header)]
                for row in reader:
                    yield dict(zip(names, row, strict=True))
        flags = {r['Order ID'] for r in read('order_differences')}
        for key, label in LABELS.items():
            parent = ref = ''
            for r in read(key):
                uid = r.get('ID') or r.get('Order ID')
                link = r.get('Order/ID') or r.get('Journal Entry/ID') or r.get('Session/ID') or r.get('Transfer/ID')
                name = r[label]
                if key in ('pos_lines', 'purchases'):
                    if uid:
                        parent, ref = uid, name
                    uid, link = r['Order Lines/ID'], parent
                    if not uid:
                        continue
                    if key == 'purchases':
                        name = ref
                if not uid:
                    raise ValueError('Missing source ID')
                def first(*fields):
                    return next((r[k] for k in fields if r.get(k)), '')
                yield (key.replace('_',' ').title(), uid, link, name,
                       first('Date','Opening Date','Journal Entry/Date','Created on'),
                       first('Status','State','Journal Entry/Status'),
                       first('Difference','Order Lines/Tax Incl.','Order Lines/Total','Amount','Total','Balance','Total Value'),
                       key == 'order_differences' or (key == 'pos_orders' and uid in flags),
                       json.dumps(r, ensure_ascii=False, indent=2))


def load(env):
    if env.cr.dbname != 'moonlight_dev':
        raise ValueError('Training only')
    model = env['moonlight.history']
    if model.search_count([]):
        raise ValueError('Archive already populated')
    admin = env.ref('base.user_admin')
    reader = env.ref('moonlight_history.reader')
    if reader.user_ids != admin or not model.with_user(admin).has_access('read'):
        raise ValueError('Check archive permissions')
    if any(model.with_user(admin).has_access(k) for k in ('create','write','unlink')):
        raise ValueError('Unexpected write access')
    if model.with_user(env.ref('base.public_user')).has_access('read'):
        raise ValueError('Unexpected public access')
    rows = list(records('/tmp/history.zip', os.environ['IMPORT_SHA']))
    counts = Counter(r[0] for r in rows)
    if len(counts) != len(LABELS):
        raise ValueError('Incomplete snapshot')
    for i in range(0,len(rows),500):
        batch = rows[i:i+500]
        env.cr.execute('INSERT INTO moonlight_history (dataset,source_id,parent_ref,name,source_date,status,amount,review,details) VALUES '
                       + ','.join(['(%s,%s,%s,%s,%s,%s,%s,%s,%s)']*len(batch)),
                       [v for row in batch for v in row])
    env.cr.execute('SELECT dataset,count(*) FROM moonlight_history GROUP BY dataset')
    if dict(env.cr.fetchall()) != counts or model.with_user(admin).search_count([]) != len(rows):
        raise ValueError('Count mismatch')
    env.cr.commit()
    print('IMPORTED', len(rows), len(counts), model.search_count([('review','=',True)]))


if 'env' in globals():
    load(env)
