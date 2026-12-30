"""Local persistence and research notebook helpers."""
from pathlib import Path
from datetime import date
from uuid import uuid4
import json
import os
import tempfile

PATH = Path(__file__).resolve().parent / "data" / "curiosity.json"
MAX_BYTES = 10 * 1024 * 1024
CATEGORIES = ["科学", "宇宙", "歴史", "哲学", "AI・IT", "自然", "文化・芸術", "生活", "経営", "その他"]
STATES = ["気になる", "探究中", "ひと区切り", "保留"]
VERDICTS = ["未検証", "検証中", "支持する根拠あり", "反する根拠あり", "判断保留"]
SCHEMAS = {
    "topics": dict(title=str,category=str,question=str,reason=str,status=str,created=str,favorite=bool),
    "hypotheses": dict(topic_id=str,title=str,detail=str,method=str,evidence=str,verdict=str,date=str),
    "research": dict(topic_id=str,title=str,detail=str,source=str,caution=str,date=str),
    "discoveries": dict(topic_id=str,title=str,detail=str,source=str,next_question=str,date=str),
    "links": dict(a=str,b=str,reason=str),
}

def uid():
    return uuid4().hex

def empty():
    return {"version":1,**{k:[] for k in SCHEMAS}}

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
            for key,typ in {"id":str,**schema}.items():
                if type(r.get(key)) is not typ:
                    raise ValueError(f"{key} の型が不正です。")
            if not r["id"] or r["id"] in ids:
                raise ValueError("IDが不正または重複しています。")
            ids.add(r["id"])
            if "title" in schema and not r["title"].strip():
                raise ValueError("タイトルは必須です。")
            for key in ("created","date"):
                if key in schema:
                    d=date.fromisoformat(r[key])
                    if not date(1900,1,1)<=d<=date(2200,12,31) or d.isoformat()!=r[key]:
                        raise ValueError("日付の形式・範囲が不正です。")
            if group=="topics" and (r["category"] not in CATEGORIES or r["status"] not in STATES):
                raise ValueError("テーマの分類または状態が不正です。")
            if group=="hypotheses" and r["verdict"] not in VERDICTS:
                raise ValueError("仮説の検証状況が不正です。")
    topic_ids={r["id"] for r in db["topics"]}
    for group in ("hypotheses","research","discoveries"):
        if any(r["topic_id"] not in topic_ids for r in db[group]):
            raise ValueError("関連テーマが存在しません。")
    pairs=set()
    for r in db["links"]:
        pair=frozenset((r["a"],r["b"]))
        if len(pair)!=2 or not pair<=topic_ids or pair in pairs or not r["reason"].strip():
            raise ValueError("関連付けが不正または重複しています。")
        pairs.add(pair)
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
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".curiosity-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def delete_topic(db,tid):
    db["topics"][:]=[r for r in db["topics"] if r["id"]!=tid]
    for group in ("hypotheses","research","discoveries"):
        db[group][:]=[r for r in db[group] if r["topic_id"]!=tid]
    db["links"][:]=[r for r in db["links"] if tid not in (r["a"],r["b"])]

def search_topics(db,keyword="",category=None,states=None,favorite=False):
    words=keyword.casefold().split()
    return [r for r in db["topics"] if (category is None or r["category"]==category)
            and (states is None or r["status"] in states)
            and (not favorite or r["favorite"])
            and all(w in " ".join([r["title"],r["question"],r["reason"]]).casefold() for w in words)]
