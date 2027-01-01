import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from storage import *

class Tests(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.goal=dict(id=uid(),year=2027,category="学習",title="Python",detail="学習",status="進行中")
        self.db["goals"]=[self.goal]
        self.plan=dict(id=uid(),year=2027,month=1,goal_id=self.goal["id"],title="試作",detail="",status="ひと区切り")
        self.db["plans"]=[self.plan]
        self.db["challenges"]=[dict(id=uid(),year=2027,date="2027-01-01",title="挑戦",category="学習",experience="試した",learning="気づき")]
    def test_roundtrip(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            self.assertEqual(load(p),empty())
            save(self.db,p)
            self.assertEqual(load(p),self.db)
    def test_monthly_stats(self):
        self.assertEqual(monthly_stats(self.db,2027)[0],{"月":1,"計画":1,"ひと区切り":1,"挑戦記録":1})
        self.assertEqual(monthly_stats(self.db,2026)[0]["計画"],0)
    def test_remove_goal(self):
        remove_goal(self.db,self.goal["id"])
        self.assertEqual(self.plan["goal_id"],"")
        self.assertEqual(len(self.db["plans"]),1)
        dumps(self.db)
    def test_cross_year(self):
        self.plan["year"]=2028
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_bad_date(self):
        self.db["challenges"][0]["date"]="2028-01-01"
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_duplicate_review(self):
        r=dict(id=uid(),year=2027,month=1,reflection="",keep="",change="")
        self.db["reviews"]=[r,dict(r,id=uid())]
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_bad_backup(self):
        for raw in (b"[]",b"{}",b"{",b'{"version":true}'):
            with self.assertRaises(ValueError):
                loads(raw)
    def test_previous_save_retained(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            save(self.db,p)
            old=p.read_bytes()
            self.plan["month"]=99
            with self.assertRaises(ValueError):
                save(self.db,p)
            self.assertEqual(p.read_bytes(),old)

if __name__=="__main__":
    unittest.main()
