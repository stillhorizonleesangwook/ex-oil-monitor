import unittest
from copy import deepcopy
from validate import validate

DAY = "2026-12-23"
ROSTER = {"ids":["A","B"],"source":"test"}
def payload():
    return {"date":DAY, "target":2, "stations":[{"id":"A","gas":1700},{"id":"B","gas":1800}],
            "national":{k:{"price":1700,"date":"20261223"} for k in ("gas","diesel","lpg")}}
def run(data, prepare=True):
    return validate(data, ROSTER, DAY, prepare, emit=lambda _:None)
class Tests(unittest.TestCase):
    def test_matching(self):
        self.assertEqual(run(payload())["coverage"]["source_count"],2)
    def test_new_id_quarantined(self):
        p = payload(); p["stations"].append({"id":"C","name":"candidate","gas":1900})
        r = run(p)
        self.assertEqual([x["id"] for x in r["stations"]],["A","B"])
        self.assertEqual(r["coverage"]["source_count"],3)
        self.assertEqual(r["coverage"]["pending_candidates"][0]["id"],"C")
        self.assertEqual(run(r,False),r)
    def test_replacement_not_count_pass(self):
        p = payload(); p["stations"][1]["id"] = "C"
        with self.assertRaisesRegex(ValueError,"Missing baseline"): run(p)
    def test_duplicate(self):
        p = payload(); p["stations"].append(deepcopy(p["stations"][0]))
        with self.assertRaisesRegex(ValueError,"duplicate"): run(p)
    def test_stale_opinet(self):
        p = payload(); p["national"]["lpg"]["date"]="20261222"
        with self.assertRaisesRegex(ValueError,"Invalid national"): run(p)
    def test_invalid_opinet(self):
        p = payload(); p["national"]["diesel"]["price"] = -1
        with self.assertRaisesRegex(ValueError,"Invalid national"): run(p)
    def test_wrong_day(self):
        p = payload(); p["date"]="2026-12-22"
        with self.assertRaisesRegex(ValueError,"Wrong snapshot day"): run(p)
    def test_published_unknown_rejected(self):
        p=payload();p["stations"].append({"id":"C","gas":1900})
        with self.assertRaisesRegex(ValueError,"Unreviewed IDs"):run(p,False)
    def test_forged_coverage(self):
        p=run(payload());p["coverage"]["source_count"]=3
        with self.assertRaisesRegex(ValueError,"coverage"):run(p,False)
if __name__=="__main__":
    unittest.main()
