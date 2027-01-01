"""Local JSON store for New Chapter."""
from pathlib import Path
from uuid import uuid4
from datetime import date
import json
import os
import tempfile

PATH=Path(__file__).resolve().parent/"data"/"new_chapter.json"
LIMIT=10*1024*1024
CATEGORIES=["仕事","経営・副業","学習","家族・人間関係","生活","健康","趣味","その他"]
STATES=["これから","進行中","ひと区切り","保留","見直し"]
CHOICES=["始めたい","続けたい","手放したい"]
SCHEMAS={
    "themes":dict(year=int,title=str,values=str,detail=str),
    "choices":dict(year=int,kind=str,title=str,reason=str,next_step=str,status=str),
    "goals":dict(year=int,category=str,title=str,detail=str,status=str),
    "plans":dict(year=int,month=int,goal_id=str,title=str,detail=str,status=str),
    "challenges":dict(year=int,date=str,title=str,category=str,experience=str,learning=str),
    "reviews":dict(year=int,month=int,reflection=str,keep=str,change=str),
}
def uid():
    return uuid4().hex

def empty():
    return {"version":1,**{k:[] for k in SCHEMAS}}

def year_rows(db,group,year):
    return [r for r in db[group] if r["year"]==year]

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
            if not 1900<=r["year"]<=2200:
                raise ValueError("年は1900〜2200の範囲です。")
            if "title" in schema and not r["title"].strip():
                raise ValueError("タイトルが空です。")
            if "category" in schema and r["category"] not in CATEGORIES:
                raise ValueError("分野が不正です。")
            if "status" in schema and r["status"] not in STATES:
                raise ValueError("状態が不正です。")
            if "month" in schema and not 1<=r["month"]<=12:
                raise ValueError("月が不正です。")
            if "date" in schema:
                d=date.fromisoformat(r["date"])
                if d.year!=r["year"] or d.isoformat()!=r["date"]:
                    raise ValueError("日付と年が一致していません。")
            if group=="choices" and r["kind"] not in CHOICES:
                raise ValueError("種類が不正です。")
            if group in ("themes","reviews"):
                key=(group,r["year"],r.get("month"))
                if key in unique:
                    raise ValueError("テーマまたは振り返りが重複しています。")
                unique.add(key)
    goals={r["id"]:r for r in db["goals"]}
    for p in db["plans"]:
        if p["goal_id"] and (p["goal_id"] not in goals or goals[p["goal_id"]]["year"]!=p["year"]):
            raise ValueError("計画の関連目標が不正です。")
    return db

def dumps(db):
    raw=json.dumps(validate(db),ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    if len(raw)>LIMIT:
        raise ValueError("データは10MBまで保存できます。")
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
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".chapter-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def remove_goal(db,gid):
    db["goals"][:]=[r for r in db["goals"] if r["id"]!=gid]
    for p in db["plans"]:
        if p["goal_id"]==gid:
            p["goal_id"]=""

def monthly_stats(db,year):
    plans=year_rows(db,"plans",year)
    logs=year_rows(db,"challenges",year)
    return [{"月":m,"計画":sum(p["month"]==m for p in plans),
             "ひと区切り":sum(p["month"]==m and p["status"]=="ひと区切り" for p in plans),
             "挑戦記録":sum(date.fromisoformat(r["date"]).month==m for r in logs)}
            for m in range(1,13)]
