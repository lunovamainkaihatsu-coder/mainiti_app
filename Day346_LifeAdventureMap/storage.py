"""Life Adventure Map: local storage, image normalization, and data exports."""
import base64
import csv
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path
from PIL import Image, ImageOps

REGIONS=["旅・自然","学習・知識","創作・趣味","人・交流","仕事・技術","暮らし・食","休息・癒し","その他"]
ICONS=["🏔️","📚","🎨","🤝","⚙️","🍵","🌿","✨"]
STATES=["いつか","計画中","冒険中","体験済み","保留"]
IDEAS=[
 ("旅・自然","近所のいつもと違う道を、安全な範囲で眺めてみる"),
 ("学習・知識","気になる言葉をひとつ調べる"),
 ("創作・趣味","自由に短い文章や絵を作ってみる"),
 ("人・交流","誰かに伝えたいことをメモしてみる"),
 ("仕事・技術","身近な便利な工夫をひとつ見つける"),
 ("暮らし・食","好きな飲み物や食べ物をゆっくり楽しむ"),
 ("休息・癒し","好きな場所でひと息つく"),
 ("その他","以前気になっていたことを思い出す"),
]
SCHEMA={
 "interests":{"title":str,"region":str,"date":str,"note":str},
 "quests":{"title":str,"region":str,"date":str,"interest_id":str,"state":str,"purpose":str,"step":str,"note":str},
 "logs":{"title":str,"region":str,"date":str,"quest_id":str,"place":str,"note":str,"discovery":str,"image":str,"favorite":bool},
 "discoveries":{"title":str,"region":str,"date":str,"log_id":str,"note":str},
}
REFS={"quests":{"interest_id":"interests"},"logs":{"quest_id":"quests"},"discoveries":{"log_id":"logs"}}
MAX_BYTES=40*1024*1024
MAX_IMAGE=10*1024*1024

def empty(): return {"version":1,**{k:[] for k in SCHEMA}}
def record(**fields): return {"id":uuid.uuid4().hex,**fields}
def normalize_image(raw):
    if len(raw)>MAX_IMAGE: raise ValueError("画像は10MB以下にしてください。")
    with Image.open(io.BytesIO(raw)) as img:
        if img.width*img.height>30_000_000: raise ValueError("画像の画素数が大きすぎます。")
        img=ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((1600,1600))
        buf=io.BytesIO();img.save(buf,"JPEG",quality=84)
    return base64.b64encode(buf.getvalue()).decode("ascii")
def decode_image(value,verify=False):
    if not value: return b""
    if len(value)>MAX_IMAGE*2: raise ValueError("画像データが大きすぎます。")
    raw=base64.b64decode(value,validate=True)
    if len(raw)>MAX_IMAGE: raise ValueError("画像データが大きすぎます。")
    if verify:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format!="JPEG" or img.width*img.height>30_000_000: raise ValueError("画像形式が不正です。")
            img.load()
    return raw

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
                if type(v) is not t or (t is str and k!="image" and len(v)>12000): raise ValueError(f"{table}.{k} が不正です。")
                r[k]=v
            d=date.fromisoformat(r["date"])
            if not date(1900,1,1)<=d<=date(2200,12,31) or not r["title"].strip() or r["region"] not in REGIONS: raise ValueError("日付・タイトル・分野が不正です。")
            r["date"]=d.isoformat()
            if table=="quests" and r["state"] not in STATES: raise ValueError("状態が不正です。")
            if table=="logs" and r["image"]: decode_image(r["image"],verify=True)
            out[table].append(r)
    for table,refs in REFS.items():
        for field,parent in refs.items():
            ids={r["id"] for r in out[parent]}
            for r in out[table]:
                if r[field] and r[field] not in ids: raise ValueError("関連記録が見つかりません。")
    return out
def encode(data): return json.dumps(validate(data),ensure_ascii=False,indent=2).encode("utf-8")
class Store:
    def __init__(self,path): self.path=Path(path)
    def load(self): return validate(json.loads(self.path.read_text(encoding="utf-8"))) if self.path.exists() else empty()
    def save(self,data):
        raw=encode(data)
        if len(raw)>MAX_BYTES: raise ValueError("保存上限40MBを超えています。")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as f:
            p=Path(f.name);f.write(raw)
        try: os.replace(p,self.path)
        finally: p.unlink(missing_ok=True)
    def restore(self,raw):
        if len(raw)>MAX_BYTES: raise ValueError("JSONは40MB以下にしてください。")
        d=validate(json.loads(raw));self.save(d);return d

def dependents(data,table,uid):
    return sum(sum(r[f]==uid for r in data[t]) for t,refs in REFS.items() for f,p in refs.items() if p==table)
def filter_rows(data,table,region="",query="",year="",favorite=False):
    q=query.strip().casefold()
    return sorted([r for r in data[table] if (not region or r["region"]==region) and (not year or r["date"][:4]==year) and (not favorite or r.get("favorite")) and (not q or q in " ".join(str(v) for k,v in r.items() if k not in ("id","image")).casefold())],key=lambda r:r["date"],reverse=True)
def region_counts(data):
    return [{"分野":a,"興味":sum(r["region"]==a for r in data["interests"]),"クエスト":sum(r["region"]==a for r in data["quests"]),"冒険記録":sum(r["region"]==a for r in data["logs"]),"発見":sum(r["region"]==a for r in data["discoveries"])} for a in REGIONS]
def idea_pool(data,region=""):
    return [(a,t,"") for a,t in IDEAS if not region or a==region]+[(r["region"],r["title"],r["id"]) for r in data["quests"] if r["state"] in ("いつか","計画中") and (not region or r["region"]==region)]

def csv_zip(data):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for table,fields in SCHEMA.items():
            out=io.StringIO();w=csv.DictWriter(out,fieldnames=["id",*[k for k in fields if k!="image"]]);w.writeheader()
            for r in data[table]:
                w.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for k,v in r.items() if k!="image"})
            z.writestr(table+".csv",out.getvalue().encode("utf-8-sig"))
    return b.getvalue()
