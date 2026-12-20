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
