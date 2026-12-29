import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from storage import *

class Tests(unittest.TestCase):
    def setUp(self):
        self.db=empty()
        self.vision=dict(id=uid(),horizon="1年後",title="未来",detail="構想",updated="2026-12-29")
        self.goal=dict(id=uid(),vision_id=self.vision["id"],title="試作品",category="経営",detail="",due="2027-12-29",status="計画中")
        self.db["visions"]=[self.vision]
        self.db["goals"]=[self.goal]
        self.db["actions"]=[dict(id=uid(),goal_id=self.goal["id"],title="設計",due="2027-01-01",done=True,note="")]
        self.db["milestones"]=[dict(id=uid(),goal_id=self.goal["id"],title="試作",due="2027-02-01",done=False,note="")]

    def test_roundtrip(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            self.assertEqual(load(p),empty())
            save(self.db,p)
            self.assertEqual(load(p),self.db)

    def test_progress(self):
        self.assertEqual(progress(self.db,self.goal["id"],"actions"),(1,1))
        self.assertEqual(progress(self.db,self.goal["id"],"milestones"),(0,1))

    def test_history(self):
        update_vision(self.db,self.vision,dict(horizon="3年後",title="改訂",detail="新構想",updated="2026-12-30"))
        self.assertEqual(self.db["history"][0]["title"],"未来")
        self.assertEqual(self.vision["title"],"改訂")
        self.assertEqual(loads(dumps(self.db)),self.db)

    def test_delete_vision(self):
        delete_vision(self.db,self.vision["id"])
        self.assertEqual(self.goal["vision_id"],"")
        self.assertEqual(len(self.db["goals"]),1)
        dumps(self.db)

    def test_delete_goal(self):
        delete_goal(self.db,self.goal["id"])
        self.assertFalse(self.db["actions"])
        self.assertFalse(self.db["milestones"])
        dumps(self.db)

    def test_bad_reference(self):
        self.db["actions"][0]["goal_id"]="missing"
        with self.assertRaises(ValueError):
            dumps(self.db)

    def test_bad_backup(self):
        for raw in (b"[]",b"{}",b"{",b'{"version":true}'):
            with self.assertRaises(ValueError):
                loads(raw)

    def test_duplicate(self):
        self.db["goals"].append(self.goal)
        with self.assertRaises(ValueError):
            dumps(self.db)

    def test_failed_save_preserves_previous(self):
        with TemporaryDirectory() as t:
            p=Path(t)/"db.json"
            save(self.db,p)
            old=p.read_bytes()
            self.goal["status"]="不正"
            with self.assertRaises(ValueError):
                save(self.db,p)
            self.assertEqual(p.read_bytes(),old)

if __name__=="__main__":
    unittest.main()
