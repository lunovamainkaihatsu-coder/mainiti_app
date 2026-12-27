"""Validation and atomic local JSON storage."""
from pathlib import Path
from datetime import date
from uuid import uuid4
import json
import os
import tempfile

PATH = Path(__file__).resolve().parent / "data" / "wisdom.json"
MAX_BYTES = 10 * 1024 * 1024
KINDS = ["知恵・教訓", "読書ノート", "哲学・名言"]
CATEGORIES = ["哲学", "経営", "IT・技術", "心理", "仕事", "生活", "人間関係", "その他"]
STATES = ["未実践", "実践中", "振り返り済み"]

def uid():
    return uuid4().hex

def empty():
    return {"version": 1, "notes": [], "links": [], "practices": []}

def note(kind, title, category, source, content, insight, tags):
    return {"id": uid(), "kind": kind, "title": title.strip(), "category": category,
            "source": source, "content": content, "insight": insight,
            "tags": list(dict.fromkeys(t.strip() for t in tags if t.strip())),
            "created": date.today().isoformat(), "favorite": False}

def validate(db):
    if not isinstance(db, dict) or type(db.get("version")) is not int or db["version"] != 1:
        raise ValueError("データ形式が不正です。")
    for key in ("notes", "links", "practices"):
        if not isinstance(db.get(key), list):
            raise ValueError(f"{key} の形式が不正です。")
    ids = set()
    def row_check(row, fields):
        if not isinstance(row, dict):
            raise ValueError("レコードの形式が不正です。")
        for field, typ in {"id": str, **fields}.items():
            if type(row.get(field)) is not typ:
                raise ValueError(f"{field} の型が不正です。")
        if not row["id"] or row["id"] in ids:
            raise ValueError("IDが不正または重複しています。")
        ids.add(row["id"])
    for n in db["notes"]:
        row_check(n, {"kind":str,"title":str,"category":str,"source":str,"content":str,
                      "insight":str,"tags":list,"created":str,"favorite":bool})
        if not n["title"].strip() or n["kind"] not in KINDS or n["category"] not in CATEGORIES:
            raise ValueError("知恵の項目が不正です。")
        if not all(isinstance(t,str) and t.strip() for t in n["tags"]):
            raise ValueError("タグが不正です。")
        date.fromisoformat(n["created"])
    note_ids = {n["id"] for n in db["notes"]}
    pairs = set()
    for l in db["links"]:
        row_check(l, {"a":str,"b":str,"reason":str})
        pair = frozenset((l["a"],l["b"]))
        if len(pair)!=2 or not pair <= note_ids or pair in pairs:
            raise ValueError("関連付けに重複または無効な参照があります。")
        pairs.add(pair)
    for p in db["practices"]:
        row_check(p, {"note_id":str,"date":str,"action":str,"result":str,"next":str,"status":str})
        if p["note_id"] not in note_ids or p["status"] not in STATES or not p["action"].strip():
            raise ValueError("実践記録が不正です。")
        date.fromisoformat(p["date"])
    return db

def loads(raw):
    if len(raw)>MAX_BYTES:
        raise ValueError("10MBを超えるバックアップは読み込めません。")
    return validate(json.loads(raw))

def dumps(db):
    raw = json.dumps(validate(db),ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    if len(raw)>MAX_BYTES:
        raise ValueError("保存上限の10MBを超えました。")
    return raw

def load(path=PATH):
    path=Path(path)
    return loads(path.read_bytes()) if path.exists() else empty()

def save(db,path=PATH):
    raw=dumps(db)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".wisdom-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def remove_note(db,note_id):
    db["notes"][:]=[n for n in db["notes"] if n["id"]!=note_id]
    db["links"][:]=[l for l in db["links"] if note_id not in (l["a"],l["b"])]
    db["practices"][:]=[p for p in db["practices"] if p["note_id"]!=note_id]

def search(notes, keyword="", kind=None, category=None, tags=(), favorite=False):
    words=keyword.casefold().split()
    return [n for n in notes if (not kind or n["kind"]==kind)
            and (not category or n["category"]==category)
            and (not favorite or n["favorite"])
            and set(tags)<=set(n["tags"])
            and all(w in " ".join([n["title"],n["source"],n["content"],n["insight"],*n["tags"]]).casefold() for w in words)]
