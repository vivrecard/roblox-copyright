"""다른 세션의 검토에서 나온 엔진 문제: 문자열 안의 '--', 기본 이름 오브젝트의 에셋, 주석만 같은 줄"""
import pytest

from rbxcopycheck.engine.compare import compare
from rbxcopycheck.engine.fingerprint import fingerprint, normalize
from rbxcopycheck.evidence.facts import file_facts

BODY = "\n".join(f"local rocket{i} = buildRocket{i}(player, {i})\nif rocket{i}.Ready then rocket{i}:Launch(player.Name) end"
                 for i in range(12))


def _item(cls, name, source=None, props="", kids=""):
    src = f'<ProtectedString name="Source"><![CDATA[{source}]]></ProtectedString>' if source is not None else ""
    return f'<Item class="{cls}"><Properties><string name="Name">{name}</string>{src}{props}</Properties>{kids}</Item>'


def _asset(prop, url):
    return f'<Content name="{prop}"><url>{url}</url></Content>'


@pytest.fixture
def place(tmp_path):
    def make(name, *kids):
        p = tmp_path / f"{name}.rbxlx"
        p.write_text("<roblox>" + _item("Workspace", "Workspace", kids="".join(kids)) + "</roblox>", encoding="utf-8")
        return fingerprint(p)
    return make


@pytest.mark.parametrize("head, tail", [
    ('print("-- start")', 'print("end")'),
    ("print(`it's`)", "print(`it's`)"),
    ('print("--[[ start")', 'print("end")'),
    ("print([[ it's -- ]])", "print('end')"),
])
def test_dashes_and_quotes_in_strings_do_not_hide_code(place, head, tail):
    org = place("org", _item("Script", "Main", BODY))
    sub = place("sub", _item("Script", "Other", f"{head}\n{BODY}\n{tail}"))
    assert compare(sub, org)["code"] > 0.9


def test_comments_are_still_ignored():
    plain = normalize('local a = "x"\nlocal b = 1')[0]
    assert normalize('-- it\'s\nlocal a = "x" -- "y\n--[==[ long\n]] "still" ]==]\nlocal b = 1')[0] == plain
    assert normalize("local a = 1 --[[ never closed\nlocal b = 2")[0] == normalize("local a = 1")[0]


@pytest.mark.parametrize("cls, prop", [("Sound", "SoundId"), ("Decal", "Texture"), ("MeshPart", "MeshId"),
                                       ("Animation", "AnimationId"), ("ImageLabel", "Image")])
def test_assets_of_default_named_objects_count(place, cls, prop):
    kids = [_item(cls, cls, props=_asset(prop, f"rbxassetid://{700000000 + i}")) for i in range(5)]
    sub, org = place("sub", *kids), place("org", *kids)
    assert len(file_facts(sub, org)["assets"]) == 5
    assert compare(sub, org)["assets"] == 1.0


def test_asset_url_forms(place):
    urls = {"rbxassetid://11111": "11111", "http://www.roblox.com/asset/?id=22222": "22222",
            "https://assetdelivery.roblox.com/v1/asset?version=1&amp;id=33333": "33333",
            "rbxthumb://type=Asset&amp;id=44444&amp;w=150&amp;h=150": "44444",
            "rbxthumb://type=AvatarHeadShot&amp;id=55555&amp;w=150&amp;h=150": None}
    fp = place("a", *[_item("Decal", f"D{i}", props=_asset("Texture", u)) for i, u in enumerate(urls)])
    assert fp["assets"] == sorted(v for v in urls.values() if v)


def test_different_strings_after_dashes_are_different_lines(place):
    a = place("a", _item("Script", "M", 'local team = "red--dragon castle"\nlocal area = "blue--dragon lake"'))
    b = place("b", _item("Script", "M", 'local team = "red--racing cars"\nlocal area = "blue--racing road"'))
    assert file_facts(a, b)["scripts"] == []


def test_block_comment_lines_are_not_code_lines(place):
    lic = "--[[\nThis library is licensed under MIT\nCopyright somebody somewhere\n]]\n"
    a, b = place("a", _item("Script", "M", lic + "local x = 1")), place("b", _item("Script", "M", lic + "local y = 2"))
    assert file_facts(a, b)["scripts"] == []


def test_same_lines_late_in_long_script_are_found(place):
    late = "\n".join(f"launchRocket{i}(player, speed)" for i in range(24))
    fill = lambda n: "\n".join(f"local {n}{i} = {i} + 1" for i in range(400))
    a = place("a", _item("Script", "M", fill("left") + "\n" + late))
    b = place("b", _item("Script", "M", fill("right") + "\n" + late))
    assert file_facts(a, b)["scripts"][0]["lines"] == 24
