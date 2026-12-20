"""판정 기준을 숫자로 고정한다. 기준을 실수로 바꿔도 다른 테스트가 알아채지 못하던 부분이다"""
import pytest

from rbxcopycheck.engine.compare import compare
from rbxcopycheck.evidence import check
from rbxcopycheck.evidence.strength import strength
from rbxcopycheck.storage import split_db
from rbxcopycheck.ui import batch_dialog


def _fp(raw=(), structure=(), assets=()):
    return {"file": "a.rbxlx", "scripts": [{"path": "/S", "raw": list(raw), "skel": list(raw), "source": ""}],
            "structure": list(structure), "assets": list(assets), "texts": []}


@pytest.mark.parametrize("part, weight", [("raw", 0.5), ("structure", 0.3), ("assets", 0.2)])
def test_score_weights(part, weight):
    """세 항목 중 하나만 똑같을 때의 점수가 곧 그 항목의 비중이다"""
    mine = {"raw": [1], "structure": ["/a"], "assets": ["11111"]}
    other = {"raw": [2], "structure": ["/b"], "assets": ["22222"]}
    assert compare(_fp(**mine), _fp(**{**other, part: mine[part]}))["score"] == pytest.approx(weight)


@pytest.mark.parametrize("score, level", [(0.5, "high"), (0.49, "mid"), (0.3, "mid"), (0.29, "low")])
def test_file_strength_thresholds(score, level):
    assert strength({"type": "file", "rows": [{"score": score, "mode": "코드, 구조, 에셋", "res": {}}]})[0] == level


def test_split_db_separates_file_and_web_originals():
    files, webs = split_db({"f": {"scripts": []}, "w": {"kind": "web"}})
    assert (list(files), list(webs)) == (["f"], ["w"])


@pytest.mark.parametrize("n_items, expected", [(1, 0.0), (2, 0.4)])
def test_batch_asks_ai_only_for_suspicious_items(monkeypatch, n_items, expected):
    """여러 개를 검사할 때는 의심도 40% 이상만 AI에 묻는다. 하나만 검사하면 항상 묻는다"""
    from test_batch import FakeDialog
    seen = []
    monkeypatch.setattr(batch_dialog, "check_target", lambda t, db, cfg, ai_min: (
        seen.append(ai_min), {"rows": [], "skipped": [], "ai": None, "ai_est": None, "facts": None})[1])
    items = [{"type": "web", "rec": {"name": str(i)}, "label": str(i)} for i in range(n_items)]
    batch_dialog.BatchDialog._run(FakeDialog(), items, {}, {}, True)
    assert seen == [expected] * n_items


@pytest.mark.parametrize("ai_min, asked", [(0.59, True), (0.61, False)])
def test_ai_minimum_is_respected(monkeypatch, ai_min, asked):
    """이름만 똑같은 공개 게임의 점수는 60%다"""
    calls = []
    monkeypatch.setattr(check, "ai_ready", lambda cfg: (True, ""))
    monkeypatch.setattr(check, "ai_meta_check", lambda *a: calls.append(1) or "AI_ESTIMATE: 10\n답")
    web = lambda i: {"kind": "web", "name": "Same Tower Game", "url": f"u{i}", "creator": f"c{i}"}
    check.check_target(web(1), {"o": web(2)}, {"backend": "local"}, ai_min, img_min=None)
    assert bool(calls) == asked
