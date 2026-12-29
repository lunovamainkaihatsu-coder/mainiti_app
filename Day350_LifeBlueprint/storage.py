"""Local JSON storage and domain logic for Life Blueprint."""
from datetime import date
from pathlib import Path
from uuid import uuid4
import json
import os
import tempfile

PATH = Path(__file__).resolve().parent / "data" / "blueprint.json"
MAX_BYTES = 10 * 1024 * 1024
HORIZONS = ["1年後", "3年後", "5年後", "10年後"]
CATEGORIES = ["仕事", "経営", "学習", "家族・人間関係", "生活", "趣味", "健康", "その他"]
STATES = ["計画中", "進行中", "達成", "保留", "見直し"]
SCHEMAS = {
    "visions": dict(horizon=str,title=str,detail=str,updated=str),
    "values": dict(title=str,detail=str),
    "goals": dict(vision_id=str,title=str,category=str,detail=str,due=str,status=str),
    "milestones": dict(goal_id=str,title=str,due=str,done=bool,note=str),
    "actions": dict(goal_id=str,title=str,due=str,done=bool,note=str),
    "notes": dict(title=str,detail=str,date=str),
    "history": dict(vision_id=str,horizon=str,title=str,detail=str,updated=str),
}

def uid():
    return uuid4().hex

def empty():
    return {"version":1, **{key:[] for key in SCHEMAS}}

def validate(db):
    if not isinstance(db,dict) or type(db.get("version")) is not int or db["version"]!=1:
        raise ValueError("データ形式が不正です。")
    ids=set()
    for group,schema in SCHEMAS.items():
        if not isinstance(db.get(group),list):
            raise ValueError(f"{group} の形式が不正です。")
        for r in db[group]:
            if not isinstance(r,dict):
                raise ValueError("レコードが不正です。")
            for k,t in {"id":str,**schema}.items():
                if type(r.get(k)) is not t:
                    raise ValueError(f"{k} の型が不正です。")
            if not r["id"] or r["id"] in ids:
                raise ValueError("IDが不正または重複しています。")
            ids.add(r["id"])
            if not r["title"].strip():
                raise ValueError("タイトルが空です。")
            for k in ("date","due","updated"):
                if k in schema:
                    parsed=date.fromisoformat(r[k])
                    if not date(1900,1,1)<=parsed<=date(2200,12,31):
                        raise ValueError("日付は1900〜2200年の範囲で入力してください。")
            if group in ("visions","history") and r["horizon"] not in HORIZONS:
                raise ValueError("ビジョンの期間が不正です。")
            if group=="goals" and (r["category"] not in CATEGORIES or r["status"] not in STATES):
                raise ValueError("目標の分類または状態が不正です。")
    visions={r["id"] for r in db["visions"]}
    goals={r["id"] for r in db["goals"]}
    for r in db["goals"]:
        if r["vision_id"] and r["vision_id"] not in visions:
            raise ValueError("目標のビジョン参照が不正です。")
    for group in ("milestones","actions"):
        for r in db[group]:
            if r["goal_id"] not in goals:
                raise ValueError("行動・中間目標の参照が不正です。")
    return db

def dumps(db):
    raw=json.dumps(validate(db),ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    if len(raw)>MAX_BYTES:
        raise ValueError("保存上限の10MBを超えています。")
    return raw

def loads(raw):
    if len(raw)>MAX_BYTES:
        raise ValueError("バックアップは10MB以下にしてください。")
    return validate(json.loads(raw))

def load(path=PATH):
    path=Path(path)
    return loads(path.read_bytes()) if path.exists() else empty()

def save(db,path=PATH):
    raw=dumps(db)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".blueprint-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def update_vision(db, row, fields):
    previous={k:row[k] for k in SCHEMAS["visions"]}
    if any(row[k]!=fields[k] for k in ("horizon","title","detail")):
        db["history"].append(dict(id=uid(),vision_id=row["id"],**previous))
        row.update(fields)

def delete_vision(db, vid):
    db["visions"][:]=[r for r in db["visions"] if r["id"]!=vid]
    for r in db["goals"]:
        if r["vision_id"]==vid:
            r["vision_id"]=""
    db["history"][:]=[r for r in db["history"] if r["vision_id"]!=vid]

def delete_goal(db,gid):
    db["goals"][:]=[r for r in db["goals"] if r["id"]!=gid]
    for group in ("milestones","actions"):
        db[group][:]=[r for r in db[group] if r["goal_id"]!=gid]

def progress(db,gid,group):
    rows=[r for r in db[group] if r["goal_id"]==gid]
    return sum(r["done"] for r in rows),len(rows)
