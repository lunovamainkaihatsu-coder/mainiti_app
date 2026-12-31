import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from storage import *

class Tests(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.row=dict(id=uid(),year=2026,month=12,kind="挑戦",category="学習",title="Python",detail="試作",learning="発見")
        self.db["entries"]=[self.row,dict(self.row,id=uid(),year=2025,title="前の年")]
        self.db["themes"]=[dict(id=uid(),year=2027,title="新しいテーマ",detail="余白")]
        self.db["plans"]=[dict(id=uid(),year=2027,category="生活",title="計画",reason="理由",action="一歩")]
    def test_roundtrip(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            self.assertEqual(load(p),empty())
            save(self.db,p)
            self.assertEqual(load(p),self.db)
    def test_year_filter(self):
        self.assertEqual(year_rows(self.db,"entries",2026),[self.row])
        self.assertEqual(month_counts(self.db,2026)[12],1)
        self.assertEqual(sum(month_counts(self.db,2027).values()),0)
    def test_report(self):
        report=annual_text(self.db,2026)
        self.assertIn("Python",report)
        self.assertIn("新しいテーマ",report)
        self.assertNotIn("前の年",report)
    def test_invalid_month(self):
        self.row["month"]=13
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_duplicate_review(self):
        r=dict(id=uid(),year=2026,category="生活",reflection="",keep="",change="")
        self.db["reviews"]=[r,dict(r,id=uid())]
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_duplicate_theme(self):
        self.db["themes"].append(dict(self.db["themes"][0],id=uid()))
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
            self.row["year"]=0
            with self.assertRaises(ValueError):
                save(self.db,p)
            self.assertEqual(old,p.read_bytes())

if __name__=="__main__":
    unittest.main()
