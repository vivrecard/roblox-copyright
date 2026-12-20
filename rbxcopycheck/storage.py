"""원작 DB(JSON 파일 묶음) 읽기."""
import hashlib
import json
import re

from .config import DB_DIR


def load_db():
    DB_DIR.mkdir(parents=True, exist_ok=True)
    out = {}
    for p in DB_DIR.glob("*.json"):
        try:
            rec = json.loads(p.read_text())
        except Exception:
            continue
        if isinstance(rec, dict):  # 손상된 파일 하나 때문에 목록 전체가 안 열리지 않게 한다
            out[p.stem] = rec
    return out


def split_db(db):
    return ({n: o for n, o in db.items() if "scripts" in o},
            {n: o for n, o in db.items() if o.get("kind") == "web"})


def original_key(rec, db):
    """공개 정보 원작을 저장할 파일 이름(키). 같은 이름의 다른 게임이 이미 있으면 꼬리표를 붙인다.
    꼬리표는 실행할 때마다 같아야 하므로 내장 hash() 대신 md5를 쓴다"""
    base = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", rec.get("name") or "").strip()[:60].rstrip(" .") or "원작"
    # Windows와 macOS는 대소문자만 다른 이름을 같은 파일로 본다
    same = next((k for k in db if k.casefold() == base.casefold()), None)
    if same is None:
        return base
    if db[same].get("url") == rec.get("url"):
        return same
    tail = rec.get("universeId") or hashlib.md5((rec.get("url") or "").encode()).hexdigest()[:8]
    return f"{base}_{tail}"
