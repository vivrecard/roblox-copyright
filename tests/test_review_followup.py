"""두 번째 검토에서 나온 문제: 16턴 수정이 덜 막은 경우들"""
import urllib.error

import pytest

from rbxcopycheck.engine.compare import compare
from rbxcopycheck.engine.fingerprint import fingerprint
from rbxcopycheck.evidence import check
from rbxcopycheck.evidence.facts import facts_lines


def _fp(file, raw, assets=(), source=""):
    return {"file": file, "scripts": [{"path": "/S", "raw": list(raw), "skel": list(raw), "source": source}],
            "structure": [], "assets": list(assets), "texts": []}


def test_file_facts_are_kept_when_name_match_leads():
    """코드 점수가 30% 미만이라 이름이 같은 공개 원작이 대표가 돼도, 똑같은 에셋과 코드 줄은 보여 준다"""
    lines = "\n".join(f"launchSpecialRocket{i}(player)" for i in range(10))
    assets = [f"7000000{i}" for i in range(5)]
    org = _fp("org.rbxlx", range(5), assets, lines)
    sub = _fp("My Tower Game.rbxlx", range(100), assets + [f"8000000{i}" for i in range(95)], lines)
    out = check.check_target(sub, {"파일 원작": org, "My Tower Game": {"kind": "web", "name": "My Tower Game", "url": "u"}})
    assert out["rows"][0]["orig"] == "My Tower Game"
    assert len(out["facts"]["assets"]) == 5 and out["facts"]["scripts"][0]["lines"] == 10
    assert out["facts_orig"] == "파일 원작"
    assert len(facts_lines({"type": "file", **out})) == 2


def test_icon_server_rate_limit_is_not_hidden(monkeypatch):
    """아이콘 주소는 roblox.com이 아니라 tr.rbxcdn.com이다"""
    pytest.importorskip("PIL")
    from rbxcopycheck.similarity import image

    def fail_from(host):
        def fail(url):
            raise urllib.error.HTTPError(f"https://{host}/a.png", 429, "Too Many Requests", None, None)
        monkeypatch.setattr(image, "fetch_image", fail)
    a, b = {"image": "x"}, {"image": "y"}
    fail_from("tr.rbxcdn.com")
    with pytest.raises(urllib.error.HTTPError):
        image.image_fact(a, b)
    for other in ("images.example.com", "notroblox.com"):   # 원작의 다른 사이트 그림이면 그 비교만 건너뛴다
        fail_from(other)
        assert image.image_fact(a, b) is None
