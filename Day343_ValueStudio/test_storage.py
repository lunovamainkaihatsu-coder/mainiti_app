import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from storage import *

def sample():
    d=empty();common=dict(date="2026-12-22")
    resource=record(title="Python",kind="スキル",description="学習",usage="アプリ",**common)
    need=record(title="記録管理",audience="個人",problem="記録が散らばる",evidence="",existing="",**common)
    idea=record(title="記録アプリ",kind="アプリ",resource_id=resource["id"],need_id=need["id"],concept="記録を整理",state="構想",demand=3,feasibility=4,uniqueness=2,basis="仮説",**common)
    ref=dict(idea_id=idea["id"],**common)
    d["resources"]=[resource];d["needs"]=[need];d["ideas"]=[idea]
    d["targets"]=[record(title="個人",audience="個人",problem="",scene="",channel="",**ref)]
    d["values"]=[record(title="整理",benefit="探しやすい",difference="",delivery="",pricing="",**ref)]
    d["tests"]=[record(title="検証",hypothesis="",method="",criteria="",state="未実施",result="",next_step="",**ref)]
    d["tasks"]=[record(title="試作",deadline="",action="作る",state="完了",**ref)]
    return d
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Store(Path(self.tmp.name)/"studio.json")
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
    def test_reference(self):
        d=sample();d["ideas"]=[]
        with self.assertRaises(ValueError): validate(d)
    def test_optional_reference(self):
        d=sample();d["ideas"][0]["need_id"]="";d["needs"]=[]
        self.assertEqual(validate(d),d)
    def test_dependents(self):
        d=sample();self.assertEqual(dependent_count(d,"ideas",d["ideas"][0]["id"]),4)
    def test_evaluation(self):
        r=sample()["ideas"][0];self.assertEqual(evaluation(r),3)
        r["demand"]=0;self.assertIsNone(evaluation(r))
    def test_invalid_rating(self):
        d=sample();d["ideas"][0]["demand"]=6
        with self.assertRaises(ValueError): validate(d)
    def test_task_summary(self):
        d=sample();self.assertEqual(task_summary(d,d["ideas"][0]["id"]),(1,1))
    def test_csv(self):
        d=sample();d["ideas"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),7)
            self.assertIn("'=1+1",z.read("ideas.csv").decode("utf-8-sig"))
if __name__=="__main__": unittest.main()
