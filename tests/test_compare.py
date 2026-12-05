from rbxcopycheck.engine.compare import compare, contain, verdict


def test_contain():
    assert contain(set(), {1}) is None
    assert contain({1, 2}, {2, 3}) == 0.5


def test_same_file_is_full_copy(prints):
    res = compare(prints["original"], prints["original"])
    assert res["score"] == 1.0
    assert all(sim == 1.0 for sim, _, _ in res["pairs"])


def test_renamed_variables_are_still_detected(prints):
    res = compare(prints["copy"], prints["original"])
    assert res["code"] == 1.0, "변수 이름과 주석만 바꾼 복제는 뼈대 비교로 잡혀야 한다"
    assert res["score"] >= 0.9


def test_unrelated_file_scores_low(prints):
    res = compare(prints["unrelated"], prints["original"])
    assert res["score"] < 0.2
    assert res["assets"] is None, "에셋이 없으면 가중치에서 빠져야 한다"
    assert res["pairs"] == []


def test_verdict_bands():
    assert [verdict(p) for p in (0, 19.9, 20, 49.9, 50, 74.9, 75, 100)] == \
        ["낮음", "낮음", "의심", "의심", "높음", "높음", "매우 높음", "매우 높음"]
