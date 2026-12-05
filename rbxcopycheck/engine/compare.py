"""두 지문을 비교해 복제율을 계산한다. 코드 50% + 구조 30% + 에셋 20%."""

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

    pairs = []
    for s in sub["scripts"]:
        ss = set(s["raw"])
        if not ss:
            continue
        best = max(((len(ss & set(o["raw"])) / len(ss), o) for o in org["scripts"]),
                   key=lambda x: x[0], default=(0, None))
        if best[1] and best[0] >= 0.3:
            pairs.append((best[0], s, best[1]))
    pairs.sort(key=lambda x: -x[0])
    return {"score": score, "code": code, "structure": struct, "assets": asset, "pairs": pairs[:5]}


def verdict(p):
    return "낮음" if p < 20 else "의심" if p < 50 else "높음" if p < 75 else "매우 높음"
