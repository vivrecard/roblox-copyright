"""원작 DB(JSON 파일 묶음) 읽기."""
import json

from .config import DB_DIR


def load_db():
    DB_DIR.mkdir(parents=True, exist_ok=True)
    out = {}
    for p in DB_DIR.glob("*.json"):
        try:
            out[p.stem] = json.loads(p.read_text())
        except Exception:
            pass
    return out


def split_db(db):
    return ({n: o for n, o in db.items() if "scripts" in o},
            {n: o for n, o in db.items() if o.get("kind") == "web"})
