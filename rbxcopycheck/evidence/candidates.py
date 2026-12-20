"""검사 파일에서 검색어를 뽑아 Roblox에서 비슷한 게임 후보를 찾는다."""
import re
import urllib.error
from pathlib import Path

from ..net.roblox import roblox_search


GENERIC_WORDS = {"copy", "final", "new", "untitled", "game", "place", "test", "backup", "roblox",
                 "studio", "map", "v1", "v2", "v3", "복사본", "테스트"}
DEFAULT_GUI_TEXT = {"label", "textlabel", "textbutton", "button", "text", "frame", "textbox"}


def search_queries(sub):
    """검사 대상 파일에서 Roblox 검색에 쓸 검색어를 최대 3개 뽑는다"""
    stem = Path(sub["file"]).stem
    words = [w for w in re.split(r"[\s_\-\.\(\)\[\]]+", stem)
             if w and w.lower() not in GENERIC_WORDS and not w.isdigit()]
    qs = [" ".join(words)[:60]] if words else []
    seen = set()
    texts = sorted({t.strip() for t in sub.get("texts", [])
                    if 4 <= len(t.strip()) <= 40 and t.strip().lower() not in DEFAULT_GUI_TEXT
                    and not re.fullmatch(r"[\d\W]+", t.strip())}, key=len, reverse=True)
    for t in texts:
        if t.lower() not in seen and len(qs) < 3:
            seen.add(t.lower())
            qs.append(t)
    return qs


def find_candidates(sub, per=6, maxn=8):
    """(후보 게임 목록, 상태) - 상태: ok / noquery / error"""
    qs = search_queries(sub)
    if not qs:
        return [], "noquery"
    seen, out, errs = set(), [], 0
    for q in qs:
        try:
            games = roblox_search(q, per)
        except urllib.error.HTTPError as e:
            errs += 1
            if e.code == 429:   # 제한에 걸렸으면 남은 검색어는 보내지 않는다
                break
            continue
        except Exception:
            errs += 1
            continue
        for g in games:
            k = g.get("universeId") or g["name"]
            if k not in seen:
                seen.add(k)
                out.append(g)
    return out[:maxn], ("error" if errs and not out else "ok")
