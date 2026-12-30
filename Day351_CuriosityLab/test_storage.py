import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from storage import *

class Tests(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.a=dict(id=uid(),title="宇宙",category="宇宙",question="なぜ星が光る",reason="夜空",status="探究中",created="2026-12-30",favorite=True)
        self.b=dict(id=uid(),title="Python",category="AI・IT",question="関数",reason="学習",status="気になる",created="2026-12-30",favorite=False)
        self.db["topics"]=[self.a,self.b]
        self.db["hypotheses"]=[dict(id=uid(),topic_id=self.a["id"],title="仮説",detail="仮説",method="確認",evidence="",verdict=VERDICTS[0],date="2026-12-30")]
        self.db["research"]=[dict(id=uid(),topic_id=self.a["id"],title="調査",detail="要点",source="本",caution="",date="2026-12-30")]
        self.db["discoveries"]=[dict(id=uid(),topic_id=self.a["id"],title="発見",detail="内容",source="",next_question="次",date="2026-12-30")]
        self.db["links"]=[dict(id=uid(),a=self.a["id"],b=self.b["id"],reason="関連")]
    def test_roundtrip(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            self.assertEqual(load(p),empty())
            save(self.db,p)
            self.assertEqual(load(p),self.db)
    def test_search(self):
        self.assertEqual(search_topics(self.db,"宇宙 星",favorite=True),[self.a])
        self.assertEqual(search_topics(self.db,"PYTHON",states=["気になる"]),[self.b])
        self.assertFalse(search_topics(self.db,states=[]))
    def test_delete(self):
        delete_topic(self.db,self.a["id"])
        self.assertEqual(self.db["topics"],[self.b])
        for g in ("hypotheses","research","discoveries","links"):
            self.assertFalse(self.db[g])
        dumps(self.db)
    def test_duplicate_link(self):
        self.db["links"].append(dict(id=uid(),a=self.b["id"],b=self.a["id"],reason="重複"))
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_bad_reference(self):
        self.db["research"][0]["topic_id"]="missing"
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_bad_verdict(self):
        self.db["hypotheses"][0]["verdict"]="不正"
        with self.assertRaises(ValueError):
            dumps(self.db)
    def test_invalid_backup(self):
        for raw in (b"[]",b"{}",b"{",b'{"version":true}'):
            with self.assertRaises(ValueError):
                loads(raw)
    def test_old_data_retained(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            save(self.db,p)
            old=p.read_bytes()
            self.a["status"]="不正"
            with self.assertRaises(ValueError):
                save(self.db,p)
            self.assertEqual(p.read_bytes(),old)

if __name__=="__main__":
    unittest.main()
