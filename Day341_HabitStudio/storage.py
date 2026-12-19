"""Habit Studio: data persistence and non-punitive activity summaries."""
import csv
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import date, timedelta
from pathlib import Path

AREAS=["学習","仕事","創作","暮らし","運動","休息","人間関係","その他"]
HABIT_STATES=["試している","継続中","お休み","終了"]
LOG_STATES=["実践した","少し実践した","お休み","実践しなかった"]
EXP_STATES=["計画中","実験中","終了","保留"]
WEEKDAYS=["月","火","水","木","金","土","日"]
SCHEMA={
 "habits":{"title":str,"area":str,"date":str,"purpose":str,"minimum":str,"cue":str,"days":list,"state":str,"favorite":bool},
 "logs":{"habit_id":str,"date":str,"state":str,"note":str},
 "experiments":{"title":str,"habit_id":str,"date":str,"end":str,"hypothesis":str,"method":str,"state":str,"result":str},
 "improvements":{"habit_id":str,"date":str,"issue":str,"change":str,"reflection":str},
 "stacks":{"habit_id":str,"date":str,"anchor":str,"action":str,"note":str},
}
MAX_BYTES=20*1024*1024

def empty(): return {"version":1,**{k:[] for k in SCHEMA}}
def record(**fields): return {"id":uuid.uuid4().hex,**fields}
def checked_date(value):
    d=date.fromisoformat(value)
    if not date(1900,1,1)<=d<=date(2200,12,31): raise ValueError("日付が範囲外です。")
    return d.isoformat()

def validate(data):
    if not isinstance(data,dict) or type(data.get("version")) is not int or data["version"]!=1: raise ValueError("対応していないデータ形式です。")
    out=empty(); seen=set()
    for table,fields in SCHEMA.items():
        rows=data.get(table)
        if not isinstance(rows,list) or len(rows)>20000: raise ValueError("件数・形式が不正です。")
        for row in rows:
            if not isinstance(row,dict): raise ValueError("レコード形式が不正です。")
            uid=row.get("id")
            if not isinstance(uid,str) or len(uid)!=32 or any(c not in "0123456789abcdef" for c in uid) or uid in seen: raise ValueError("IDが不正・重複しています。")
            seen.add(uid); r={"id":uid}
            for k,t in fields.items():
                v=row.get(k)
                if type(v) is not t or (t is str and len(v)>12000): raise ValueError(f"{table}.{k} が不正です。")
                r[k]=v
            r["date"]=checked_date(r["date"])
            if "title" in r and not r["title"].strip(): raise ValueError("タイトルが空です。")
            if table=="habits":
                if r["area"] not in AREAS or r["state"] not in HABIT_STATES or not r["days"] or any(type(d) is not int or not 0<=d<=6 for d in r["days"]) or len(set(r["days"]))!=len(r["days"]): raise ValueError("習慣の設定が不正です。")
                r["days"]=sorted(r["days"])
            elif table=="logs" and r["state"] not in LOG_STATES: raise ValueError("記録状態が不正です。")
            elif table=="experiments":
                r["end"]=checked_date(r["end"])
                if r["end"]<r["date"] or r["state"] not in EXP_STATES: raise ValueError("実験期間・状態が不正です。")
            elif table=="stacks" and (not r["anchor"].strip() or not r["action"].strip()): raise ValueError("きっかけと行動を入力してください。")
            elif table=="improvements" and not r["change"].strip(): raise ValueError("変更案が空です。")
            out[table].append(r)
    habits={r["id"] for r in out["habits"]}
    log_keys=set()
    for table in SCHEMA:
        if table=="habits": continue
        for r in out[table]:
            if r["habit_id"] not in habits: raise ValueError("関連する習慣が見つかりません。")
            if table=="logs":
                key=(r["habit_id"],r["date"])
                if key in log_keys: raise ValueError("同じ習慣・日付の記録が重複しています。")
                log_keys.add(key)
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

def upsert_log(data,habit_id,day,state,note):
    key=day.isoformat()
    r=next((r for r in data["logs"] if r["habit_id"]==habit_id and r["date"]==key),None)
    if r: r.update(state=state,note=note)
    else: data["logs"].append(record(habit_id=habit_id,date=key,state=state,note=note))

def summary(data,start,end,habit_id=None):
    rows=[r for r in data["logs"] if start.isoformat()<=r["date"]<=end.isoformat() and (habit_id is None or r["habit_id"]==habit_id)]
    result={state:sum(r["state"]==state for r in rows) for state in LOG_STATES}
    denominator=len(rows)-result["お休み"]
    result["実践率"]=round(100*(result["実践した"]+result["少し実践した"])/denominator,1) if denominator else None
    return result

def daily_counts(data,start,end,habit_id=None):
    days=[]
    for i in range((end-start).days+1):
        day=start+timedelta(days=i)
        s=summary(data,day,day,habit_id)
        days.append({"日付":day.isoformat(),**{k:s[k] for k in LOG_STATES}})
    return days

def csv_zip(data):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for table,fields in SCHEMA.items():
            out=io.StringIO();w=csv.DictWriter(out,fieldnames=["id",*fields]);w.writeheader()
            for r in data[table]:
                w.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else json.dumps(v) if isinstance(v,list) else v for k,v in r.items()})
            z.writestr(table+".csv",out.getvalue().encode("utf-8-sig"))
    return b.getvalue()
