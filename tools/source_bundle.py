"""Validate non-import-compatible POS exports and build a private staging archive."""
import base64
import csv
import io
import json
import sys
import zipfile
from decimal import Decimal
from pathlib import Path
from PIL import Image


def collect(root):
    csv.field_size_limit(16000000)

    def rows(name, width):
        with (root / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
            header, *data = csv.reader(f)
        if header[0] != 'ID' or any(len(r) != width for r in [header, *data]):
            raise ValueError(name)
        return data

    def pic(data):
        if data:
            with Image.open(io.BytesIO(base64.b64decode(data, validate=True))) as im:
                im.load()
        return data or False

    def put(group, key, value):
        if not key.isdigit() or key in group:
            raise ValueError('Invalid or repeated source ID')
        group[key] = value

    categories, products, floors, tables, extra, methods = [{} for _ in range(6)]
    for key, name, seq, color, image, parent in rows('categories', 6):
        put(categories,key,dict(name=name,sequence=int(seq),color=int(color),image_512=pic(image),parent=parent))
    for key, pos, available, visible, stock, barcode, group, sale, buy in rows('extra', 9):
        if pos != 'True' or sale not in ('','0% Exports') or buy not in ('','0% Imports'):
            raise ValueError('Review taxes or availability')
        put(extra,key,dict(self_order_available=available=='True',self_order_visible=visible=='True',
                           is_storable=stock=='True',barcode=barcode or False,group=group,sale=sale,buy=buy))
    current = None
    for key,name,price,desc,code,unit,kind,count,seq,image,cat in rows('products',11):
        if key:
            current = key
            amount = Decimal(price)
            rounded = amount.quantize(Decimal('.01'))
            if kind!='Goods' or count!='1' or unit not in ('Units','kg') or abs(amount-rounded)>Decimal('.000001'):
                raise ValueError('Review product type, variants, unit or price')
            put(products,key,dict(name=name,list_price=float(rounded),description_sale=desc or False,
                                  default_code=code or False,unit=unit,pos_sequence=int(seq),
                                  image_1920=pic(image),cats=[],**extra.pop(key)))
        if cat not in categories or current is None:
            raise ValueError('Missing category')
        products[current]['cats'].append(cat)
    if extra:
        raise ValueError('Unmatched product flags')
    floor = None
    for r in rows('floors',16):
        key,name,seq,color,bg,image,tid,number,seats,shape,x,y,w,h,tcolor,active = r
        if key:
            floor = key
            if bg:
                raise ValueError('Review background format')
            put(floors,key,dict(name=name,sequence=int(seq),background_color=color or False,
                                floor_background_image=pic(image)))
        if not floor or active!='True' or shape.lower() not in ('square','round') or min(float(w),float(h))<=0:
            raise ValueError('Invalid geometry')
        put(tables,tid,dict(floor=floor,table_number=int(number),seats=int(seats),shape=shape.lower(),
                            position_h=float(x),position_v=float(y),width=float(w),height=float(h),color=tcolor or False))
    for key,name,cash,journal in rows('methods',4):
        put(methods,key,dict(name=name,cash=cash=='True',journal=journal))
    cfg=rows('config',11)
    payments=rows('payments',5)
    if cfg[0][2]!='USD' or any(r[1] for r in rows('kitchen',4)):
        raise ValueError('Review currency or kitchen settings')
    if not all(r[-1] in floors for r in cfg) or not all(r[1] in methods for r in payments):
        raise ValueError('Invalid restaurant links')
    return dict(categories=categories,products=products,floors=floors,tables=tables,methods=methods,
                config=cfg[0][:10],floor_ids=[r[-1] for r in cfg],method_ids=[r[1] for r in payments])


if __name__=='__main__':
    data=collect(Path(sys.argv[1]))
    with zipfile.ZipFile(sys.argv[2],'x',zipfile.ZIP_DEFLATED) as out:
        out.writestr('records.json',json.dumps(data,ensure_ascii=False))
    print({k:len(v) for k,v in data.items()})
