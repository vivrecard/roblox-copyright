from rbxcopycheck.evidence import candidates, check, facts
from rbxcopycheck.evidence.strength import banner_for, strength


def web_item(score, desc=0.7, name=0.9, **extra):
    return {"type": "web", "rows": [{"orig": "원작", "score": score, "res": {"name": name, "desc": desc}}], **extra}


def test_shared_phrases_finds_long_identical_runs():
    a = "Welcome! Collect coins and build the tallest tower in the world today"
    b = "New game: collect coins and build the tallest tower in the world. Enjoy"
    assert facts.shared_phrases(a, b) == ["collect coins and build the tallest tower in the world"]


def test_file_facts_lists_identical_elements(prints):
    f = facts.file_facts(prints["copy"], prints["original"])
    assert f["assets"] == ["1234567890", "2345678901", "3456789012"]
    assert f["texts"] == ["welcome to tower tycoon"]
    assert any(s["path"].endswith("ShopConfig") and s["lines"] >= 5 for s in f["scripts"])
    assert facts.file_facts(prints["unrelated"], prints["original"])["scripts"] == []


def test_pub_facts_and_lines():
    t = {"name": "Tower Tycoon FREE", "description": "", "genre": "Tycoon"}
    o = {"name": "Tower Tycoon", "description": "", "genre": "tycoon"}
    f = facts.pub_facts(t, o)
    assert f["name_match"] and f["same_genre"] and f["image"] is None
    lines = facts.facts_lines({"type": "web", "facts": f, "play_evidence": {"marks": [1, 2], "checked": ["UI"]}})
    assert len(lines) == 3


def test_strength_levels_for_public_games():
    assert strength(web_item(0.7))[0] == "high"
    assert strength(web_item(0.7, desc=None))[0] == "mid", "이름만 같은 경우는 높음이 아니다"
    assert strength(web_item(0.1, desc=None))[0] == "low"
    assert strength({"rows": []}) == ("low", [])


def test_video_evidence_raises_strength():
    pe = {"checked": ["a", "b", "c", "d"], "marks": []}
    assert strength(web_item(0.1, desc=None, play_evidence=pe))[0] == "high"


def test_banner_tags():
    assert banner_for(web_item(0.7))[0][1] == "red"
    assert banner_for(web_item(0.1, desc=None)) == []
    file_item = {"type": "file", "rows": [{"orig": "원작", "score": 0.8, "res": {}}]}
    assert banner_for(file_item, "원작")[0][1] == "warn"


def test_check_target_file_against_mixed_db(prints):
    db = {"파일원작": prints["original"], "웹원작": {"kind": "web", "name": "Zombie Rush", "description": ""}}
    out = check.check_target(prints["copy"], db)
    assert out["rows"][0]["orig"] == "파일원작" and out["rows"][0]["mode"].startswith("코드")
    assert out["rows"][0]["score"] >= 0.9
    assert out["facts"]["assets"] and out["ai"] is None


def test_check_target_skips_same_game_and_creator():
    db = {"A": {"kind": "web", "name": "Tower", "universeId": 1, "creator": "x"},
          "B": {"kind": "web", "name": "Tower 2", "universeId": 2, "creator": "Dev"},
          "C": {"kind": "web", "name": "Tower Tycoon", "universeId": 3, "creator": "y"}}
    t = {"kind": "web", "name": "Tower Tycoon", "universeId": 1, "creator": "dev", "description": ""}
    out = check.check_target(t, db, img_min=None)
    assert [r["orig"] for r in out["rows"]] == ["C"]
    assert len(out["skipped"]) == 2


def test_check_target_parses_ai_estimate(monkeypatch):
    monkeypatch.setattr(check, "ai_ready", lambda cfg: (True, ""))
    monkeypatch.setattr(check, "ai_meta_check", lambda *a: "AI_ESTIMATE: 250\n판단: 비슷함")
    db = {"C": {"kind": "web", "name": "Tower Tycoon"}}
    out = check.check_target({"kind": "web", "name": "Tower Tycoon"}, db, cfg={"backend": "local"}, img_min=None)
    assert out["ai_est"] == 100 and out["ai"] == "판단: 비슷함"


def test_search_queries_drop_generic_words():
    sub = {"file": "Tower_Tycoon copy (2) final.rbxlx", "texts": ["Label", "Welcome to Tower Tycoon", "123", "OK"]}
    assert candidates.search_queries(sub) == ["Tower Tycoon", "Welcome to Tower Tycoon"]
    assert candidates.find_candidates({"file": "copy.rbxlx", "texts": []}) == ([], "noquery")


def test_find_candidates_dedupes_and_reports_errors(monkeypatch):
    monkeypatch.setattr(candidates, "roblox_search",
                        lambda q, per: [{"universeId": 1, "name": "A"}, {"universeId": 1, "name": "A"}])
    got, state = candidates.find_candidates({"file": "Tower.rbxlx", "texts": []})
    assert len(got) == 1 and state == "ok"

    def boom(q, per):
        raise OSError
    monkeypatch.setattr(candidates, "roblox_search", boom)
    assert candidates.find_candidates({"file": "Tower.rbxlx", "texts": []}) == ([], "error")


def test_file_matched_by_public_info_is_not_judged_as_code():
    """파일을 공개 정보 원작과 이름으로만 비교했는데 '코드 종합 점수'로 판정하던 버그"""
    item = {"type": "file", "rows": [{"orig": "원작", "score": 0.6, "mode": "공개 정보(이름, 설명)",
                                      "res": {"name": 1.0, "desc": None}}]}
    lvl, why = strength(item)
    assert lvl == "mid"
    assert not any("코드" in w for w in why)


def test_same_path_scripts_keep_matching_examples():
    """N5: 원작에 같은 경로의 스크립트가 둘이면 '똑같은 코드 줄' 예시가 비거나 다른 스크립트 것으로 나오던 문제"""
    from rbxcopycheck.evidence.facts import file_facts
    def fp(*sources):
        return {"assets": [], "structure": [], "texts": [],
                "scripts": [{"path": "/Script:Main", "source": s} for s in sources]}
    copied = "spawnRareDragon(player)\ngrantSeasonReward(player)"
    facts = file_facts(fp(copied), fp(copied, "openShopWindow(player)\ncloseShopWindow(player)"))
    assert facts["scripts"][0]["lines"] == 2
    assert set(facts["scripts"][0]["examples"]) == set(copied.splitlines())


def test_common_idiom_lines_are_not_reported_as_facts():
    """N8: Roblox 스크립트라면 거의 다 쓰는 줄이 '똑같은 코드 줄'이라는 확인된 사실로 나오던 문제"""
    from rbxcopycheck.evidence.facts import file_facts
    idioms = ('local Players = game:GetService("Players")\n'
              "local RunService = game:GetService('RunService')\n"
              "local player = Players.LocalPlayer\n"
              "local player = game.Players.LocalPlayer;\n"
              "local player = Players:GetPlayerFromCharacter(hit.Parent)\n"
              "while true do\n")
    def fp(source):
        return {"assets": [], "structure": [], "texts": [], "scripts": [{"path": "/Script:Main", "source": source}]}
    assert file_facts(fp(idioms), fp(idioms))["scripts"] == []
    own = "spawnRareDragon(player)\ngrantSeasonReward(player)\n"
    facts = file_facts(fp(idioms + own), fp(idioms + own))["scripts"]
    assert facts[0]["lines"] == 2
    assert set(facts[0]["examples"]) == set(own.split("\n")[:2])
