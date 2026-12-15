import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image
from storage import Store, empty, uid, encode, csv_zip, markdown, validate

def sample(photo=""):
    d=empty()
    d["treasures"].append(dict(id=uid(),title="夕焼け",date="2026-12-16",category="思い出",detail="きれいだった",place="公園",companion="",rating=3,photo=photo,favorite=True,repeat=True))
    return d

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.tmp.name)/"source")
    def tearDown(self):
        self.tmp.cleanup()
    def test_empty_and_roundtrip(self):
        self.assertEqual(self.store.load(),empty())
        d=sample()
        self.store.save(d)
        self.assertEqual(self.store.load(),d)
    def test_photo_backup(self):
        img=io.BytesIO()
        Image.new("RGB",(50,60),"gold").save(img,"PNG")
        name=self.store.add_photo(img.getvalue())
        d=sample(name)
        target=Store(Path(self.tmp.name)/"target")
        restored=target.restore(self.store.backup(d),True)
        newname=restored["treasures"][0]["photo"]
        self.assertNotEqual(newname,name)
        self.assertTrue((target.photos/newname).is_file())
        self.assertEqual(target.load(),restored)
    def test_json_restore_without_photos(self):
        d=sample(uid()+".jpg")
        result=self.store.restore(encode(d),False)
        self.assertEqual(result["treasures"][0]["photo"],"")
    def test_invalid_restore_preserves_state(self):
        d=sample()
        self.store.save(d)
        broken=sample("../evil.jpg")
        with self.assertRaises(ValueError): self.store.restore(encode(broken),False)
        self.assertEqual(self.store.load(),d)
    def test_zip_traversal(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("data.json",encode(sample()))
            z.writestr("../evil.jpg",b"bad")
        with self.assertRaises(ValueError): self.store.restore(buf.getvalue(),True)
    def test_exports(self):
        d=sample()
        d["treasures"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertIn("'=1+1",z.read("treasures.csv").decode("utf-8-sig"))
            self.assertEqual(len(z.namelist()),5)
        self.assertIn("人生の宝箱",markdown(d).decode())
    def test_duplicate_id(self):
        d=sample()
        d["treasures"].append(dict(d["treasures"][0]))
        with self.assertRaises(ValueError): validate(d)

if __name__=="__main__":
    unittest.main()
