import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from storage import *

def example():
    d=empty()
    g=new_record(title="Python",area=AREAS[1],date="2026-12-18",horizon="短期",deadline="",reason="学習",criteria="アプリ作成",progress=20,state="進行中")
    s=new_record(title="小さく試す",date="2026-12-18",goal_id=g["id"],approach="練習",actions="1問",resources="",risks="",state="進行中")
    p=new_record(title="本命",date="2026-12-18",strategy_id=s["id"],kind=PLAN_TYPES[0],approach="練習",benefits="",risks="",resources="",trigger="",state="候補")
    r=new_record(title="振り返り",date="2026-12-18",strategy_id=s["id"],result="確認",learning="",decision="継続",next_step="")
    d["goals"]=[g]; d["strategies"]=[s]; d["plans"]=[p]; d["reviews"]=[r]
    d["situations"]=[new_record(title="現状",area=AREAS[0],date="2026-12-18",facts="",issues="",resources="",next_step="")]
    d["swot"]=[new_record(title="経験",area=AREAS[0],date="2026-12-18",kind="強み",note="")]
    return d

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Store(Path(self.tmp.name)/"test.json")
    def tearDown(self): self.tmp.cleanup()
    def test_empty(self): self.assertEqual(self.db.load(),empty())
    def test_roundtrip(self):
        d=example()
        self.db.save(d)
        self.assertEqual(self.db.load(),d)
    def test_restore(self):
        d=example()
        self.assertEqual(self.db.restore(encode(d)),d)
    def test_invalid_preserves(self):
        d=example(); self.db.save(d)
        with self.assertRaises(ValueError): self.db.restore(b'{"version":99}')
        self.assertEqual(self.db.load(),d)
    def test_reference(self):
        d=example(); d["goals"]=[]
        with self.assertRaises(ValueError): validate(d)
    def test_dependents(self):
        d=example()
        self.assertEqual(dependent_count(d,"goals",d["goals"][0]["id"]),1)
        self.assertEqual(dependent_count(d,"strategies",d["strategies"][0]["id"]),2)
    def test_duplicate_plan(self):
        d=example(); p=dict(d["plans"][0]); p["id"]=new_record()["id"]; d["plans"].append(p)
        with self.assertRaises(ValueError): validate(d)
    def test_progress(self):
        d=example();d["goals"][0]["progress"]=101
        with self.assertRaises(ValueError): validate(d)
    def test_csv(self):
        d=example();d["goals"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),6)
            self.assertIn("'=1+1",z.read("goals.csv").decode("utf-8-sig"))
    def test_summary(self):
        self.assertEqual(summarize(example()),dict(goals=1,active=1,plans=1,reviews=1))

if __name__=="__main__": unittest.main()
