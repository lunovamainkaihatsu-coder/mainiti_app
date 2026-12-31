"""Local storage and year filters for Life Annual Review."""
from pathlib import Path
from uuid import uuid4
import json
import os
import tempfile

PATH=Path(__file__).resolve().parent/"data"/"annual_review.json"
LIMIT=10*1024*1024
KINDS=["出来事","実績","挑戦","学び・教訓","思い出"]
CATEGORIES=["仕事","経営・副業","学習","家族・人間関係","生活","健康","趣味","その他"]
SCHEMAS={
    "entries":dict(year=int,month=int,kind=str,category=str,title=str,detail=str,learning=str),
    "reviews":dict(year=int,category=str,reflection=str,keep=str,change=str),
    "plans":dict(year=int,category=str,title=str,reason=str,action=str),
    "themes":dict(year=int,title=str,detail=str),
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
    reviews=set()
    themes=set()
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
                raise ValueError("年の範囲は1900〜2200です。")
            if "category" in schema and r["category"] not in CATEGORIES:
                raise ValueError("分類が不正です。")
            if "title" in schema and not r["title"].strip():
                raise ValueError("タイトルを入力してください。")
            if group=="entries" and (r["kind"] not in KINDS or not 1<=r["month"]<=12):
                raise ValueError("記録の種類または月が不正です。")
            if group=="reviews":
                pair=(r["year"],r["category"])
                if pair in reviews:
                    raise ValueError("分野別振り返りが重複しています。")
                reviews.add(pair)
            if group=="themes":
                if r["year"] in themes:
                    raise ValueError("年のテーマが重複しています。")
                themes.add(r["year"])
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
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".annual-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def month_counts(db,year):
    rows=year_rows(db,"entries",year)
    return {m:sum(r["month"]==m for r in rows) for m in range(1,13)}

def annual_text(db,year):
    lines=[f"{year}年 人生の一年総決算","", "◆ 月別記録"]
    rows=year_rows(db,"entries",year)
    for month in range(1,13):
        lines.append(f"\n【{month}月】")
        items=[r for r in rows if r["month"]==month]
        if not items:
            lines.append("未記録")
        for r in items:
            lines.extend([f'{r["kind"]}｜{r["category"]}｜{r["title"]}',r["detail"],"学び・気づき："+r["learning"]])
    lines.append("\n◆ 分野別振り返り")
    for r in year_rows(db,"reviews",year):
        lines.extend([r["category"],r["reflection"],"続けたい："+r["keep"],"変えたい："+r["change"]])
    lines.append(f"\n◆ {year+1}年の設計")
    for r in year_rows(db,"themes",year+1):
        lines.extend([r["title"],r["detail"]])
    for r in year_rows(db,"plans",year+1):
        lines.extend([f'{r["category"]}｜{r["title"]}',"理由："+r["reason"],"小さな一歩："+r["action"]])
    return "\n".join(lines)+"\n"
