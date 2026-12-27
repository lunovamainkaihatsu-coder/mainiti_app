import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import date
from storage import *

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.db["activities"]=[dict(id=uid(),title="読書",category="趣味・自由時間",minutes=30,date="2026-12-28",note=""),
                               dict(id=uid(),title="休憩",category="休息",minutes=20,date="2026-12-28",note="")]
    def test_time(self):
        self.assertEqual(margin(totals(self.db["activities"],"2026-12-28")),50)
        self.assertEqual(margin(totals(self.db["activities"],"2026-12-29")),0)
    def test_week(self):
        self.assertEqual(week_days(date(2026,12,31)),["2026-12-28","2026-12-29","2026-12-30","2026-12-31","2027-01-01","2027-01-02","2027-01-03"])
    def test_roundtrip(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            self.assertEqual(load(p),empty())
            save(self.db,p)
            self.assertEqual(load(p),self.db)
    def test_activity_limit(self):
        self.db["activities"][0]["minutes"]=1440
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_plan_limit(self):
        self.db["ideal"]["睡眠"]=900
        self.db["ideal"]["仕事"]=600
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_bad_backup(self):
        for raw in (b"[]",b"{}",b"{",b'{"version":true}'):
            with self.assertRaises(ValueError):
                loads(raw)
    def test_duplicate_id(self):
        self.db["activities"].append(self.db["activities"][0])
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_old_data_retained(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            save(self.db,p)
            old=p.read_bytes()
            self.db["activities"][0]["category"]="不正"
            with self.assertRaises(ValueError):
                save(self.db,p)
            self.assertEqual(old,p.read_bytes())

if __name__=="__main__":
    unittest.main()
