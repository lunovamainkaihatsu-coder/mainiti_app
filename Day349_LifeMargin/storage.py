"""Life Margin: local data, validation and time calculations."""
from pathlib import Path
from datetime import date, timedelta
from uuid import uuid4
import json
import os
import tempfile

PATH = Path(__file__).resolve().parent / "data" / "life_margin.json"
LIMIT = 10 * 1024 * 1024
CATEGORIES = ["睡眠","仕事","学習","家事・育児","移動","食事・身支度","運動","休息","趣味・自由時間","その他"]
MARGIN = ["休息","趣味・自由時間"]
PRIORITIES = ["必須","大切","できれば","お休み中"]
BURDENS = ["軽い","普通","重い","未評価"]

def uid():
    return uuid4().hex

def empty():
    return {"version":1,"routines":[],"activities":[],"refresh":[],"reflections":[],"plans":{},"ideal":{c:0 for c in CATEGORIES}}

def totals(rows, day):
    counts = {c:0 for c in CATEGORIES}
    for r in rows:
        if r["date"]==day:
            counts[r["category"]]+=r["minutes"]
    return counts

def margin(counts):
    return sum(counts[c] for c in MARGIN)

def week_days(d):
    monday=d-timedelta(days=d.weekday())
    return [(monday+timedelta(days=i)).isoformat() for i in range(7)]

def validate(db):
    if not isinstance(db,dict) or type(db.get("version")) is not int or db["version"]!=1:
        raise ValueError("データ形式が不正です。")
    ids=set()
    def records(key, fields):
        rows=db.get(key)
        if not isinstance(rows,list):
            raise ValueError(f"{key} の形式が不正です。")
        for r in rows:
            if not isinstance(r,dict):
                raise ValueError("レコードが不正です。")
            for k,kind in {"id":str,**fields}.items():
                if type(r.get(k)) is not kind:
                    raise ValueError(f"{k} の型が不正です。")
            if not r["id"] or r["id"] in ids:
                raise ValueError("IDが不正または重複しています。")
            ids.add(r["id"])
        return rows
    def check_mins(n,low=0):
        if type(n) is not int or not low<=n<=1440:
            raise ValueError("時間は0〜1440分の範囲で入力してください。")
    def check_category(c):
        if c not in CATEGORIES:
            raise ValueError("カテゴリが不正です。")
    for r in records("routines",{"title":str,"category":str,"minutes":int,"priority":str,"burden":str,"note":str}):
        check_category(r["category"])
        check_mins(r["minutes"],1)
        if not r["title"].strip() or r["priority"] not in PRIORITIES or r["burden"] not in BURDENS:
            raise ValueError("日課の情報が不正です。")
    daily={}
    for r in records("activities",{"title":str,"category":str,"minutes":int,"date":str,"note":str}):
        check_category(r["category"])
        check_mins(r["minutes"],1)
        date.fromisoformat(r["date"])
        if not r["title"].strip():
            raise ValueError("活動名が空です。")
        daily[r["date"]]=daily.get(r["date"],0)+r["minutes"]
        if daily[r["date"]]>1440:
            raise ValueError("一日の活動記録が24時間を超えています。")
    for r in records("refresh",{"title":str,"minutes":int,"note":str,"favorite":bool}):
        check_mins(r["minutes"],1)
        if not r["title"].strip():
            raise ValueError("活動名が空です。")
    seen=set()
    for r in records("reflections",{"date":str,"feeling":str,"note":str,"next":str}):
        date.fromisoformat(r["date"])
        if r["date"] in seen:
            raise ValueError("同じ日の振り返りが重複しています。")
        seen.add(r["date"])
    def check_plan(p):
        if not isinstance(p,dict) or set(p)!=set(CATEGORIES):
            raise ValueError("時間配分が不正です。")
        for n in p.values():
            check_mins(n)
        if sum(p.values())>1440:
            raise ValueError("時間配分が24時間を超えています。")
    check_plan(db.get("ideal"))
    if not isinstance(db.get("plans"),dict):
        raise ValueError("日別計画が不正です。")
    for d,p in db["plans"].items():
        date.fromisoformat(d)
        check_plan(p)
    return db

def dumps(db):
    raw=json.dumps(validate(db),ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    if len(raw)>LIMIT:
        raise ValueError("データが10MBを超えています。")
    return raw

def loads(raw):
    if len(raw)>LIMIT:
        raise ValueError("バックアップが10MBを超えています。")
    return validate(json.loads(raw))

def load(path=PATH):
    path=Path(path)
    return loads(path.read_bytes()) if path.exists() else empty()

def save(db,path=PATH):
    raw=dumps(db)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".margin-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
