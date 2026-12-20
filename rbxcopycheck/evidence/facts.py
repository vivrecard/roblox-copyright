"""'확인된 사실' 추출: 추정 점수와 분리해서 보여 줄 객관 근거."""
import re
from difflib import SequenceMatcher

from ..engine.fingerprint import strip_comments
from ..similarity.image import image_fact
from ..similarity.meta import norm_name, orig_profile, target_profile


def shared_phrases(a, b, min_words=5, top=3):
    """두 설명에 똑같이 들어 있는 연속 단어열 (가장 긴 순)"""
    tok = lambda s: re.findall(r"[0-9a-z가-힣']+", (s or "").lower())
    wa, wb = tok(a), tok(b)
    sm = SequenceMatcher(None, wa, wb, autojunk=False)
    blocks = sorted((m for m in sm.get_matching_blocks() if m.size >= min_words), key=lambda m: -m.size)
    return [" ".join(wa[m.a:m.a + m.size]) for m in blocks[:top]]


def _norm_line(l):
    return re.sub(r"\s+", " ", l).strip()


# Roblox 스크립트라면 거의 다 쓰는 줄. 똑같아도 베꼈다는 근거가 되지 못해 '확인된 사실'에서 뺀다 (점수 계산에는 그대로 쓴다)
_IDIOM_RE = re.compile(
    r"""local \w+ = (?:game:GetService\(["']\w+["']\)"""
    r"""|(?:game\.)?\w+\.LocalPlayer"""
    r"""|\w+:GetPlayerFromCharacter\(\w+\.Parent\));?"""
    r"""|while true do""")


def file_facts(sub, org):
    """검사 파일과 원작 파일에서 '똑같은' 요소를 그대로 뽑는다"""
    assets = sorted(set(sub["assets"]) & set(org["assets"]))
    struct = sorted(set(sub["structure"]) & set(org["structure"]))
    low = lambda ts: {t.strip().lower() for t in ts if len(t.strip()) >= 4}
    texts = sorted(low(sub.get("texts", [])) & low(org.get("texts", [])))
    lines_of = lambda src: {x for x in (_norm_line(l) for l in strip_comments(src).splitlines()) if len(x) >= 12 and not _IDIOM_RE.fullmatch(x)}
    o_sets = [(o["path"], lines_of(o["source"])) for o in org["scripts"]]
    scripts = []
    for s in sub["scripts"]:
        ls = lines_of(s["source"])
        # 경로가 같은 원작 스크립트가 여럿일 수 있어, 경로로 다시 찾지 않고 겹친 줄을 함께 들고 다닌다
        op, common = max(((op, ls & lo) for op, lo in o_sets), key=lambda x: len(x[1]), default=(None, set()))
        if len(common) >= 2:
            scripts.append({"path": s["path"], "orig_path": op, "lines": len(common),
                            "examples": sorted(common, key=lambda l: (-len(l), l))[:3]})
    scripts.sort(key=lambda x: -x["lines"])
    return {"assets": assets, "structure": struct, "texts": texts, "scripts": scripts[:5]}


def pub_facts(t, o, with_image=False):
    tn, td = target_profile(t)
    on, od = orig_profile("", o)
    a, b = norm_name(tn), norm_name(on)
    f = {"phrases": shared_phrases(td, od),
         "name_match": bool(a and b and (a == b or (min(len(a), len(b)) >= 6 and (a in b or b in a)))),
         "same_genre": bool(t.get("genre") and t.get("genre", "").lower() == (o.get("genre") or "").lower()),
         "image": None}
    if with_image:
        f["image"] = image_fact(t, o)
    return f


def facts_lines(item):
    """화면에 보여줄 '확인된 사실' 목록 (한국어)"""
    f, L = item.get("facts") or {}, []
    if item.get("type") == "file":
        if f.get("assets"):
            L.append(f"• 같은 에셋 ID {len(f['assets'])}개: " + ", ".join(f["assets"][:8]))
        for sc in f.get("scripts", []):
            ex = f" (예: `{sc['examples'][0][:60]}`)" if sc["examples"] else ""
            L.append(f"• 스크립트 {sc['path']} ↔ 원작 {sc['orig_path']}: 똑같은 코드 줄 {sc['lines']}개{ex}")
        if f.get("structure"):
            L.append(f"• 이름, 계층이 같은 오브젝트 {len(f['structure'])}개 (예: {f['structure'][0]})")
        if f.get("texts"):
            L.append("• 같은 화면 문구: " + ", ".join(f["texts"][:6]))
    else:
        if f.get("name_match"):
            L.append("• 게임 이름이 같거나 원작 이름을 그대로 포함합니다")
        for p in f.get("phrases", []):
            L.append(f"• 설명에 똑같은 문장({len(p.split())}단어): \"{p[:80]}\"")
        if f.get("image"):
            L.append(f"• 아이콘 이미지 유사도 {f['image']['score']*100:.0f}% (dHash {f['image']['hash']*100:.0f}% / 픽셀 {f['image']['pixel']*100:.0f}%)")
    pe = item.get("play_evidence") or {}
    if pe.get("marks"):
        L.append(f"• 영상 대조에서 같은 장면으로 표시한 곳 {len(pe['marks'])}곳 (원작↔대상 타임스탬프 링크 기록)")
    if pe.get("checked"):
        L.append("• 직접 확인한 같은 요소: " + ", ".join(pe["checked"]))
    return L
