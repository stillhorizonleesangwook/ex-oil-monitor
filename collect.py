import os,json,urllib.request,urllib.parse,datetime,pathlib
from zoneinfo import ZoneInfo
from station_registry import load_registry, new_registry, parse_opinet, ex_matches
D=pathlib.Path('docs/data'); D.mkdir(parents=True,exist_ok=True)
def get(url,params):
 try:
  with urllib.request.urlopen(url+'?'+urllib.parse.urlencode(params),timeout=45) as r:return json.load(r)
 except Exception: raise RuntimeError('API request failed: '+url) from None
def price(x):
 try:
  v=float(str(x).replace(',','').replace('원','').strip());return v if 0<v<10000 else None
 except (ValueError,TypeError):return None
def collect():
 rows={}; seen=set()
 for page in range(1,31):
  j=get('https://data.ex.co.kr/openapi/business/curStateStation',dict(key=os.environ['EX_API_KEY'],type='json',numOfRows=100,pageNo=page))
  a=j.get('list')
  if not isinstance(a,list):raise RuntimeError('Unexpected EX response')
  if not a:break
  ids=tuple(str(x.get('serviceAreaCode','')) for x in a)
  if ids in seen:
   print('WARNING: repeated page; pagination may be unsupported');break
  seen.add(ids)
  for x in a:
   k=str(x.get('serviceAreaCode','')).strip()
   if not k:raise RuntimeError('Missing station code')
   rows[k]=dict(id=k,name=x.get('serviceAreaName',''),route=x.get('routeName',''),direction=x.get('direction',''),brand=x.get('oilCompany',''),gas=price(x.get('gasolinePrice')),diesel=price(x.get('diselPrice')),lpg=price(x.get('lpgPrice')))
  print('EX page',page,'rows',len(a),'unique',len(rows),'total',j.get('totalCount'))
  if str(j.get('totalCount','')).isdigit() and len(rows)>=int(j['totalCount']):break
 else:raise RuntimeError('Page limit exceeded')
 if not rows or not any(x['gas'] or x['diesel'] for x in rows.values()):raise RuntimeError('No valid prices')
 j=get('https://www.opinet.co.kr/api/avgAllPrice.do',dict(certkey=os.environ['OPINET_API_KEY'],out='json'))
 codes={'B027':'gas','D047':'diesel','K015':'lpg'}
 national={codes[x['PRODCD']]:dict(price=price(x['PRICE']),date=x.get('TRADE_DT')) for x in j['RESULT']['OIL'] if x['PRODCD'] in codes}
 if not national:
  try:
   j=get('https://www.opinet.co.kr/api/avgAllPrice.do',dict(code=os.environ['OPINET_API_KEY'],out='json'))
   national={codes[str(x['PRODCD']).strip()]:dict(price=price(x['PRICE']),date=x.get('TRADE_DT')) for x in j['RESULT']['OIL'] if str(x.get('PRODCD','')).strip() in codes}
  except Exception: print('WARNING: alternative Opinet request failed')
 for k in codes.values():
  if not national.get(k,{}).get('price'):
   national[k]=dict(price=None,date=None)
   print('WARNING: missing national average for '+k)
 print('National product codes:', ','.join(str(x.get('PRODCD','')) for x in j['RESULT']['OIL']))
 now=datetime.datetime.now(ZoneInfo('Asia/Seoul')); day=now.date().isoformat()
 registry=load_registry()
 supplements=[]
 for master in new_registry(registry,day):
  if not master.get('opinet_id') or any(ex_matches(r,master) for r in rows.values()):continue
  try:
   detail=get('https://www.opinet.co.kr/api/detailById.do',dict(certkey=os.environ['OPINET_API_KEY'],out='json',id=master['opinet_id']))
   row=parse_opinet(detail,master,day)
   if row:supplements.append(row)
   else:print('WARNING: no recent verified Opinet price for '+master['id'])
  except Exception:print('WARNING: Opinet station lookup unavailable for '+master['id'])
 data=dict(date=day,collected=now.isoformat(),target=len(registry['stations']),stations=list(rows.values()),national=national,supplements=supplements)
 (D/(day+'.json')).write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
 (D/'index.json').write_text(json.dumps(sorted(p.stem for p in D.glob('????-??-??.json'))),encoding='utf-8')
 print('Collected:',len(rows))
if __name__=='__main__':collect()
