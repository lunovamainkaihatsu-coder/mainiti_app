"""Value Studio: validated local data and comparison helpers."""
import csv
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path

RESOURCE_TYPES=["知識","経験","スキル","道具・環境","人脈","その他"]
IDEA_TYPES=["アプリ","AIサービス","電子書籍","ブログ・コンテンツ","商品","その他"]
IDEA_STATES=["構想","検証中","開発中","公開済み","保留"]
TEST_STATES=["未実施","実施中","完了","保留"]
TASK_STATES=["未着手","進行中","完了","保留"]
SCHEMA={
 "resources":{"title":str,"date":str,"kind":str,"description":str,"usage":str},
 "needs":{"title":str,"date":str,"audience":str,"problem":str,"evidence":str,"existing":str},
 "ideas":{"title":str,"date":str,"kind":str,"resource_id":str,"need_id":str,"concept":str,"state":str,"demand":int,"feasibility":int,"uniqueness":int,"basis":str},
 "targets":{"title":str,"date":str,"idea_id":str,"audience":str,"problem":str,"scene":str,"channel":str},
 "values":{"title":str,"date":str,"idea_id":str,"benefit":str,"difference":str,"delivery":str,"pricing":str},
 "tests":{"title":str,"date":str,"idea_id":str,"hypothesis":str,"method":str,"criteria":str,"state":str,"result":str,"next_step":str},
 "tasks":{"title":str,"date":str,"idea_id":str,"deadline":str,"action":str,"state":str},
}
REFS={"ideas":{"resource_id":"resources","need_id":"needs"},**{k:{"idea_id":"ideas"} for k in ("targets","values","tests","tasks")}}
MAX_BYTES=20*1024*1024
def empty(): return {"version":1,**{k:[] for k in SCHEMA}}
def record(**fields): return {"id":uuid.uuid4().hex,**fields}
def checked_date(s):
    d=date.fromisoformat(s)
    if not date(1900,1,1)<=d<=date(2200,12,31): raise ValueError("日付が範囲外です。")
    return d.isoformat()
def opts(table,key):
    if key=="kind": return RESOURCE_TYPES if table=="resources" else IDEA_TYPES
    if key=="state": return {"ideas":IDEA_STATES,"tests":TEST_STATES,"tasks":TASK_STATES}[table]
    return None
def validate(data):
    if not isinstance(data,dict) or type(data.get("version")) is not int or data["version"]!=1: raise ValueError("対応していないデータ形式です。")
    out=empty();seen=set()
    for table,fields in SCHEMA.items():
        rows=data.get(table)
        if not isinstance(rows,list) or len(rows)>10000: raise ValueError("件数または形式が不正です。")
        for row in rows:
            if not isinstance(row,dict): raise ValueError("記録形式が不正です。")
            uid=row.get("id")
            if not isinstance(uid,str) or len(uid)!=32 or any(c not in "0123456789abcdef" for c in uid) or uid in seen: raise ValueError("IDが不正・重複しています。")
            seen.add(uid);r={"id":uid}
            for k,t in fields.items():
                v=row.get(k)
                if type(v) is not t or (t is str and len(v)>12000): raise ValueError(f"{table}.{k} が不正です。")
                if opts(table,k) is not None and v not in opts(table,k): raise ValueError(f"{k} の値が不正です。")
                if t is int and not 0<=v<=5: raise ValueError("評価は0〜5です。")
                r[k]=v
            if not r["title"].strip(): raise ValueError("タイトルが空です。")
            r["date"]=checked_date(r["date"])
            if r.get("deadline"): r["deadline"]=checked_date(r["deadline"])
            out[table].append(r)
    for child,refs in REFS.items():
        for field,parent in refs.items():
            ids={r["id"] for r in out[parent]}
            for r in out[child]:
                if child=="ideas" and not r[field]: continue
                if r[field] not in ids: raise ValueError("関連記録が見つかりません。")
    return out
def dependent_count(data,table,uid):
    return sum(sum(r[f]==uid for r in data[child]) for child,refs in REFS.items() for f,parent in refs.items() if parent==table)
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
def evaluation(row):
    values=[row[k] for k in ("demand","feasibility","uniqueness")]
    return round(sum(values)/3,2) if all(values) else None
def task_summary(data,idea_id):
    rows=[r for r in data["tasks"] if r["idea_id"]==idea_id]
    return sum(r["state"]=="完了" for r in rows),len(rows)
def csv_zip(data):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for table,fields in SCHEMA.items():
            out=io.StringIO();w=csv.DictWriter(out,fieldnames=["id",*fields]);w.writeheader()
            for r in data[table]:
                w.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for k,v in r.items()})
            z.writestr(table+".csv",out.getvalue().encode("utf-8-sig"))
    return b.getvalue()
