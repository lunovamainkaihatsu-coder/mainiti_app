import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from storage import *

class Tests(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.cid=uid()
        self.db["challenges"]=[dict(id=self.cid,title="試作",category="学習",reason="興味",status="実践中",created="2027-01-02")]
        self.db["plans"]=[dict(id=uid(),challenge_id=self.cid,start="2027-01-02",end="2027-01-05",purpose="試す",criteria="確認")]
        self.db["resources"]=[dict(id=uid(),challenge_id=self.cid,minutes=60,budget=1000,preparation="")]
        self.db["logs"]=[dict(id=uid(),challenge_id=self.cid,date="2027-01-02",title="試した",detail="",minutes=30,cost=200)]
        self.db["actions"]=[dict(id=uid(),challenge_id=self.cid,title="実行",due="2027-01-02",done=True,note="")]
    def test_roundtrip(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            self.assertEqual(load(p),empty())
            save(self.db,p)
            self.assertEqual(load(p),self.db)
    def test_aggregation(self):
        self.assertEqual(usage(self.db,self.cid),(30,200))
        self.assertEqual(action_progress(self.db,self.cid),(1,1))
    def test_delete(self):
        delete_challenge(self.db,self.cid)
        self.assertEqual(self.db,empty())
    def test_date_order(self):
        self.db["plans"][0]["end"]="2027-01-01"
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_invalid_cost(self):
        self.db["logs"][0]["cost"]=-1
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_bad_reference(self):
        self.db["actions"][0]["challenge_id"]="missing"
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_duplicate_resource(self):
        self.db["resources"].append(dict(self.db["resources"][0],id=uid()))
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_invalid_backup(self):
        for raw in (b"[]",b"{}",b"{",b'{"version":true}'):
            with self.assertRaises(ValueError):
                loads(raw)
    def test_preserves_previous(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            save(self.db,p)
            old=p.read_bytes()
            self.db["logs"][0]["minutes"]=-1
            with self.assertRaises(ValueError):
                save(self.db,p)
            self.assertEqual(p.read_bytes(),old)

if __name__=="__main__":
    unittest.main()
