"""이름과 설명만으로 계산하는 공개 정보 유사도."""
import re
from difflib import SequenceMatcher
from pathlib import Path


STOP = set("""the and for with you your this that from have are was will can all not but game games play
roblox player players new best one get out about 있는 그리고 에서 하는 입니다 게임""".split())


def norm_name(s):
    return re.sub(r"[^0-9a-z가-힣]+", "", (s or "").lower())


def _tokens(s):
    return {w for w in re.findall(r"[0-9a-z가-힣]{3,}", (s or "").lower()) if w not in STOP}


def target_profile(t):
    if "scripts" in t:
        return (Path(t["file"]).stem, " ".join(t.get("texts", [])))
    return (t.get("name", ""), t.get("description", ""))


def orig_profile(key, o):
    if "scripts" in o:
        return (Path(o.get("file", key)).stem, " ".join(o.get("texts", [])))
    return (o.get("name") or key, o.get("description", ""))


def meta_score(tp, op):
    """이름, 설명만으로 계산하는 단순 휴리스틱 (증거가 아니라 참고 지표)"""
    a, b = norm_name(tp[0]), norm_name(op[0])
    name = 0.0
    if a and b:
        name = SequenceMatcher(None, a, b).ratio()
        if min(len(a), len(b)) >= 6 and (a in b or b in a):
            name = max(name, 0.9)
    ta, tb = _tokens(tp[1]), _tokens(op[1])
    desc = None
    if len(ta) >= 8 and len(tb) >= 8:
        inter = len(ta & tb)
        desc = 0.5 * inter / len(ta | tb) + 0.5 * inter / min(len(ta), len(tb))
    score = 0.5 * name + 0.5 * desc if desc is not None else 0.6 * name
    return {"score": score, "name": name, "desc": desc}


def same_game(t, o):
    if "scripts" in t or "scripts" in o:
        return False
    tu, ou = t.get("universeId"), o.get("universeId")
    if tu and ou and tu == ou:
        return True
    return bool(t.get("url") and t.get("url") == o.get("url"))


def same_creator(t, o):
    """같은 제작자의 후속작, 자기 작품은 복제로 보지 않는다"""
    tc = "" if "scripts" in t else (t.get("creator") or "").strip().lower()
    oc = "" if "scripts" in o else (o.get("creator") or "").strip().lower()
    return bool(tc and oc and tc == oc)
