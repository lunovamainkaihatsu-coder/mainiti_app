"""Local persistence and bounded, validated backup I/O."""
import csv
import io
import json
import os
import re
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path

from PIL import Image, ImageOps

CATEGORIES = ["幸せ", "思い出", "情熱", "出会い", "達成", "発見", "趣味", "安らぎ"]
KINDS = ["ゲーム", "映画・特撮", "漫画・書籍", "食べ物", "場所", "音楽", "創作", "過ごし方", "その他"]
TABLES = ("treasures", "favorites", "experience_wishes", "experience_logs", "reflections")
MAX_BACKUP = 100 * 1024 * 1024
MAX_PHOTO = 10 * 1024 * 1024
ID = re.compile(r"^[0-9a-f]{32}$")
PHOTO = re.compile(r"^[0-9a-f]{32}\.jpg$")
FIELDS = {
 "treasures": {"title": str, "date": str, "category": str, "detail": str, "place": str, "companion": str, "rating": int, "photo": str, "favorite": bool, "repeat": bool},
 "favorites": {"title": str, "kind": str, "status": str, "date": str, "detail": str},
 "experience_wishes": {"title": str, "date": str, "detail": str, "status": str, "source": str},
 "experience_logs": {"title": str, "date": str, "detail": str, "wish_id": str},
 "reflections": {"date": str, "detail": str},
}

def empty():
    return {"version": 1, **{k: [] for k in TABLES}, "settings": {}}

def uid():
    return uuid.uuid4().hex

def validate(data):
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("settings"), dict):
        raise ValueError("対応していないデータ形式です。")
    result = empty()
    seen = set()
    for table in TABLES:
        rows = data.get(table)
        if not isinstance(rows, list) or len(rows) > 10000:
            raise ValueError(f"{table} の形式・件数が不正です。")
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not ID.fullmatch(row["id"]) or row["id"] in seen:
                raise ValueError("ID が不正または重複しています。")
            seen.add(row["id"])
            clean = {"id": row["id"]}
            for key, typ in FIELDS[table].items():
                value = row.get(key)
                if type(value) is not typ or (typ is str and len(value) > 20000):
                    raise ValueError(f"{table}: {key} が不正です。")
                clean[key] = value
            date.fromisoformat(clean["date"])
            if "title" in clean and not clean["title"].strip():
                raise ValueError("タイトルが空です。")
            if table == "treasures":
                if clean["category"] not in CATEGORIES or not 0 <= clean["rating"] <= 5:
                    raise ValueError("分類・評価が不正です。")
                if clean["photo"] and not PHOTO.fullmatch(clean["photo"]):
                    raise ValueError("写真名が不正です。")
            if table == "favorites" and (clean["kind"] not in KINDS or clean["status"] not in ["今も好き", "以前好きだった", "また触れたい"]):
                raise ValueError("好きなものの分類が不正です。")
            if table == "experience_wishes" and clean["status"] not in ["いつか", "体験済み"]:
                raise ValueError("体験状態が不正です。")
            result[table].append(clean)
    return result

def encode(data):
    return json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")

def image_bytes(raw):
    if len(raw) > MAX_PHOTO:
        raise ValueError("写真は10MB以下にしてください。")
    with Image.open(io.BytesIO(raw)) as img:
        if img.width * img.height > 30_000_000:
            raise ValueError("写真の画素数が大きすぎます。")
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((1800, 1800))
        buffer = io.BytesIO()
        img.save(buffer, "JPEG", quality=88)
        return buffer.getvalue()

class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.photos = self.root / "photos"
        self.photos.mkdir(exist_ok=True)
        self.path = self.root / "data.json"

    def load(self):
        if not self.path.exists():
            return empty()
        return validate(json.loads(self.path.read_text(encoding="utf-8")))

    def save(self, data):
        raw = encode(validate(data))
        with tempfile.NamedTemporaryFile(dir=self.root, delete=False) as stream:
            temp = Path(stream.name)
            stream.write(raw)
        try:
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)

    def add_photo(self, raw):
        name = uid() + ".jpg"
        (self.photos / name).write_bytes(image_bytes(raw))
        return name

    def backup(self, data):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("data.json", encode(data))
            for name in {r["photo"] for r in data["treasures"] if r["photo"]}:
                p = self.photos / name
                if PHOTO.fullmatch(name) and p.is_file():
                    z.write(p, "photos/" + name)
        return buf.getvalue()

    def restore(self, raw, is_zip):
        if len(raw) > MAX_BACKUP:
            raise ValueError("バックアップは100MB以下にしてください。")
        images = {}
        if is_zip:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                infos = z.infolist()
                names = [i.filename for i in infos]
                if len(set(names)) != len(names) or sum(i.file_size for i in infos) > MAX_BACKUP or len(names) > 10001:
                    raise ValueError("ZIPのサイズ・内容が不正です。")
                if "data.json" not in names:
                    raise ValueError("data.json がありません。")
                for name in names:
                    if name != "data.json" and not (name.startswith("photos/") and PHOTO.fullmatch(name[7:])):
                        raise ValueError("ZIPに未対応のファイルがあります。")
                data = validate(json.loads(z.read("data.json")))
                for name in {r["photo"] for r in data["treasures"] if r["photo"]}:
                    if "photos/" + name in names:
                        images[name] = image_bytes(z.read("photos/" + name))
        else:
            data = validate(json.loads(raw))
        # Never extract archive entries. Give restored pictures fresh names.
        remap = {}
        for name, content in images.items():
            newname = uid() + ".jpg"
            (self.photos / newname).write_bytes(content)
            remap[name] = newname
        for row in data["treasures"]:
            if row["photo"] in remap:
                row["photo"] = remap[row["photo"]]
            elif row["photo"] and not (self.photos / row["photo"]).is_file():
                row["photo"] = ""
        self.save(data)
        return data

def csv_zip(data):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for table in TABLES:
            out = io.StringIO()
            writer = csv.DictWriter(out, fieldnames=["id", *FIELDS[table]])
            writer.writeheader()
            for row in data[table]:
                # Prevent spreadsheet formula execution for untrusted text.
                writer.writerow({k: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v for k,v in row.items()})
            z.writestr(table+".csv", out.getvalue().encode("utf-8-sig"))
    return buf.getvalue()

def markdown(data):
    lines = ["# 人生の宝箱", "", "## 宝物の記録"]
    for row in sorted(data["treasures"], key=lambda r:r["date"], reverse=True):
        lines += [f'### {row["title"]}', f'{row["date"]} | {row["category"]}の宝石', row["detail"], ""]
    for table, label in [("favorites", "好きなもの"), ("experience_wishes", "もう一度体験したい"), ("experience_logs", "再体験の記録"), ("reflections", "振り返り")]:
        lines += ["## "+label, ""]
        for r in data[table]:
            lines += [f'- {r["date"]} {r.get("title","")} {r.get("status","")}：{r["detail"]}']
    return "\n".join(lines).encode("utf-8")
