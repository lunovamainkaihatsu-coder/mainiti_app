"""Achievement Museum: local JSON, image normalization and portfolio export."""
import base64
import binascii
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

KINDS=["実績","作品","資格・学習","小さな成功・挑戦"]
AREAS=["仕事","技術・開発","学習・資格","創作","事業","暮らし","人間関係","その他"]
FIELDS={"title":str,"kind":str,"area":str,"date":str,"description":str,"role":str,"skills":str,"result":str,"evidence":str,"favorite":bool,"image":str}
MAX_BYTES=40*1024*1024
MAX_IMAGE=10*1024*1024

def empty(): return {"version":1,"exhibits":[]}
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
    try: raw=base64.b64decode(value,validate=True)
    except (ValueError,binascii.Error) as e: raise ValueError("画像の形式が不正です。") from e
    if len(raw)>MAX_IMAGE: raise ValueError("画像データが大きすぎます。")
    if verify:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format!="JPEG" or img.width*img.height>30_000_000: raise ValueError("画像の形式が不正です。")
            img.verify()
    return raw

def validate(data):
    if not isinstance(data,dict) or type(data.get("version")) is not int or data["version"]!=1: raise ValueError("対応していないデータ形式です。")
    rows=data.get("exhibits")
    if not isinstance(rows,list) or len(rows)>10000: raise ValueError("記録形式・件数が不正です。")
    out=empty();seen=set()
    for row in rows:
        if not isinstance(row,dict): raise ValueError("記録形式が不正です。")
        uid=row.get("id")
        if not isinstance(uid,str) or len(uid)!=32 or any(c not in "0123456789abcdef" for c in uid) or uid in seen: raise ValueError("IDが不正・重複しています。")
        seen.add(uid);r={"id":uid}
        for k,t in FIELDS.items():
            v=row.get(k)
            if type(v) is not t or (t is str and k!="image" and len(v)>20000): raise ValueError(f"{k} が不正です。")
            r[k]=v
        day=date.fromisoformat(r["date"])
        if not date(1900,1,1)<=day<=date(2200,12,31) or not r["title"].strip() or r["kind"] not in KINDS or r["area"] not in AREAS: raise ValueError("タイトル・日付・分類が不正です。")
        r["date"]=day.isoformat()
        if r["image"]: decode_image(r["image"],verify=True)
        out["exhibits"].append(r)
    return out

def encode(data): return json.dumps(validate(data),ensure_ascii=False,indent=2).encode("utf-8")

class Store:
    def __init__(self,path): self.path=Path(path)
    def load(self): return validate(json.loads(self.path.read_text(encoding="utf-8"))) if self.path.exists() else empty()
    def save(self,data):
        raw=encode(data)
        if len(raw)>MAX_BYTES: raise ValueError("データ上限40MBを超えています。")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as f:
            p=Path(f.name);f.write(raw)
        try: os.replace(p,self.path)
        finally: p.unlink(missing_ok=True)
    def restore(self,raw):
        if len(raw)>MAX_BYTES: raise ValueError("JSONは40MB以下にしてください。")
        d=validate(json.loads(raw));self.save(d);return d

def filter_rows(data,kind="",area="",year="",query="",favorite=False):
    q=query.strip().casefold()
    return sorted((r for r in data["exhibits"] if (not kind or r["kind"]==kind) and (not area or r["area"]==area) and (not year or r["date"][:4]==year) and (not favorite or r["favorite"]) and (not q or q in " ".join(str(v) for k,v in r.items() if k not in ("image","id")).casefold())),key=lambda r:r["date"],reverse=True)

def csv_bytes(rows):
    b=io.StringIO()
    w=csv.DictWriter(b,fieldnames=["id",*[k for k in FIELDS if k!="image"]]);w.writeheader()
    for r in rows:
        w.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for k,v in r.items() if k!="image"})
    return b.getvalue().encode("utf-8-sig")

def portfolio_zip(rows,title,include_images=False):
    b=io.BytesIO()
    lines=["# "+title,"","※ 本人が登録した記録をもとに作成。",""]
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for r in rows:
            lines += ["## "+r["title"],"",f'{r["date"]} | {r["kind"]} | {r["area"]}',""]
            for key,label in [("description","概要"),("role","自分の担当"),("skills","使用技術・学び"),("result","成果・気づき"),("evidence","参考情報")]:
                if r[key].strip(): lines += ["### "+label,"",r[key],""]
            if include_images and r["image"]:
                path="images/"+r["id"]+".jpg"
                z.writestr(path,decode_image(r["image"]))
                lines += [f"![展示画像]({path})",""]
        z.writestr("portfolio.md","\n".join(lines).encode("utf-8"))
        z.writestr("exhibits.csv",csv_bytes(rows))
    return b.getvalue()
