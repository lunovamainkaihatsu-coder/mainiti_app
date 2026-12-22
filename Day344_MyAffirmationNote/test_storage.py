import io
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from storage import *

DAY=date(2026,12,23)
def sample():
    d=empty();common=dict(date=DAY.isoformat())
    d["strengths"]=[record(title="好奇心",category="学習・仕事",note="",**common)]
    d["steps"]=[record(title="少し休んだ",category="休息・気遣い",note="",**common)]
    d["words"]=[record(title="応援",message="自分のペースで",favorite=True,**common),record(title="非表示",message="別の言葉",favorite=False,**common)]
    d["thoughts"]=[record(title="振り返り",facts="学習した",feelings="",interpretation="",alternative="",support="",**common)]
    d["letters"]=[record(title="未来へ",message="こんにちは",open_on="2027-01-01",**common)]
    return d
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Store(Path(self.tmp.name)/"note.json")
    def tearDown(self): self.tmp.cleanup()
    def test_empty(self): self.assertEqual(self.db.load(),empty())
    def test_roundtrip(self):
        d=sample();self.db.save(d);self.assertEqual(self.db.load(),d)
    def test_restore(self):
        d=sample();self.assertEqual(self.db.restore(encode(d)),d)
    def test_invalid_preserves(self):
        d=sample();self.db.save(d)
        with self.assertRaises(ValueError): self.db.restore(b'{"version":2}')
        self.assertEqual(self.db.load(),d)
    def test_duplicate(self):
        d=sample();d["words"].append(dict(d["words"][0]))
        with self.assertRaises(ValueError): validate(d)
    def test_calendar(self):
        grid=month_grid(sample(),2026,12)
        self.assertEqual(sum(cell.endswith("●") for week in grid for cell in week),1)
        self.assertFalse(any(cell.endswith("●") for week in month_grid(sample(),2027,1) for cell in week))
    def test_support_opt_in(self):
        self.assertEqual([r["title"] for r in support_pool(sample())],["応援"])
    def test_letter_date(self):
        d=sample();d["letters"][0]["open_on"]="2026-12-22"
        with self.assertRaises(ValueError): validate(d)
    def test_report(self):
        s=report(sample(),DAY,DAY,["steps"]).decode()
        self.assertIn("少し休んだ",s);self.assertNotIn("未来へ",s)
    def test_csv(self):
        d=sample();d["words"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),5)
            self.assertIn("'=1+1",z.read("words.csv").decode("utf-8-sig"))
if __name__=="__main__": unittest.main()
