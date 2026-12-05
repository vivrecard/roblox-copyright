import pytest

from rbxcopycheck.engine.fingerprint import fingerprint, normalize, shingles


def test_normalize_strips_comments_strings_numbers():
    raw, skel = normalize('local hp = 100 -- 체력\nprint("hello", hp)')
    assert raw == ["local", "hp", "=", "N", "print", "(", "S", ",", "hp", ")"]
    assert skel == ["local", "I", "=", "N", "print", "(", "S", ",", "I", ")"]


def test_normalize_block_comment():
    raw, _ = normalize("--[[ 여러 줄\n주석 ]] local x = 1")
    assert raw == ["local", "x", "=", "N"]


def test_skeleton_ignores_variable_names():
    _, a = normalize("local coins = player.Coins + 5")
    _, b = normalize("local money = user.Cash + 99")
    assert a == b


def test_shingles_short_input_is_empty():
    assert shingles(["a", "b"], 5) == set()
    assert len(shingles(list("abcdef"), 5)) == 2


def test_fingerprint_reads_scripts_structure_assets_texts(fx):
    fp = fingerprint(fx("original.rbxlx"))
    assert fp["file"] == "original.rbxlx"
    assert {s["path"].rsplit(":", 1)[-1] for s in fp["scripts"]} == {"CoinScript", "ShopConfig"}
    assert fp["assets"] == ["1234567890", "2345678901", "3456789012"]
    assert fp["texts"] == ["Welcome to Tower Tycoon"]
    assert "/Workspace:Workspace/Model:CoinSpawner" in fp["structure"]


def test_trivial_names_are_not_structure(fx):
    fp = fingerprint(fx("original.rbxlx"))
    assert "/Workspace:Workspace" not in fp["structure"]


def test_binary_file_gives_helpful_error(fx):
    with pytest.raises(ValueError, match="rbxlx"):
        fingerprint(fx("binary.rbxl"))


def test_broken_xml_gives_error(tmp_path):
    p = tmp_path / "broken.rbxlx"
    p.write_text("<roblox><Item>", encoding="utf-8")
    with pytest.raises(ValueError, match="XML"):
        fingerprint(p)
