"""두 지문을 비교해 복제율을 계산한다. 코드 50% + 구조 30% + 에셋 20%."""
from collections import Counter

def contain(a, b):
    return None if not a else len(a & b) / len(a)


def union(fp, key):
    s = set()
    for sc in fp["scripts"]:
        s |= set(sc[key])
    return s


def compare(sub, org):
    code_raw = contain(union(sub, "raw"), union(org, "raw"))
    code_skel = contain(union(sub, "skel"), union(org, "skel"))
    code = None if code_raw is None else max(code_raw, code_skel or 0)
    struct = contain(set(sub["structure"]), set(org["structure"]))
    asset = contain(set(sub["assets"]), set(org["assets"]))
    used = [(v, w) for v, w in ((code, .5), (struct, .3), (asset, .2)) if v is not None]
    total = sum(w for _, w in used)
    score = sum(v * w for v, w in used) / total if total else 0.0

    # 조각마다 그 조각을 가진 원작 스크립트 번호를 한 번만 모아 둔다.
    # 스크립트마다 원작 스크립트 전부와 집합을 새로 만들어 겹쳐 보면 스크립트 수의 제곱만큼 느려진다
    index = {}
    for j, o in enumerate(org["scripts"]):
        for sh in set(o["raw"]):
            index.setdefault(sh, []).append(j)
    pairs = []
    for s in sub["scripts"]:
        ss = set(s["raw"])
        if not ss:
            continue
        hits = Counter(j for sh in ss for j in index.get(sh, ()))
        if not hits:
            continue
        top = max(hits.values())
        j = min(k for k, v in hits.items() if v == top)  # 동점이면 앞선 원작 스크립트 (이전 방식과 같음)
        if top / len(ss) >= 0.3:
            pairs.append((top / len(ss), s, org["scripts"][j]))
    pairs.sort(key=lambda x: -x[0])
    return {"score": score, "code": code, "structure": struct, "assets": asset, "pairs": pairs[:5]}


def verdict(p):
    return "낮음" if p < 20 else "의심" if p < 50 else "높음" if p < 75 else "매우 높음"
