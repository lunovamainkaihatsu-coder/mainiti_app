"""Local data model, validation and backup for Life Strategy."""
import csv
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path

AREAS = ["仕事・キャリア","学習・スキル","事業・創作","家計・暮らし","健康・休息","家族・人間関係","その他"]
SWOT = ["強み","弱み","機会","脅威"]
HORIZONS = ["短期","中期","長期"]
STATES = ["計画中","進行中","保留","完了","見直し"]
PLAN_TYPES = ["A：本命","B：代替","C：予備"]
PLAN_STATES = ["候補","採用中","保留","終了"]
DECISIONS = ["継続","修正","別プランを検討","休止","終了"]
SCHEMA = {
    "situations": {"title":str,"area":str,"date":str,"facts":str,"issues":str,"resources":str,"next_step":str},
    "swot": {"title":str,"area":str,"date":str,"kind":str,"note":str},
    "goals": {"title":str,"area":str,"date":str,"horizon":str,"deadline":str,"reason":str,"criteria":str,"progress":int,"state":str},
    "strategies": {"title":str,"date":str,"goal_id":str,"approach":str,"actions":str,"resources":str,"risks":str,"state":str},
    "plans": {"title":str,"date":str,"strategy_id":str,"kind":str,"approach":str,"benefits":str,"risks":str,"resources":str,"trigger":str,"state":str},
    "reviews": {"title":str,"date":str,"strategy_id":str,"result":str,"learning":str,"decision":str,"next_step":str},
}
REFERENCES = {"strategies":("goal_id","goals"),"plans":("strategy_id","strategies"),"reviews":("strategy_id","strategies")}
ENUMS = {"area":AREAS,"horizon":HORIZONS,"decision":DECISIONS}
MAX_BYTES = 20*1024*1024

def empty():
    return {"version":1, **{k:[] for k in SCHEMA}}

def new_record(**values):
    return {"id":uuid.uuid4().hex,**values}

def valid_date(value):
    day = date.fromisoformat(value)
    if not date(1900,1,1) <= day <= date(2200,12,31):
        raise ValueError("日付は1900〜2200年にしてください。")
    return day.isoformat()

def validate(data):
    if not isinstance(data,dict) or type(data.get("version")) is not int or data["version"]!=1:
        raise ValueError("未対応のデータ形式です。")
    out=empty()
    seen=set()
    for table,fields in SCHEMA.items():
        rows=data.get(table)
        if not isinstance(rows,list) or len(rows)>10000:
            raise ValueError(f"{table}: 件数・形式が不正です。")
        for r in rows:
            if not isinstance(r,dict):
                raise ValueError("レコード形式が不正です。")
            uid=r.get("id")
            if not isinstance(uid,str) or len(uid)!=32 or any(c not in "0123456789abcdef" for c in uid) or uid in seen:
                raise ValueError("IDが不正・重複しています。")
            seen.add(uid)
            clean={"id":uid}
            for key,typ in fields.items():
                v=r.get(key)
                if type(v) is not typ or (typ is str and len(v)>12000):
                    raise ValueError(f"{table}.{key} の形式が不正です。")
                if key in ENUMS and v not in ENUMS[key]:
                    raise ValueError(f"{key} の値が不正です。")
                clean[key]=v
            if not clean["title"].strip(): raise ValueError("タイトルが空です。")
            clean["date"]=valid_date(clean["date"])
            if "deadline" in clean and clean["deadline"]: clean["deadline"]=valid_date(clean["deadline"])
            if table=="goals" and not 0<=clean["progress"]<=100: raise ValueError("進捗は0〜100です。")
            if "state" in clean and clean["state"] not in (PLAN_STATES if table=="plans" else STATES): raise ValueError("状態が不正です。")
            if table=="swot" and clean["kind"] not in SWOT: raise ValueError("SWOT種別が不正です。")
            if table=="plans" and clean["kind"] not in PLAN_TYPES: raise ValueError("プラン種別が不正です。")
            out[table].append(clean)
    for child,(field,parent) in REFERENCES.items():
        ids={r["id"] for r in out[parent]}
        if any(r[field] not in ids for r in out[child]):
            raise ValueError("関連する目標・作戦が見つかりません。")
    seen_plans=set()
    for r in out["plans"]:
        pair=(r["strategy_id"],r["kind"])
        if pair in seen_plans: raise ValueError("同じ作戦・プラン種別は1件までです。")
        seen_plans.add(pair)
    return out

def dependent_count(data, table, identifier):
    return sum(sum(r[field]==identifier for r in data[child]) for child,(field,parent) in REFERENCES.items() if parent==table)

def encode(data):
    return json.dumps(validate(data),ensure_ascii=False,indent=2).encode("utf-8")

class Store:
    def __init__(self,path):
        self.path=Path(path)
    def load(self):
        return validate(json.loads(self.path.read_text(encoding="utf-8"))) if self.path.exists() else empty()
    def save(self,data):
        raw=encode(data)
        if len(raw)>MAX_BYTES: raise ValueError("データ上限20MBを超えています。")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as tmp:
            p=Path(tmp.name)
            tmp.write(raw)
        try: os.replace(p,self.path)
        finally: p.unlink(missing_ok=True)
    def restore(self,raw):
        if len(raw)>MAX_BYTES: raise ValueError("JSONは20MB以下にしてください。")
        data=validate(json.loads(raw))
        self.save(data)
        return data

def csv_zip(data):
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for table,fields in SCHEMA.items():
            buf=io.StringIO()
            w=csv.DictWriter(buf,fieldnames=["id",*fields])
            w.writeheader()
            for r in data[table]:
                w.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for k,v in r.items()})
            z.writestr(table+".csv",buf.getvalue().encode("utf-8-sig"))
    return output.getvalue()

def summarize(data):
    return {"goals":len(data["goals"]),"active":sum(r["state"]=="進行中" for r in data["strategies"]),
            "plans":len(data["plans"]),"reviews":len(data["reviews"])}
