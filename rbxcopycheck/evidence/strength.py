"""카피 강도 판정과 경고 문구."""

HIGH_FILE, MID_FILE, HIGH_PUB = 0.5, 0.3, 0.6


def strength(item):
    """('high'|'mid'|'low', 근거 목록) - 객관 근거가 받쳐 줄 때만 high"""
    rows = item.get("rows") or []
    if not rows:
        return "low", []
    sc = rows[0]["score"]
    if item.get("type") == "file" and rows[0].get("mode", "코드").startswith("코드"):
        lvl = "high" if sc >= HIGH_FILE else "mid" if sc >= MID_FILE else "low"
        return lvl, ([f"코드, 구조, 에셋 종합 {sc*100:.0f}%"] if lvl != "low" else [])
    d, f, pe = rows[0]["res"], item.get("facts") or {}, item.get("play_evidence") or {}
    img = (f.get("image") or {}).get("score") or 0.0
    checked, marks = len(pe.get("checked", [])), len(pe.get("marks", []))
    why = []
    if sc >= HIGH_PUB and d.get("desc") is not None:
        why.append(f"이름, 설명 유사도 {sc*100:.0f}%")
    if img >= 0.85 and d.get("name", 0) >= 0.5:
        why.append(f"아이콘이 거의 같음({img*100:.0f}%)")
    if checked >= 4 or (marks >= 2 and checked >= 2):
        why.append(f"영상 대조에서 직접 확인: 같은 요소 {checked}개, 같은 장면 {marks}곳")
    if why:
        return "high", why
    long_phrase = any(len(p.split()) >= 8 for p in f.get("phrases", []))
    if sc >= 0.4 or img >= 0.7 or checked >= 2 or marks >= 1 or long_phrase:
        return "mid", ["일부 단서가 있으나 확정하기엔 부족"]
    return "low", []


def banner_for(item, orig_name=""):
    """[(문구, 태그)] - 태그: red(빨강, 굵게) / warn(주황, 굵게) / note"""
    lvl, why = strength(item)
    out = []
    if item.get("type") == "file":
        if lvl == "low":
            return out
        out.append((f"⚠ 원작 '{orig_name}'과(와) 유사한 요소가 발견되었습니다. "
                    "아래 요소를 직접 제작한 고유한 내용으로 수정해 주세요." if lvl == "high" else
                    f"원작 '{orig_name}'과(와) 비슷한 부분이 일부 있습니다. 아래 요소를 확인하고 필요하면 수정해 주세요.", "warn"))
        return out
    if lvl == "high":
        out.append(("⚠ 카피 가능성이 높습니다 (근거: " + ", ".join(why) + "). 직접 확인한 뒤 신고(제보)를 진행해 주세요 → '제보 준비'", "red"))
    elif lvl == "mid":
        out.append(("카피 의심 단서가 있습니다. '영상 대조'로 두 게임을 직접 비교해 더 확인해 보세요.", "warn"))
    return out
