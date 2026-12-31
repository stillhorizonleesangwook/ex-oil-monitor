"""Join new facilities to API records without assuming unidentified codes."""
import re
from datetime import date, timedelta
from pathlib import Path
import json

REGISTRY = Path(__file__).parent / 'docs/data/registry.json'
PRODUCTS = {'B027':'gas','D047':'diesel','K015':'lpg'}
BRANDS = {'RTX':'AD','SKE':'SK','GSC':'GS','HDO':'HD','SOL':'S','RTE':'RTE','NHO':'NHO','ETC':'ETC'}

def load_registry():
    return json.loads(REGISTRY.read_text(encoding='utf-8'))

def norm(s):
    return re.sub(r'[^가-힣a-zA-Z0-9]', '', str(s or '')).replace('고속도로','').replace('선','')

def new_registry(registry, day):
    return [s for s in registry['stations'] if s.get('effective') and s['effective'] <= day]

def name_matches(row, master):
    return norm(row.get('name')) in {norm(a) for a in master['aliases']} and bool(norm(row.get('name')))

def ex_matches(row, master):
    if master.get('ex_id'):
        return row.get('id') == master['ex_id']
    return name_matches(row, master) and norm(row.get('route')) == norm(master['route'])

def valid_price(value):
    try:
        p = float(str(value).replace(',','').replace('원',''))
        return p if 0 < p < 10000 else None
    except (TypeError, ValueError):
        return None

def parse_opinet(payload, master, day):
    """Use only a matching verified ID and name; accept reports from day or previous day."""
    items = payload.get('RESULT',{}).get('OIL',[])
    if isinstance(items,dict):
        items=[items]
    matches=[r for r in items if r.get('UNI_ID') == master['opinet_id'] and name_matches({'name':r.get('OS_NM')},master)]
    if len(matches)!=1:
        return None
    raw=matches[0]
    result={'id':master['id'],'opinet_id':master['opinet_id'],'name':master['name'],'route':master['route'],'direction':master['direction'],'brand':BRANDS.get(raw.get('POLL_DIV_CD') or raw.get('POLL_DIV_CO'),master.get('brand')),'source':'OPINET','price_dates':{},'gas':None,'diesel':None,'lpg':None}
    dates={day,(date.fromisoformat(day)-timedelta(days=1)).isoformat()}
    prices=raw.get('OIL_PRICE',[])
    if isinstance(prices,dict):
        prices=[prices]
    for p in prices:
        fuel=PRODUCTS.get(p.get('PRODCD'))
        if not fuel:continue
        rawdate=str(p.get('TRADE_DT','')).replace('-','')
        if len(rawdate)!=8 or not rawdate.isdigit():continue
        dt=rawdate[:4]+'-'+rawdate[4:6]+'-'+rawdate[6:]
        val=valid_price(p.get('PRICE'))
        if dt in dates and val is not None and dt >= result['price_dates'].get(fuel,''):
            result[fuel]=val;result['price_dates'][fuel]=dt
    return result if any(result[f] is not None for f in PRODUCTS.values()) else None

def merge_new(rows, supplements, registry, day):
    masters=new_registry(registry,day)
    # A row may match only one master; a master may match only one row.
    pairs={m['id']:[r for r in rows if ex_matches(r,m)] for m in masters}
    resolved=[]; used=set()
    for m in masters:
        matches=pairs[m['id']]
        if len(matches)==1 and sum(matches[0] in v for v in pairs.values())==1:
            r=matches[0]
            resolved.append(dict(r, id=m['id'],ex_id=r['id'],source='EX',name=m['name'],route=m['route'],direction=m['direction'],brand=r.get('brand') or m.get('brand')))
            used.add(r['id'])
        else:
            sup=[r for r in supplements if r.get('id')==m['id'] and r.get('opinet_id')==m.get('opinet_id') and m.get('opinet_id') and r.get('source')=='OPINET']
            if len(sup)==1:
                resolved.append(sup[0])
    return resolved, [r for r in rows if r['id'] not in used]
