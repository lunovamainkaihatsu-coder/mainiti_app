"""Day340: local JSON storage, flashcard scheduling and exports."""
import csv
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import date, timedelta
from pathlib import Path

CATEGORIES = ["プログラミング","IT・資格","経営・仕事","自己啓発","科学・教養","暮らし","創作","その他"]
READING = ["未読","読書中","読了","保留"]
ACTION = ["いつか","実践中","実践済み","保留"]
SCHEMA = {
 "books":{"title":str,"author":str,"category":str,"date":str,"status":str,"summary":str,"impression":str},
 "knowledge":{"title":str,"category":str,"date":str,"source":str,"content":str,"example":str,"tags":str},
 "quotes":{"title":str,"category":str,"date":str,"source":str,"quote":str,"reflection":str},
 "actions":{"title":str,"category":str,"date":str,"source":str,"status":str,"action":str,"result":str},
 "cards":{"title":str,"category":str,"date":str,"answer":str,"source":str,"due":str,"interval":int,"reviews":int},
 "outlines":{"title":str,"category":str,"date":str,"audience":str,"purpose":str,"outline":str,"references":str},
}
MAX_BYTES=20*1024*1024

def empty():
    return {"version":1,**{k:[] for k in SCHEMA}}

def record(**fields):
    return {"id":uuid.uuid4().hex,**fields}

def validate(data):
    if not isinstance(data,dict) or type(data.get("version")) is not int or data["version"]!=1:
        raise ValueError("未対応のデータ形式です。")
    out=empty()
    ids=set()
    for table,fields in SCHEMA.items():
        rows=data.get(table)
        if not isinstance(rows,list) or len(rows)>10000:
            raise ValueError(f"{table}: 形式または件数が不正です。")
        for row in rows:
            if not isinstance(row,dict):
                raise ValueError("レコードが不正です。")
            identifier=row.get("id")
            if not isinstance(identifier,str) or len(identifier)!=32 or any(c not in "0123456789abcdef" for c in identifier) or identifier in ids:
                raise ValueError("IDが不正・重複しています。")
            ids.add(identifier)
            r={"id":identifier}
            for key,typ in fields.items():
                v=row.get(key)
                if type(v) is not typ or (typ is str and len(v)>20000):
                    raise ValueError(f"{table}.{key} が不正です。")
                r[key]=v
            if not r["title"].strip() or r["category"] not in CATEGORIES:
                raise ValueError("タイトル・分類が不正です。")
            if not date(1900,1,1)<=date.fromisoformat(r["date"])<=date(2200,12,31):
                raise ValueError("記録日が範囲外です。")
            r["date"]=date.fromisoformat(r["date"]).isoformat()
            if table=="books" and r["status"] not in READING: raise ValueError("読書状態が不正です。")
            if table=="actions" and r["status"] not in ACTION: raise ValueError("実践状態が不正です。")
            if table=="cards":
                r["due"]=date.fromisoformat(r["due"]).isoformat()
                if not r["answer"].strip() or not 0<=r["interval"]<=90 or r["reviews"]<0:
                    raise ValueError("復習カードが不正です。")
            out[table].append(r)
    return out

def encode(data):
    return json.dumps(validate(data),ensure_ascii=False,indent=2).encode("utf-8")

class Store:
    def __init__(self,path):
        self.path=Path(path)
    def load(self):
        return validate(json.loads(self.path.read_text(encoding="utf-8"))) if self.path.exists() else empty()
    def save(self,data):
        raw=encode(data)
        if len(raw)>MAX_BYTES: raise ValueError("20MBの保存上限を超えています。")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as tmp:
            p=Path(tmp.name)
            tmp.write(raw)
        try: os.replace(p,self.path)
        finally: p.unlink(missing_ok=True)
    def restore(self,raw):
        if len(raw)>MAX_BYTES: raise ValueError("20MB以下のJSONを指定してください。")
        data=validate(json.loads(raw))
        self.save(data)
        return data

def due_cards(data,today):
    return sorted((r for r in data["cards"] if date.fromisoformat(r["due"])<=today),key=lambda r:r["due"])

def review_card(card,grade,today):
    if grade not in ("again","hard","good"): raise ValueError("評価が不正です。")
    prev=card["interval"]
    interval=1 if grade=="again" else max(1,prev) if grade=="hard" else min(90,max(2,prev*2))
    card["interval"]=interval
    card["due"]=(today+timedelta(days=interval)).isoformat()
    card["reviews"]+=1
    return card

def counts(data):
    return [{"分野":c,"書籍":sum(r["category"]==c for r in data["books"]),
             "知識":sum(r["category"]==c for r in data["knowledge"]),
             "言葉":sum(r["category"]==c for r in data["quotes"]),
             "カード":sum(r["category"]==c for r in data["cards"])} for c in CATEGORIES]

def markdown_outline(row):
    return (f'# {row["title"]}\n\n## 想定読者\n{row["audience"]}\n\n## 目的\n{row["purpose"]}\n\n## 構成案\n{row["outline"]}\n\n## 参考メモ\n{row["references"]}\n').encode("utf-8")

def csv_zip(data):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as z:
        for table,fields in SCHEMA.items():
            out=io.StringIO()
            writer=csv.DictWriter(out,fieldnames=["id",*fields])
            writer.writeheader()
            for r in data[table]:
                writer.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for k,v in r.items()})
            z.writestr(table+".csv",out.getvalue().encode("utf-8-sig"))
    return buffer.getvalue()
