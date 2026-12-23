import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from storage import *

def sample():
    d=empty();c={"date":"2026-12-24"}
    k=record(title="経営メモ",area="経営・戦略",source="本",summary="要点",application="",**c)
    s=record(title="試作戦略",area="技術・品質",horizon="短期",goal="試作",approach="小さく試す",steps="",state="進行中",**c)
    p=record(title="利用者数",unit="人",direction="以上",target=100.0,deadline="",definition="月間利用者",**c)
    d["knowledge"]=[k];d["strategies"]=[s];d["kpis"]=[p]
    d["philosophy"]=[record(title="理念",mission="価値提供",vision="",values="",principle="",**c)]
    d["competitors"]=[record(title="比較",audience="",product="",strengths="",weaknesses="",difference="",source="",**c)]
    d["models"]=[record(title="モデル",audience="",value="",channels="",relationship="",revenue="",resources="",activities="",partners="",costs="",**c)]
    d["practice"]=[record(title="試作",knowledge_id=k["id"],strategy_id=s["id"],hypothesis="",action="",result="",learning="",next_step="",**c)]
    d["measurements"]=[record(kpi_id=p["id"],actual=20.0,note="",**c)]
    return d
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Store(Path(self.tmp.name)/"lab.json")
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
    def test_kpi(self):
        k=sample()["kpis"][0]
        self.assertEqual(kpi_status(k,100),"目標範囲内")
        self.assertEqual(kpi_status(k,99),"目標範囲外")
        self.assertEqual(kpi_status(k,None),"未計測")
        k["direction"]="以下";self.assertEqual(kpi_status(k,99),"目標範囲内")
    def test_upsert_and_history(self):
        d=sample();uid=d["kpis"][0]["id"]
        upsert_measurement(d,uid,"2026-12-24",25,"修正")
        upsert_measurement(d,uid,"2026-12-25",35,"")
        self.assertEqual([r["actual"] for r in history(d,uid)],[25,35])
    def test_duplicate_measurement(self):
        d=sample();r=dict(d["measurements"][0]);r["id"]=record()["id"];d["measurements"].append(r)
        with self.assertRaises(ValueError): validate(d)
    def test_orphan_and_dependents(self):
        d=sample();self.assertEqual(dependents(d,"kpis",d["kpis"][0]["id"]),1)
        d["kpis"]=[]
        with self.assertRaises(ValueError): validate(d)
    def test_nonfinite(self):
        d=sample();d["kpis"][0]["target"]=float("nan")
        with self.assertRaises(ValueError): validate(d)
    def test_plan(self):
        s=plan_export(sample(),"事業計画",["philosophy","kpis"]).decode()
        self.assertIn("理念",s);self.assertIn("20 人",s);self.assertNotIn("試作戦略",s)
    def test_csv(self):
        d=sample();d["knowledge"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),8)
            self.assertIn("'=1+1",z.read("knowledge.csv").decode("utf-8-sig"))
if __name__=="__main__": unittest.main()
