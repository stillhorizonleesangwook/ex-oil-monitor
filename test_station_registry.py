import json
import unittest
from pathlib import Path
from station_registry import load_registry, merge_new, parse_opinet
from validate import validate

DAY='2026-12-31'
REG=load_registry()
M=next(s for s in REG['stations'] if s['id']=='NEW-HC-HAM')
class RegistryTests(unittest.TestCase):
    def test_counts_and_brands(self):
        ids=[x['id'] for x in REG['stations']]
        self.assertEqual(len(set(ids)),230)
        self.assertEqual(sum(x.get('effective') is not None for x in REG['stations']),4)
        self.assertEqual(sum(x.get('brand')=='AD' and not x.get('effective') for x in REG['stations']),210)
    def test_unidentified_code_not_mapped(self):
        mapped,pending=merge_new([{'id':'B00299','name':None,'route':None,'direction':'울산','brand':'AD'}],[],REG,DAY)
        self.assertEqual(mapped,[]); self.assertEqual(pending[0]['id'],'B00299')
    def test_named_route_match_and_duplicate(self):
        x={'id':'BNEW','name':'합천호(함양)주유소','route':'함양울산선','gas':1700}
        mapped,pending=merge_new([x],[],REG,DAY)
        self.assertEqual(mapped[0]['id'],M['id']);self.assertEqual(mapped[0]['ex_id'],'BNEW');self.assertEqual(pending,[])
        mapped,pending=merge_new([x,dict(x,id='BNEW2')],[],REG,DAY)
        self.assertEqual(mapped,[]);self.assertEqual(len(pending),2)
    def test_opinet_identity_and_freshness(self):
        r={'UNI_ID':M['opinet_id'],'OS_NM':'㈜케이알산업 합천호(상)주유소','POLL_DIV_CD':'RTX','OIL_PRICE':[{'PRODCD':'B027','PRICE':'1,796','TRADE_DT':'20261230'},{'PRODCD':'D047','PRICE':'1791','TRADE_DT':'20261228'}]}
        d={'RESULT':{'OIL':[r]}}
        row=parse_opinet(d,M,DAY)
        self.assertEqual(row['gas'],1796);self.assertIsNone(row['diesel']);self.assertEqual(row['price_dates']['gas'],'2026-12-30')
        r['UNI_ID']='wrong';self.assertIsNone(parse_opinet(d,M,DAY))
    def test_current_snapshot_revalidation_and_extension(self):
        d=json.loads(Path('docs/data/2026-12-31.json').read_text())
        roster=json.loads(Path('roster_baseline.json').read_text())
        validate(d,roster,DAY,registry=REG,emit=lambda _:None)
        raw=dict(d,stations=d['stations']+[{'id':'B00299','direction':'울산','brand':'AD'},{'id':'BNEW','name':'합천호(함양)주유소','route':'함양울산선','gas':1796}])
        r=validate(raw,roster,DAY,True,registry=REG,emit=lambda _:None)
        self.assertEqual(r['target'],230);self.assertEqual(len(r['stations']),226)
        self.assertEqual(r['coverage']['source_count'],228);self.assertEqual(r['coverage']['new_ex_count'],1)
        self.assertEqual(r['coverage']['pending_candidates'][0]['id'],'B00299')
        self.assertEqual(validate(r,roster,DAY,registry=REG,emit=lambda _:None),r)
if __name__=='__main__':unittest.main()
