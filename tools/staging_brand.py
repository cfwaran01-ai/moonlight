"""Apply a reviewed Moonlight settings export to the migrated training POS only."""
import base64
import csv
import hashlib
import io
import os
from pathlib import Path
from PIL import Image


def check(value, label):
    if not value:
        raise ValueError(label)


def settings(path):
    data = path.read_bytes()
    check(hashlib.sha256(data).hexdigest() == os.environ.get('BRAND_SHA'), 'Check file digest')
    csv.field_size_limit(16000000)
    header, row = csv.reader(io.StringIO(data.decode('utf-8-sig')))
    check(len(row)==len(header)==33 and header[24]=='Company/Company Logo', 'Unexpected layout')
    check(row[32]!='True' and row[26]=='Blank' and not row[27], 'Review background or default logo')
    check(row[23]=='web.external_layout_standard' and row[18]=='A4', 'Review document layout')
    with Image.open(io.BytesIO(base64.b64decode(row[24],validate=True))) as im:
        im.verify()
    return row


def migrate(env):
    check(env.cr.dbname=='moonlight_dev', 'Training database only')
    row=settings(Path('/tmp/moonlight-brand.csv'))
    cfg=env.ref('__import__.ml_pos_config_'+row[0])
    company_only=os.getenv('COMPANY_ONLY')=='1'
    check(company_only or not cfg.current_session_id, 'Training POS session is open')
    company=cfg.company_id
    check(company==env.company,'Wrong company')
    paper=env['report.paperformat'].search([('name','=',row[18])],limit=1)
    check(paper,'Missing paper format')
    layout=env.ref(row[23])
    values=dict(name=row[12],logo=row[24],font=row[14],primary_color=row[15],secondary_color=row[16],
                external_report_layout_id=layout.id,paperformat_id=paper.id,layout_background='Blank')
    choices=company.fields_get(['layout_background','font'])
    for key in ('layout_background','font'):
        selection=choices[key].get('selection',[])
        if selection:
            values[key]=next(k for k,v in selection if v==values[key] or k==values[key])
    for field,index in [('phone',19),('city',28),('street',29),('street2',30),('zip',31)]:
        if row[index]:
            values[field]=row[index]
    receipt=dict(basic_receipt=row[1]=='True',iface_printbill=row[2]=='True',
                 receipt_header=row[6] or row[8] or False,receipt_footer=row[5] or row[7] or False)
    if os.getenv('APPLY_BRAND') in ('yes','dry'):
        company.write(values)
        if not company_only:
            cfg.write(receipt)
        env.flush_all()
        env.invalidate_all()
    for field,expected in values.items():
        value=company[field]
        if field=='logo':
            check(base64.b64decode(value)==base64.b64decode(expected),'Logo bytes differ')
        elif field.endswith('_id'):
            check(value.id==expected,field)
        else:
            check(value==expected,field)
    for field,value in ({} if company_only else receipt).items():
        check(cfg[field]==value,field)
    if os.getenv('APPLY_BRAND')=='yes':
        env.cr.commit()
        print('BRANDING COMMITTED')
    else:
        env.cr.rollback()
        print('BRANDING DRY RUN' if os.getenv('APPLY_BRAND')=='dry' else 'BRANDING VERIFIED')


try:
    migrate(env)
except Exception:
    env.cr.rollback()
    raise
