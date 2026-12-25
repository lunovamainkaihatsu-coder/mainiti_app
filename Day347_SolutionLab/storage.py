"""Local JSON persistence and validation for Solution Lab."""
import json
import os
import tempfile
from pathlib import Path
from datetime import date
from uuid import uuid4

DATA = Path(__file__).resolve().parent / "data" / "solutions.json"
MAX_BYTES = 10 * 1024 * 1024
STATUSES = ["未着手", "分析中", "実践中", "検証中", "解決済み", "保留"]
CATEGORIES = ["仕事", "学習", "生活", "人間関係", "経営", "その他"]
SCHEMAS = {
    "causes": {"question": str, "hypothesis": str, "evidence": str},
    "solutions": {"title": str, "detail": str, "impact": int, "effort": int, "feasibility": int},
    "actions": {"title": str, "due": str, "done": bool, "note": str},
    "reviews": {"date": str, "result": str, "learning": str, "next": str},
}

def new_id():
    return uuid4().hex

def empty():
    return {"version": 1, "issues": []}

def new_issue(title, category, importance, urgency, detail, goal):
    return {"id": new_id(), "title": title, "category": category,
            "importance": importance, "urgency": urgency, "detail": detail,
            "goal": goal, "status": "未着手", "created": date.today().isoformat(),
            **{key: [] for key in SCHEMAS}}

def validate(data):
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1 or not isinstance(data.get("issues"), list):
        raise ValueError("対応していないデータ形式です。")
    ids = set()
    def check_id(row):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"] or row["id"] in ids:
            raise ValueError("IDが不正または重複しています。")
        ids.add(row["id"])
    def check_date(value):
        date.fromisoformat(value)
    def check_score(value):
        if type(value) is not int or not 1 <= value <= 5:
            raise ValueError("評価は1〜5の整数です。")
    for issue in data["issues"]:
        check_id(issue)
        for key in ("title", "category", "detail", "goal", "status", "created"):
            if not isinstance(issue.get(key), str):
                raise ValueError(f"課題の項目 {key} が不正です。")
        if not issue["title"].strip() or issue["status"] not in STATUSES or issue["category"] not in CATEGORIES:
            raise ValueError("課題名、状態、カテゴリが不正です。")
        check_date(issue["created"])
        for key in ("importance", "urgency"):
            check_score(issue.get(key))
        for key, schema in SCHEMAS.items():
            if not isinstance(issue.get(key), list):
                raise ValueError(f"{key} が不正です。")
            for row in issue[key]:
                check_id(row)
                for field, kind in schema.items():
                    if type(row.get(field)) is not kind:
                        raise ValueError(f"{field} が不正です。")
                if key == "solutions":
                    for field in ("impact", "effort", "feasibility"):
                        check_score(row[field])
                if key == "actions":
                    check_date(row["due"])
                if key == "reviews":
                    check_date(row["date"])
    return data

def loads(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("バックアップは10MB以下にしてください。")
    return validate(json.loads(raw))

def dumps(data):
    validate(data)
    raw = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise ValueError("保存上限（10MB）を超えています。")
    return raw

def load(path=DATA):
    path = Path(path)
    return loads(path.read_bytes()) if path.exists() else empty()

def save(data, path=DATA):
    raw = dumps(data)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".solution-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def score(row):
    # Higher impact/feasibility and lower effort are preferred.
    return 2 * row["impact"] + row["feasibility"] + (6 - row["effort"])

def priority(issue):
    return issue["importance"] * issue["urgency"]
