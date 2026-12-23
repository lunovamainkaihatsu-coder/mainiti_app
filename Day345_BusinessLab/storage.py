"""Local data storage, KPI tracking and business-plan export."""
import csv
import io
import json
import math
import os
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path

AREAS=["経営・戦略","マーケティング","商品・サービス","組織・人材","会計・財務","技術・品質","その他"]
HORIZONS=["短期","中期","長期"]
STATES=["計画中","進行中","完了","保留"]
DIRECTIONS=["以上","以下"]
SCHEMA={
 "knowledge":{"title":str,"date":str,"area":str,"source":str,"summary":str,"application":str},
 "philosophy":{"title":str,"date":str,"mission":str,"vision":str,"values":str,"principle":str},
 "competitors":{"title":str,"date":str,"audience":str,"product":str,"strengths":str,"weaknesses":str,"difference":str,"source":str},
 "strategies":{"title":str,"date":str,"area":str,"horizon":str,"goal":str,"approach":str,"steps":str,"state":str},
 "models":{"title":str,"date":str,"audience":str,"value":str,"channels":str,"relationship":str,"revenue":str,"resources":str,"activities":str,"partners":str,"costs":str},
 "kpis":{"title":str,"date":str,"unit":str,"direction":str,"target":float,"deadline":str,"definition":str},
 "measurements":{"kpi_id":str,"date":str,"actual":float,"note":str},
 "practice":{"title":str,"date":str,"knowledge_id":str,"strategy_id":str,"hypothesis":str,"action":str,"result":str,"learning":str,"next_step":str},
}
TITLES={"knowledge":"経営知識","philosophy":"経営哲学","competitors":"競合分析","strategies":"経営戦略","models":"ビジネスモデル","kpis":"KPI","measurements":"KPI実績","practice":"経営実践"}
REFS={"measurements":{"kpi_id":"kpis"},"practice":{"knowledge_id":"knowledge","strategy_id":"strategies"}}
OPTIONS={"area":AREAS,"horizon":HORIZONS,"state":STATES,"direction":DIRECTIONS}
LABELS={"source":"出典・確認先","summary":"要点","application":"経営への応用","mission":"存在意義","vision":"未来像","values":"価値観","principle":"判断基準","audience":"対象顧客","product":"商品・サービス","strengths":"強み","weaknesses":"弱み・課題（仮説）","difference":"差別化案","goal":"目標","approach":"戦略","steps":"行動計画","value":"提供価値","channels":"チャネル","relationship":"顧客との関係","revenue":"収益の仕組み（仮説）","resources":"主要資源","activities":"主要活動","partners":"協力者・パートナー","costs":"費用構造（仮説）","unit":"単位","definition":"計測方法・集計期間","note":"メモ","hypothesis":"仮説","action":"実践したこと","result":"結果","learning":"学び","next_step":"次の行動"}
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
            if not isinstance(row,dict): raise ValueError("レコード形式が不正です。")
            uid=row.get("id")
            if not isinstance(uid,str) or len(uid)!=32 or any(c not in "0123456789abcdef" for c in uid) or uid in seen: raise ValueError("IDが不正・重複しています。")
            seen.add(uid);r={"id":uid}
            for k,t in fields.items():
                v=row.get(k)
                if t is float:
                    if type(v) not in (float,int) or not -1e15<=v<=1e15 or not math.isfinite(v): raise ValueError("数値が範囲外です。")
                    v=float(v)
                elif type(v) is not t or (t is str and len(v)>12000): raise ValueError(f"{table}.{k} が不正です。")
                if k in OPTIONS and v not in OPTIONS[k]: raise ValueError("選択値が不正です。")
                r[k]=v
            if "title" in r and not r["title"].strip(): raise ValueError("タイトルを入力してください。")
            r["date"]=checked_date(r["date"])
            if r.get("deadline"): r["deadline"]=checked_date(r["deadline"])
            if table=="kpis" and not r["unit"].strip(): raise ValueError("KPI単位を入力してください。")
            out[table].append(r)
    for child,refs in REFS.items():
        for field,parent in refs.items():
            ids={r["id"] for r in out[parent]}
            for r in out[child]:
                if child=="practice" and not r[field]: continue
                if r[field] not in ids: raise ValueError("関連する記録がありません。")
    unique=set()
    for r in out["measurements"]:
        key=(r["kpi_id"],r["date"])
        if key in unique: raise ValueError("同じKPI・日付の実績は1件までです。")
        unique.add(key)
    return out
def encode(data): return json.dumps(validate(data),ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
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
def dependents(data,table,uid):
    return sum(sum(r[f]==uid for r in data[child]) for child,refs in REFS.items() for f,parent in refs.items() if parent==table)
def history(data,kpi_id):
    return sorted((r for r in data["measurements"] if r["kpi_id"]==kpi_id),key=lambda r:r["date"])
def kpi_status(kpi,actual):
    if actual is None: return "未計測"
    met=actual>=kpi["target"] if kpi["direction"]=="以上" else actual<=kpi["target"]
    return "目標範囲内" if met else "目標範囲外"
def upsert_measurement(data,kpi_id,day,actual,note):
    r=next((r for r in data["measurements"] if r["kpi_id"]==kpi_id and r["date"]==day),None)
    if r: r.update(actual=actual,note=note)
    else: data["measurements"].append(record(kpi_id=kpi_id,date=day,actual=actual,note=note))
def plan_export(data,title,tables):
    lines=["# "+title,"","本人が登録した計画・仮説・記録の整理。",""]
    names={r["id"]:r["title"] for table in SCHEMA if table!="measurements" for r in data[table]}
    for table in tables:
        lines.extend(["## "+TITLES[table],""])
        for r in data[table]:
            lines.extend(["### "+r["title"],r["date"],""])
            for k,v in r.items():
                if k in ("id","title","date") or v=="": continue
                label=LABELS.get(k,{"area":"分野","horizon":"期間","state":"状態","direction":"目標条件","target":"目標値","deadline":"目標日","knowledge_id":"関連知識","strategy_id":"関連戦略"}.get(k,k))
                lines.extend([f"**{label}**",str(names.get(v,v) if k.endswith("_id") else v),""])
            if table=="kpis":
                h=history(data,r["id"]);last=h[-1] if h else None
                lines.append("最新実績："+(f'{last["actual"]:g} {r["unit"]}（{last["date"]}）' if last else "未計測"))
                lines.append("")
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
