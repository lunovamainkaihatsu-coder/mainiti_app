import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from storage import *

class StorageTest(unittest.TestCase):
    def setUp(self):
        self.data = empty()
        self.issue = new_issue("課題","仕事",5,3,"状況","目標")
        self.data["issues"].append(self.issue)

    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"data.json"
            self.assertEqual(load(p),empty())
            save(self.data,p)
            self.assertEqual(load(p),self.data)

    def test_all_records(self):
        self.issue["causes"].append(dict(id=new_id(),question="なぜ",hypothesis="仮説",evidence="根拠"))
        self.issue["solutions"].append(dict(id=new_id(),title="案",detail="方法",impact=5,effort=1,feasibility=5))
        self.issue["actions"].append(dict(id=new_id(),title="行動",due="2026-12-26",done=False,note=""))
        self.issue["reviews"].append(dict(id=new_id(),date="2026-12-26",result="確認",learning="学び",next="次へ"))
        self.assertEqual(loads(dumps(self.data)),self.data)
        self.assertEqual(score(self.issue["solutions"][0]),20)
        self.assertEqual(priority(self.issue),15)

    def test_invalid_score(self):
        self.issue["urgency"]=6
        with self.assertRaises(ValueError):
            dumps(self.data)

    def test_duplicate(self):
        self.data["issues"].append(self.issue)
        with self.assertRaises(ValueError):
            dumps(self.data)

    def test_invalid_backup(self):
        for raw in (b"[]",b"{}",b"{",b'{"version":true,"issues":[]}'):
            with self.assertRaises(ValueError):
                loads(raw)

    def test_invalid_save_preserves_old(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"db.json"
            save(self.data,p)
            old=p.read_bytes()
            self.issue["status"]="不正"
            with self.assertRaises(ValueError):
                save(self.data,p)
            self.assertEqual(p.read_bytes(),old)

if __name__=="__main__":
    unittest.main()
