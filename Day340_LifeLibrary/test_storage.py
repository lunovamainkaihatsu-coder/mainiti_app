import io
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from storage import *

DAY=date(2026,12,19)
def sample():
    d=empty()
    common=dict(category=CATEGORIES[0],date=DAY.isoformat())
    d["books"]=[record(title="Python入門",author="著者",status="読書中",summary="基本",impression="",**common)]
    d["knowledge"]=[record(title="for",source="本",content="反復処理",example="リスト",tags="Python",**common)]
    d["quotes"]=[record(title="メモ",source="自分",quote="試す",reflection="",**common)]
    d["actions"]=[record(title="実践",source="本",status="いつか",action="練習",result="",**common)]
    d["cards"]=[record(title="forとは？",source="本",answer="反復",due=DAY.isoformat(),interval=0,reviews=0,**common)]
    d["outlines"]=[record(title="学びのまとめ",audience="初心者",purpose="学ぶ",outline="第1章",references="本",**common)]
    return d

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Store(Path(self.tmp.name)/"library.json")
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
    def test_duplicate_id(self):
        d=sample();d["cards"][0]["id"]=d["books"][0]["id"]
        with self.assertRaises(ValueError): validate(d)
    def test_due(self):
        d=sample();self.assertEqual(len(due_cards(d,DAY)),1)
        review_card(d["cards"][0],"good",DAY)
        self.assertEqual(d["cards"][0]["due"],"2026-12-21")
        self.assertEqual(len(due_cards(d,DAY)),0)
        self.assertEqual(d["cards"][0]["reviews"],1)
    def test_interval(self):
        r=sample()["cards"][0]
        r["interval"]=80
        self.assertEqual(review_card(r,"good",DAY)["interval"],90)
        self.assertEqual(review_card(r,"again",DAY)["interval"],1)
        self.assertEqual(review_card(r,"hard",DAY)["interval"],1)
    def test_invalid_card(self):
        d=sample();d["cards"][0]["answer"]=""
        with self.assertRaises(ValueError): validate(d)
    def test_exports(self):
        d=sample();d["books"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),6)
            self.assertIn("'=1+1",z.read("books.csv").decode("utf-8-sig"))
        self.assertIn("第1章",markdown_outline(d["outlines"][0]).decode())
    def test_counts(self):
        r=counts(sample())[0]
        self.assertEqual((r["書籍"],r["知識"],r["言葉"],r["カード"]),(1,1,1,1))

if __name__=="__main__": unittest.main()
