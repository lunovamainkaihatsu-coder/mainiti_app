import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image
from storage import *

def sample():
    d=empty()
    d["exhibits"].append(record(title="Pythonアプリ",kind="作品",area="技術・開発",date="2026-12-21",description="自主制作",role="開発",skills="Python",result="完成",evidence="",favorite=True,image=""))
    return d

def picture():
    b=io.BytesIO()
    Image.new("RGB",(40,60),"gold").save(b,"PNG")
    return normalize_image(b.getvalue())

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Store(Path(self.tmp.name)/"museum.json")
    def tearDown(self): self.tmp.cleanup()
    def test_empty(self): self.assertEqual(self.db.load(),empty())
    def test_roundtrip(self):
        d=sample();d["exhibits"][0]["image"]=picture()
        self.db.save(d);self.assertEqual(self.db.load(),d)
    def test_restore_image(self):
        d=sample();d["exhibits"][0]["image"]=picture()
        self.assertEqual(self.db.restore(encode(d)),d)
        with Image.open(io.BytesIO(decode_image(self.db.load()["exhibits"][0]["image"]))) as im:
            self.assertEqual(im.format,"JPEG")
    def test_invalid_restore(self):
        d=sample();self.db.save(d)
        with self.assertRaises(ValueError): self.db.restore(b'{"version":2}')
        self.assertEqual(self.db.load(),d)
    def test_invalid_image(self):
        d=sample();d["exhibits"][0]["image"]="%%%invalid"
        with self.assertRaises(ValueError): validate(d)
    def test_duplicate(self):
        d=sample();d["exhibits"].append(dict(d["exhibits"][0]))
        with self.assertRaises(ValueError): validate(d)
    def test_filters(self):
        d=sample()
        self.assertEqual(len(filter_rows(d,kind="作品",year="2026",query="python",favorite=True)),1)
        self.assertEqual(filter_rows(d,kind="実績"),[])
    def test_portfolio(self):
        d=sample();r=d["exhibits"][0];r["image"]=picture()
        with zipfile.ZipFile(io.BytesIO(portfolio_zip([r],"作品集",True))) as z:
            self.assertIn("images/"+r["id"]+".jpg",z.namelist())
            self.assertIn("Pythonアプリ",z.read("portfolio.md").decode())
            self.assertIsNone(z.testzip())
        with zipfile.ZipFile(io.BytesIO(portfolio_zip([r],"作品集",False))) as z:
            self.assertEqual(set(z.namelist()),{"portfolio.md","exhibits.csv"})
    def test_csv(self):
        d=sample();d["exhibits"][0]["title"]="=1+1"
        s=csv_bytes(d["exhibits"]).decode("utf-8-sig")
        self.assertIn("'=1+1",s)
        self.assertNotIn(",image",s.splitlines()[0])

if __name__=="__main__": unittest.main()
