import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from storage import *

class TestStorage(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.a=note(KINDS[0],"学びA","哲学","経験","知識","教訓",["思考"," 学習 ","思考"])
        self.b=note(KINDS[1],"Python","IT・技術","本","関数の理解","実践",["学習"])
        self.db["notes"]=[self.a,self.b]
        self.db["links"]=[dict(id=uid(),a=self.a["id"],b=self.b["id"],reason="関連")]
        self.db["practices"]=[dict(id=uid(),note_id=self.a["id"],date="2026-12-27",action="試す",result="",next="",status=STATES[0])]
    def test_roundtrip(self):
        with TemporaryDirectory() as root:
            path=Path(root)/"test.json"
            self.assertEqual(load(path),empty())
            save(self.db,path)
            self.assertEqual(load(path),self.db)
    def test_search(self):
        self.assertEqual(search(self.db["notes"],"PYTHON 関数",tags=["学習"]),[self.b])
        self.assertEqual(search(self.db["notes"],category="哲学"),[self.a])
        self.assertEqual(self.a["tags"],["思考","学習"])
    def test_delete_cascade(self):
        remove_note(self.db,self.a["id"])
        self.assertEqual(self.db["notes"],[self.b])
        self.assertEqual(self.db["links"],[])
        self.assertEqual(self.db["practices"],[])
        dumps(self.db)
    def test_duplicate_reverse_link(self):
        self.db["links"].append(dict(id=uid(),a=self.b["id"],b=self.a["id"],reason="重複"))
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_invalid_references(self):
        self.db["practices"][0]["note_id"]="missing"
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_invalid_backup(self):
        for raw in (b"[]",b"{}",b"{",b'{"version":true,"notes":[],"links":[],"practices":[]}'):
            with self.assertRaises(ValueError):
                loads(raw)
    def test_failed_save_retains_old(self):
        with TemporaryDirectory() as root:
            path=Path(root)/"test.json"
            save(self.db,path)
            original=path.read_bytes()
            self.a["category"]="不正"
            with self.assertRaises(ValueError):
                save(self.db,path)
            self.assertEqual(path.read_bytes(),original)

if __name__=="__main__":
    unittest.main()
