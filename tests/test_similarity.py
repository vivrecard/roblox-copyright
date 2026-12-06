import pytest

from rbxcopycheck.similarity import image, meta

DESC_A = "Build your own tower tycoon, collect golden coins, upgrade droppers, unlock rainbow trails and rebirth"
DESC_B = "Collect golden coins and build your own tower tycoon, upgrade droppers, unlock rainbow trails, rebirth fast"
DESC_C = "Survive the haunted hospital with friends, find keys, escape monsters before midnight strikes again tonight"


def test_same_name_without_description():
    s = meta.meta_score(("Tower Tycoon", ""), ("tower tycoon!", ""))
    assert s["name"] == 1.0 and s["desc"] is None and s["score"] == pytest.approx(0.6)


def test_name_containing_original_counts_as_match():
    s = meta.meta_score(("Tower Tycoon 2 FREE", ""), ("Tower Tycoon", ""))
    assert s["name"] >= 0.9


def test_description_overlap():
    close = meta.meta_score(("A", DESC_A), ("B", DESC_B))
    far = meta.meta_score(("A", DESC_A), ("B", DESC_C))
    assert close["desc"] > 0.7 and far["desc"] < 0.1


def test_same_game_and_same_creator():
    a = {"universeId": 5, "url": "u1", "creator": "Studio X"}
    assert meta.same_game(a, {"universeId": 5})
    assert not meta.same_game(a, {"universeId": 6, "url": "u2"})
    assert meta.same_creator(a, {"creator": " studio x "})
    assert not meta.same_creator({"scripts": [], "creator": "Studio X"}, a), "파일은 제작자를 알 수 없다"


def test_profiles(prints):
    assert meta.target_profile(prints["original"]) == ("original", "Welcome to Tower Tycoon")
    assert meta.orig_profile("키", {"description": "d"}) == ("키", "d")


@pytest.mark.skipif(image.Image is None, reason="Pillow 없음")
def test_image_similarity():
    grad = image.Image.linear_gradient("L")
    same = image.image_similarity(grad, grad.copy())
    diff = image.image_similarity(grad.rotate(90), grad.rotate(270))
    assert same["score"] == 1.0
    assert diff["score"] < 0.2


def test_image_fact_without_urls_is_none():
    assert image.image_fact({"name": "a"}, {"name": "b"}) is None
