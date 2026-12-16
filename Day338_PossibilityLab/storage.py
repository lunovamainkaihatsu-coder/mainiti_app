"""Possibility Lab: local JSON storage and validated backups."""
import csv
import io
import json
import os
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path

AREAS = ["技術・IT", "仕事・事業", "創作・表現", "学習", "暮らし", "運動・自然", "人・交流", "その他"]
STATES = ["気になる", "調べている", "試した", "今はお休み"]
RESULTS = ["計画中", "試した", "途中で終了", "保留"]
SCHEMA = {
    "interests": {"title": str, "area": str, "date": str, "curiosity": int, "state": str, "note": str},
    "experiments": {"title": str, "area": str, "date": str, "hypothesis": str, "action": str, "state": str, "result": str, "learning": str, "next_step": str},
    "wish": {"title": str, "area": str, "date": str, "state": str, "note": str},
    "discoveries": {"title": str, "area": str, "date": str, "note": str, "source": str},
}
IDEAS = [
    ("技術・IT", "気になる技術を1つ調べて、身近な用途を考える"),
    ("仕事・事業", "身近な困りごとを1つ書き出してみる"),
    ("創作・表現", "短い文章や落書きを自由に作ってみる"),
    ("学習", "知らない言葉を1つ調べてみる"),
    ("暮らし", "いつもと違うお茶やコーヒーを楽しんでみる"),
    ("運動・自然", "窓の外を眺めたり、無理のない範囲で外の空気を感じる"),
    ("人・交流", "話してみたい話題を1つメモしてみる"),
    ("その他", "昔気になっていたことを1つ思い出してみる"),
]

def fresh():
    return {"version": 1, **{k: [] for k in SCHEMA}}

def record(**kwargs):
    return {"id": uuid.uuid4().hex, **kwargs}

def validate(value):
    if not isinstance(value, dict) or type(value.get("version")) is not int or value["version"] != 1:
        raise ValueError("対応していないバックアップ形式です。")
    result = fresh()
    seen = set()
    for kind, fields in SCHEMA.items():
        rows = value.get(kind)
        if not isinstance(rows, list) or len(rows) > 10000:
            raise ValueError(f"{kind} の形式または件数が不正です。")
        for r in rows:
            if not isinstance(r, dict) or not isinstance(r.get("id"), str):
                raise ValueError("IDが不正です。")
            identifier = r["id"]
            if len(identifier) != 32 or any(c not in "0123456789abcdef" for c in identifier) or identifier in seen:
                raise ValueError("IDが不正または重複しています。")
            seen.add(identifier)
            clean = {"id": identifier}
            for key, typ in fields.items():
                v = r.get(key)
                if type(v) is not typ or (typ is str and len(v) > 12000):
                    raise ValueError(f"{kind}.{key} が不正です。")
                clean[key] = v
            day = date.fromisoformat(clean["date"])
            if not date(1900,1,1) <= day <= date(2200,12,31) or not clean["title"].strip() or clean["area"] not in AREAS:
                raise ValueError("日付・タイトル・分野が不正です。")
            if kind == "interests" and (not 0 <= clean["curiosity"] <= 5 or clean["state"] not in STATES):
                raise ValueError("興味の状態が不正です。")
            if kind == "experiments" and clean["state"] not in RESULTS:
                raise ValueError("実験状態が不正です。")
            if kind == "wish" and clean["state"] not in ["いつか", "試した", "今はお休み"]:
                raise ValueError("候補の状態が不正です。")
            result[kind].append(clean)
    return result

def encode(data):
    return json.dumps(validate(data), ensure_ascii=False, indent=2).encode("utf-8")

class Store:
    def __init__(self, path):
        self.path = Path(path)
    def load(self):
        if not self.path.exists():
            return fresh()
        return validate(json.loads(self.path.read_text(encoding="utf-8")))
    def save(self, data):
        content = encode(data)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as temp:
            p = Path(temp.name)
            temp.write(content)
        try:
            os.replace(p, self.path)
        finally:
            p.unlink(missing_ok=True)
    def restore(self, raw):
        if len(raw) > 20 * 1024 * 1024:
            raise ValueError("20MB以下のJSONを指定してください。")
        d = validate(json.loads(raw))
        self.save(d)
        return d

def csv_zip(data):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        for table, fields in SCHEMA.items():
            out = io.StringIO()
            writer = csv.DictWriter(out, fieldnames=["id", *fields])
            writer.writeheader()
            for row in data[table]:
                writer.writerow({k: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v for k,v in row.items()})
            z.writestr(table+".csv", out.getvalue().encode("utf-8-sig"))
    return output.getvalue()

def area_counts(data):
    return [{"分野": a, "興味": sum(r["area"]==a for r in data["interests"]),
             "実験": sum(r["area"]==a for r in data["experiments"]),
             "発見": sum(r["area"]==a for r in data["discoveries"])} for a in AREAS]
