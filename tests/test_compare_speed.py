"""N2: 스크립트가 많으면 짝 찾기가 스크립트 수의 제곱으로 느려지던 문제"""
import random
import time

from rbxcopycheck.engine.compare import compare


def _fp(n, pool, seed):
    rnd = random.Random(seed)
    return {"scripts": [{"path": f"/S{i}", "raw": sorted(rnd.sample(pool, 300)),
                         "skel": sorted(rnd.sample(pool, 300)), "source": ""} for i in range(n)],
            "structure": [], "assets": []}


def _naive_pairs(sub, org):
    """고치기 전 방식 그대로. 결과가 같아야 한다"""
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
    return pairs[:5]


def test_pairs_match_previous_method():
    pool = list(range(2000))  # 작은 공간에서 뽑아 겹침과 동점이 생기게 한다
    for seed in range(5):
        sub, org = _fp(40, pool, seed), _fp(40, pool, seed + 100)
        org["scripts"][3] = dict(sub["scripts"][7], path="/copy")
        assert compare(sub, org)["pairs"] == _naive_pairs(sub, org)


def test_many_scripts_compare_fast():
    pool = range(10 ** 12)
    sub, org = _fp(400, pool, 1), _fp(400, pool, 2)
    t = time.perf_counter()
    compare(sub, org)
    assert time.perf_counter() - t < 2, "스크립트 400개끼리 비교가 2초를 넘으면 안 된다 (고치기 전 6.5초)"
