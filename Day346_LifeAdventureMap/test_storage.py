import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image
from storage import *

def sample():
    d=empty();c=dict(region="学習・知識",date="2026-12-25")
    i=record(title="新しい知識",note="気になる",**c)
    q=record(title="読書",interest_id=i["id"],state="いつか",purpose="",step="1ページ",note="",**c)
    l=record(title="本を読んだ",quest_id=q["id"],place="",note="読書",discovery="面白い言葉",image="",favorite=True,**c)
    d["interests"]=[i];d["quests"]=[q];d["logs"]=[l];d["discoveries"]=[record(title="気づき",log_id=l["id"],note="面白い言葉",**c)]
    return d

def picture():
    b=io.BytesIO();Image.new("RGB",(50,60),"green").save(b,"PNG")
    return normalize_image(b.getvalue())

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Store(Path(self.tmp.name)/"data.json")
    def tearDown(self):self.tmp.cleanup()
    def test_empty(self):self.assertEqual(self.db.load(),empty())
    def test_roundtrip(self):
        d=sample();d["logs"][0]["image"]=picture();self.db.save(d);self.assertEqual(self.db.load(),d)
    def test_restore_photo(self):
        d=sample();d["logs"][0]["image"]=picture();self.assertEqual(self.db.restore(encode(d)),d)
        with Image.open(io.BytesIO(decode_image(self.db.load()["logs"][0]["image"]))) as im:self.assertEqual(im.format,"JPEG")
    def test_invalid_preserves(self):
        d=sample();self.db.save(d)
        with self.assertRaises(ValueError):self.db.restore(b'{"version":2}')
        self.assertEqual(self.db.load(),d)
    def test_bad_photo(self):
        d=sample();d["logs"][0]["image"]="%%%%"
        with self.assertRaises(ValueError):validate(d)
    def test_orphan(self):
        d=sample();d["quests"]=[]
        with self.assertRaises(ValueError):validate(d)
    def test_dependents(self):
        d=sample();self.assertEqual(dependents(d,"interests",d["interests"][0]["id"]),1)
    def test_filter(self):
        d=sample();self.assertEqual(len(filter_rows(d,"logs",region="学習・知識",query="読書",year="2026",favorite=True)),1)
        self.assertEqual(filter_rows(d,"logs",region="旅・自然"),[])
    def test_map(self):
        r=region_counts(sample())[1]
        self.assertEqual([r[k] for k in ("興味","クエスト","冒険記録","発見")],[1,1,1,1])
    def test_pool(self):
        d=sample();self.assertTrue(any(uid for a,t,uid in idea_pool(d,"学習・知識")))
        d["quests"][0]["state"]="体験済み";self.assertFalse(any(uid for a,t,uid in idea_pool(d,"学習・知識")))
    def test_csv(self):
        d=sample();d["logs"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),4)
            s=z.read("logs.csv").decode("utf-8-sig")
            self.assertIn("'=1+1",s);self.assertNotIn(",image",s.splitlines()[0])

if __name__=="__main__":unittest.main()
