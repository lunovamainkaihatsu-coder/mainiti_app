import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from storage import AREAS, Store, record, fresh, encode, validate, csv_zip, area_counts

def example():
    d=fresh()
    d["interests"].append(record(title="Python",area=AREAS[0],date="2026-12-17",curiosity=4,state="気になる",note="小さなアプリ"))
    d["experiments"].append(record(title="小さなアプリ",area=AREAS[0],date="2026-12-17",hypothesis="試せる",action="コードを書く",state="試した",result="完成",learning="JSON保存",next_step=""))
    d["wish"].append(record(title="散歩",area=AREAS[5],date="2026-12-17",state="いつか",note=""))
    d["discoveries"].append(record(title="保存",area=AREAS[0],date="2026-12-17",note="楽しい",source=d["experiments"][0]["id"]))
    return d

class TestStorage(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Store(Path(self.tmp.name)/"data"/"lab.json")
    def tearDown(self):
        self.tmp.cleanup()
    def test_empty(self):
        self.assertEqual(self.db.load(),fresh())
    def test_save_all_tables(self):
        d=example()
        self.db.save(d)
        self.assertEqual(self.db.load(),d)
    def test_restore(self):
        d=example()
        self.assertEqual(self.db.restore(encode(d)),d)
        self.assertEqual(self.db.load(),d)
    def test_invalid_preserves_current(self):
        d=example()
        self.db.save(d)
        with self.assertRaises(ValueError): self.db.restore(b'{"version":2}')
        self.assertEqual(self.db.load(),d)
    def test_duplicate_id(self):
        d=example()
        d["wish"][0]["id"]=d["interests"][0]["id"]
        with self.assertRaises(ValueError): validate(d)
    def test_bad_date_and_score(self):
        d=example()
        d["interests"][0]["curiosity"]=6
        with self.assertRaises(ValueError): validate(d)
        d=example()
        d["interests"][0]["date"]="2026-02-30"
        with self.assertRaises(ValueError): validate(d)
    def test_csv(self):
        d=example()
        d["interests"][0]["title"]="=1+1"
        with zipfile.ZipFile(io.BytesIO(csv_zip(d))) as z:
            self.assertEqual(len(z.namelist()),4)
            self.assertIn("'=1+1",z.read("interests.csv").decode("utf-8-sig"))
    def test_map(self):
        rows=area_counts(example())
        self.assertEqual(rows[0]["興味"],1)
        self.assertEqual(rows[0]["実験"],1)
        self.assertEqual(rows[0]["発見"],1)

if __name__=="__main__":
    unittest.main()
