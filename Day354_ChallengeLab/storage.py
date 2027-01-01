"""Challenge Lab local persistence and aggregation."""
from pathlib import Path
from datetime import date
from uuid import uuid4
import json
import os
import tempfile

PATH=Path(__file__).resolve().parent/"data"/"challenge.json"
LIMIT=10*1024*1024
CATEGORIES=["仕事","経営・副業","学習","趣味","生活","人間関係","その他"]
STATES=["アイデア","計画中","実践中","ひと区切り","保留","終了"]
DECISIONS=["継続","変更して試す","保留","終了"]
SCHEMAS={
    "challenges":dict(title=str,category=str,reason=str,status=str,created=str),
    "plans":dict(challenge_id=str,start=str,end=str,purpose=str,criteria=str),
    "resources":dict(challenge_id=str,minutes=int,budget=int,preparation=str),
    "actions":dict(challenge_id=str,title=str,due=str,done=bool,note=str),
    "logs":dict(challenge_id=str,date=str,title=str,detail=str,minutes=int,cost=int),
    "discoveries":dict(challenge_id=str,date=str,title=str,detail=str),
    "reviews":dict(challenge_id=str,date=str,title=str,result=str,decision=str,next_step=str),
}
def uid():
    return uuid4().hex

def empty():
    return {"version":1,**{g:[] for g in SCHEMAS}}

def related(db,group,cid):
    return [r for r in db[group] if r["challenge_id"]==cid]

def validate(db):
    if not isinstance(db,dict) or type(db.get("version")) is not int or db["version"]!=1:
        raise ValueError("データ形式が不正です。")
    ids=set()
    unique=set()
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
            if "title" in schema and not r["title"].strip():
                raise ValueError("タイトルが空です。")
            for k in ("created","start","end","date","due"):
                if k in schema:
                    d=date.fromisoformat(r[k])
                    if d.isoformat()!=r[k] or not date(1900,1,1)<=d<=date(2200,12,31):
                        raise ValueError("日付の形式・範囲が不正です。")
            for k in ("minutes","budget","cost"):
                if k in schema and not 0<=r[k]<= (1440000 if k=="minutes" else 100000000):
                    raise ValueError("時間・金額が範囲外です。")
            if group=="challenges" and (r["category"] not in CATEGORIES or r["status"] not in STATES):
                raise ValueError("分類または状態が不正です。")
            if group=="plans" and r["end"]<r["start"]:
                raise ValueError("終了日は開始日以降にしてください。")
            if group=="reviews" and r["decision"] not in DECISIONS:
                raise ValueError("判断が不正です。")
            if group in ("plans","resources"):
                key=(group,r["challenge_id"])
                if key in unique:
                    raise ValueError("同じ挑戦の計画・資源情報が重複しています。")
                unique.add(key)
    cids={r["id"] for r in db["challenges"]}
    for g in SCHEMAS:
        if g!="challenges" and any(r["challenge_id"] not in cids for r in db[g]):
            raise ValueError("関連する挑戦が存在しません。")
    return db

def dumps(db):
    raw=json.dumps(validate(db),ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    if len(raw)>LIMIT:
        raise ValueError("保存上限の10MBを超えています。")
    return raw

def loads(raw):
    if len(raw)>LIMIT:
        raise ValueError("バックアップは10MB以下にしてください。")
    return validate(json.loads(raw))

def load(path=PATH):
    path=Path(path)
    return loads(path.read_bytes()) if path.exists() else empty()

def save(db,path=PATH):
    raw=dumps(db)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".challenge-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def delete_challenge(db,cid):
    db["challenges"][:]=[r for r in db["challenges"] if r["id"]!=cid]
    for g in SCHEMAS:
        if g!="challenges":
            db[g][:]=[r for r in db[g] if r["challenge_id"]!=cid]

def usage(db,cid):
    logs=related(db,"logs",cid)
    return sum(r["minutes"] for r in logs),sum(r["cost"] for r in logs)

def action_progress(db,cid):
    rows=related(db,"actions",cid)
    return sum(r["done"] for r in rows),len(rows)
