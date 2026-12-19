import io
import tempfile
import unittest
import zipfile
from datetime import date,timedelta
from pathlib import Path
from storage import *

DAY=date(2026,12,20)
def sample():
    d=empty()
    h=record(title="読書",area="学習",date=DAY.isoformat(),purpose="学習",minimum="1ページ",cue="朝",days=[0,2,4],state="試している",favorite=True)
    d["habits"].append(h);ref=dict(habit_id=h["id"],date=DAY.isoformat())
    d["logs"].append(record(state="実践した",note="",**ref))
    d["experiments"].append(record(title="1週間",end="2026-12-26",hypothesis="気軽に",method="1ページ",state="実験中",result="",**ref))
    d["improvements"].append(record(issue="忙しい",change="1行",reflection="",**ref))
    d["stacks"].append(record(anchor="朝食",action="読書",note="",**ref))
    return d

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Store(Path(self.tmp.name)/"data.json")
    def tearDown(self): self.tmp.cleanup()
    def test_empty(self): self.assertEqual(self.db.load(),empty())
    def test_roundtrip(self):
        d=sample();self.db.save(d);self.assertEqual(self.db.load(),d)
    def test_restore(self):
        d=sample();self.assertEqual(self.db.restore(encode(d)),d)
    def test_invalid_restore(self):
        d=sample();self.db.save(d)
        with self.assertRaises(ValueError): self.db.restore(b'{"version":2}')
        self.assertEqual(self.db.load(),d)
    def test_orphan(self):
        d=sample();d["habits"]=[]
        with self.assertRaises(ValueError): validate(d)
    def test_duplicate_log(self):
        d=sample();r=dict(d["logs"][0]);r["id"]=record()["id"];d["logs"].append(r)
        with self.assertRaises(ValueError): validate(d)
    def test_upsert(self):
        d=sample();h=d["habits"][0]["id"]
        upsert_log(d,h,DAY,"少し実践した","変更")
        self.assertEqual(len(d["logs"]),1)
        self.assertEqual(d["logs"][0]["note"],"変更")
    def test_rate(self):
        d=sample();h=d["habits"][0]["id"]
        upsert_log(d,h,DAY+timedelta(days=1),"お休み","")
        upsert_log(d,h,DAY+timedelta(days=2),"実践しなかった","")
        self.assertEqual(summary(d,DAY,DAY+timedelta(days=6))["実践率"],50.0)
        self.assertIsNone(summary(d,DAY+timedelta(days=1),DAY+timedelta(days=1))["実践率"])
    def test_daily(self):
        self.assertEqual(len(daily_counts(sample(),DAY,DAY+timedelta(days=6))),7)
    def test_invalid_experiment(self):
        d=sample();d["experiments"][0]["end"]="2026-12-19"
        with self.assertRaises(ValueError): validate(d)
    def test_csv(self):
        d=sample();d["habits"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),5)
            self.assertIn("'=1+1",z.read("habits.csv").decode("utf-8-sig"))

if __name__=="__main__": unittest.main()
