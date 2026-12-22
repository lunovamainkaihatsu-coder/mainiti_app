"""Local journal persistence and calendar/report helpers."""
import calendar
import csv
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path

CATEGORIES=["学習・仕事","暮らし","人との関わり","休息・気遣い","趣味・創作","その他"]
SCHEMA={
 "strengths":{"title":str,"date":str,"category":str,"note":str},
 "steps":{"title":str,"date":str,"category":str,"note":str},
 "words":{"title":str,"date":str,"message":str,"favorite":bool},
 "thoughts":{"title":str,"date":str,"facts":str,"feelings":str,"interpretation":str,"alternative":str,"support":str},
 "letters":{"title":str,"date":str,"open_on":str,"message":str},
}
LABELS={"strengths":"自分の良いところ","steps":"今日できたこと","words":"自分への言葉","thoughts":"思考整理","letters":"未来への手紙"}
MAX_BYTES=20*1024*1024

def empty(): return {"version":1,**{k:[] for k in SCHEMA}}
def record(**fields): return {"id":uuid.uuid4().hex,**fields}
def checked_date(s):
    d=date.fromisoformat(s)
    if not date(1900,1,1)<=d<=date(2200,12,31): raise ValueError("日付が範囲外です。")
    return d.isoformat()
def validate(data):
    if not isinstance(data,dict) or type(data.get("version")) is not int or data["version"]!=1: raise ValueError("未対応のデータ形式です。")
    out=empty();seen=set()
    for table,fields in SCHEMA.items():
        rows=data.get(table)
        if not isinstance(rows,list) or len(rows)>10000: raise ValueError("記録形式・件数が不正です。")
        for row in rows:
            if not isinstance(row,dict): raise ValueError("記録形式が不正です。")
            uid=row.get("id")
            if not isinstance(uid,str) or len(uid)!=32 or any(c not in "0123456789abcdef" for c in uid) or uid in seen: raise ValueError("IDが不正・重複しています。")
            seen.add(uid);r={"id":uid}
            for k,t in fields.items():
                v=row.get(k)
                if type(v) is not t or (t is str and len(v)>12000): raise ValueError(f"{table}.{k} が不正です。")
                r[k]=v
            if not r["title"].strip(): raise ValueError("タイトルを入力してください。")
            r["date"]=checked_date(r["date"])
            if "category" in r and r["category"] not in CATEGORIES: raise ValueError("分類が不正です。")
            if "open_on" in r and r["open_on"]:
                r["open_on"]=checked_date(r["open_on"])
                if r["open_on"]<r["date"]: raise ValueError("読み返す日は記録日以降にしてください。")
            if table in ("words","letters") and not r["message"].strip(): raise ValueError("メッセージが空です。")
            out[table].append(r)
    return out
def encode(data): return json.dumps(validate(data),ensure_ascii=False,indent=2).encode("utf-8")
class Store:
    def __init__(self,path): self.path=Path(path)
    def load(self): return validate(json.loads(self.path.read_text(encoding="utf-8"))) if self.path.exists() else empty()
    def save(self,data):
        raw=encode(data)
        if len(raw)>MAX_BYTES: raise ValueError("保存上限20MBを超えています。")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as f:
            p=Path(f.name);f.write(raw)
        try: os.replace(p,self.path)
        finally: p.unlink(missing_ok=True)
    def restore(self,raw):
        if len(raw)>MAX_BYTES: raise ValueError("JSONは20MB以下にしてください。")
        d=validate(json.loads(raw));self.save(d);return d
def entries(data,start=None,end=None,tables=None):
    chosen=set(SCHEMA if tables is None else tables)
    return sorted([(k,r) for k in SCHEMA if k in chosen for r in data[k] if (start is None or r["date"]>=start.isoformat()) and (end is None or r["date"]<=end.isoformat())],key=lambda x:x[1]["date"],reverse=True)
def month_grid(data,year,month):
    days={r["date"] for _,r in entries(data)}
    return [[("" if not n else str(n)+(" ●" if date(year,month,n).isoformat() in days else "")) for n in week] for week in calendar.Calendar().monthdayscalendar(year,month)]
def support_pool(data):
    return [r for r in data["words"] if r["favorite"]]
def report(data,start,end,tables):
    lines=["# 自己理解レポート","",f"{start.isoformat()} 〜 {end.isoformat()}",""]
    for k,r in entries(data,start,end,tables):
        lines.extend([f'## {r["title"]}',f'{r["date"]} | {LABELS[k]}',""])
        for field,label in [("category","分類"),("note","メモ"),("message","言葉"),("facts","事実"),("feelings","感情"),("interpretation","解釈"),("alternative","別の見方"),("support","必要な支え"),("open_on","読み返す日")]:
            if r.get(field): lines.extend([f"**{label}**",r[field],""])
    return "\n".join(lines).encode("utf-8")
def csv_zip(data):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for table,fields in SCHEMA.items():
            out=io.StringIO();w=csv.DictWriter(out,fieldnames=["id",*fields]);w.writeheader()
            for r in data[table]:
                w.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for k,v in r.items()})
            z.writestr(table+".csv",out.getvalue().encode("utf-8-sig"))
    return b.getvalue()
