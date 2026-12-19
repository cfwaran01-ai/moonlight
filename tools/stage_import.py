"""Odoo shell. One transaction, no production access. Requires a fresh development POS."""
import os
import json
import zipfile
import math
import hashlib
import base64
from pathlib import Path


def check(ok, label):
    if not ok:
        raise ValueError(label)


def migrate(env):
    if env.cr.dbname == 'moonlight_stage' and os.getenv('STAGE_CATALOG'):
        import zlib
        data = json.loads(zlib.decompress(base64.b64decode(os.environ['STAGE_CATALOG'])))
        if env.ref('__import__.ml_pos_config_' + data['config'][0], raise_if_not_found=False):
            return
        apply_records(env, data, True)
        return
    check(env.cr.dbname == 'moonlight_dev', 'staging only')
    file = Path('/tmp/moonlight-staging.zip')
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    check(digest == os.environ.get('BUNDLE_HASH'), 'bundle mismatch')
    with zipfile.ZipFile(file) as z:
        d = json.loads(z.read('records.json'))
    apply_records(env, d, False)


def apply_records(env, d, railway):
    check(env.company.currency_id.name == d['config'][2] == 'USD', 'currency mismatch')
    xml = env['ir.model.data']
    def key(model, code):
        return 'ml_' + model.replace('.', '_') + '_' + code
    def ref(model, code):
        return env.ref('__import__.' + key(model,code), raise_if_not_found=False)
    def create(model, code, vals):
        rec = env[model].create(vals)
        xml.create(dict(module='__import__',name=key(model,code),model=model,res_id=rec.id,noupdate=True))
        return rec
    already = bool(ref('pos.config',d['config'][0]))
    if not already:
        for m in ('pos.order','pos.config','restaurant.table','restaurant.floor'):
            check(not env[m].with_context(active_test=False).search_count([]), 'nonempty '+m)
        check(not env['product.template'].search_count([('available_in_pos','=',True)]),'existing POS products')
    def fetch(model,code,values):
        return ref(model,code) if already else create(model,code,values)
    def verify(rec,vals):
        for k,v in vals.items():
            val=rec[k]
            if rec._fields[k].type=='many2one':
                val=val.id
            if k in ('image_1920','image_512','floor_background_image'):
                if v:
                    check(val and base64.b64decode(val), 'missing '+k)
            elif isinstance(v,float):
                check(math.isclose(val,v,abs_tol=0.0001),f'{k}: {val} vs {v}')
            elif k not in ('barcode','default_code','description_sale','background_color','color') or v:
                check(val==v,rec._name+' mismatch '+k)
    cats={}
    for k,v in d['categories'].items():
        check(not v.pop('parent'),'nested category requires mapping')
        cats[k]=fetch('pos.category',k,v)
        verify(cats[k],v)
    print('Categories',len(cats),flush=True)
    stock={}
    def group(path):
        if path not in stock:
            parent,_,name=path.rpartition(' / ')
            stock[path]=fetch('product.category',hashlib.sha256(path.encode()).hexdigest()[:16],
                              dict(name=name,parent_id=group(parent) if parent else False)).id
        return stock[path]
    taxes={}
    def tax(label,kind):
        if not label:
            return []
        if kind not in taxes:
            check(label.startswith('0% '),'unsupported tax')
            taxes[kind]=env['account.tax'].search([('company_id','=',env.company.id),('name','=',label),('amount','=',0),('type_tax_use','=',kind)]).ensure_one().id
        return [taxes[kind]]
    photos=0
    for k,v in d['products'].items():
        unit=v.pop('unit')
        ids=[cats[i].id for i in v.pop('cats')]
        sale=tax(v.pop('sale'),'sale')
        buy=tax(v.pop('buy'),'purchase')
        v.update(type='consu',available_in_pos=True,categ_id=group(v.pop('group')),
                 uom_id=env.ref({'kg':'uom.product_uom_kgm','Units':'uom.product_uom_unit'}[unit]).id)
        for f in ('self_order_visible','self_order_available'):
            field=env['product.template']._fields.get(f)
            if not field or (field.compute and not field.inverse):
                v.pop(f,None)
        rec=fetch('product.template',k,dict(v,pos_categ_ids=[(6,0,ids)],taxes_id=[(6,0,sale)],supplier_taxes_id=[(6,0,buy)]))
        verify(rec,v)
        check(set(rec.pos_categ_ids.ids)==set(ids) and rec.taxes_id.ids==sale and rec.supplier_taxes_id.ids==buy,'product relations')
        photos+=bool(rec.image_1920)
    print('Products',len(d['products']),'photos',photos,flush=True)
    floors={}
    for k,v in d['floors'].items():
        field=env['restaurant.floor']._fields.get('floor_background_image')
        if not field or (field.compute and not field.inverse):
            image=v.pop('floor_background_image')
            if image:
                v['background_image']=image
        floors[k]=fetch('restaurant.floor',k,v)
        verify(floors[k],v)
    for k,v in d['tables'].items():
        v['floor_id']=floors[v.pop('floor')].id
        rec=fetch('restaurant.table',k,v)
        verify(rec,v)
    print('Floors',len(floors),'tables',len(d['tables']),flush=True)
    journals={}
    methods={}
    for k,v in d['methods'].items():
        name=v['journal']
        if name and name not in journals:
            kind='cash' if v['cash'] else 'bank'
            journal=env['account.journal'].search([('company_id','=',env.company.id),('type','=',kind),('name','=',name)],limit=1)
            if not journal:
                journal=fetch('account.journal',k,dict(name=name,type=kind,code='ML'+k))
            journals[name]=journal.id
        vals=dict(name=v['name'],journal_id=journals.get(name,False),split_transactions=not bool(name))
        methods[k]=fetch('pos.payment.method',k,vals)
        verify(methods[k],vals)
    cfg=d['config']
    fid=[floors[k].id for k in d['floor_ids']]
    mid=[methods[k].id for k in d['method_ids']]
    vals=dict(name=cfg[1],module_pos_restaurant=True,iface_splitbill=cfg[4]=='True',
              show_product_images=cfg[5]=='True',manual_discount=cfg[6]=='True',
              iface_printbill=True,self_ordering_mode='mobile',self_ordering_service_mode='table')
    if railway:
        vals.update(module_pos_hr=True, self_ordering_mode='nothing')
    conf=fetch('pos.config',cfg[0],dict(vals,floor_ids=[(6,0,fid)],payment_method_ids=[(6,0,mid)]))
    verify(conf,vals)
    check(set(conf.floor_ids.ids)==set(fid) and set(conf.payment_method_ids.ids)==set(mid),'POS assignments')
    check(env['restaurant.table'].search_count([])==len(d['tables']),'extra tables')
    check(env['product.template'].search_count([('available_in_pos','=',True)])==len(d['products']),'extra products')
    env.flush_all()
    print('Verified',len(methods),'methods, linked',len(mid),'floors linked',len(fid),flush=True)
    if railway:
        settings = env.ref('moonlight_menu.settings')
        sahal = conf.payment_method_ids.filtered(lambda m: m.name == 'Sahal')
        check(len(sahal)==1, 'Sahal configuration')
        settings.write(dict(register_id=conf.id,sahal_id=sahal.id))
        env.company.name = 'Moonlight Café (Staging)'
        env.cr.commit()
        print('STAGING IMPORT OK', conf.id, flush=True)
    elif os.environ.get('APPLY_STAGING')=='yes' and not already:
        env.cr.commit()
        print('STAGING COMMITTED')
    else:
        env.cr.rollback()
        print('STAGING VERIFIED' if already else 'DRY RUN PASSED')


try:
    migrate(env)
except Exception:
    env.cr.rollback()
    raise
