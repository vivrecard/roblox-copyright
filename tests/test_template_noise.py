"""N1: Studio 기본 템플릿이 만드는 요소 때문에 무관한 게임끼리 복제로 판정되던 버그"""
from rbxcopycheck.engine.compare import compare
from rbxcopycheck.engine.fingerprint import fingerprint
from rbxcopycheck.evidence.facts import file_facts

SKY_IDS = ("6444884337", "6444884785")
BASEPLATE_TEX = "6372755229"


def _place(models, scripts):
    """새 Baseplate 템플릿과 같은 기본 요소 위에 게임마다 다른 모델과 스크립트를 얹는다"""
    items = "".join(f'<Item class="Model"><Properties><string name="Name">{m}</string></Properties></Item>'
                    for m in models)
    # 스크립트 이름도 게임마다 다르게 짓는다. 같은 자리의 같은 이름은 기본 요소가 아니라 실제 공통점이다.
    sc = "".join(f'<Item class="Script"><Properties><string name="Name">{models[0]}Script{i}</string>'
                 f'<ProtectedString name="Source"><![CDATA[{s}]]></ProtectedString></Properties></Item>'
                 for i, s in enumerate(scripts))
    return f'''<roblox version="4">
<Item class="Workspace"><Properties><string name="Name">Workspace</string></Properties>
 <Item class="Part"><Properties><string name="Name">Baseplate</string></Properties>
  <Item class="Texture"><Properties><string name="Name">Texture</string>
   <Content name="Texture"><url>rbxassetid://{BASEPLATE_TEX}</url></Content></Properties></Item></Item>
 <Item class="SpawnLocation"><Properties><string name="Name">SpawnLocation</string></Properties>
  <Item class="Decal"><Properties><string name="Name">Decal</string></Properties></Item></Item>
 {items}</Item>
<Item class="Lighting"><Properties><string name="Name">Lighting</string></Properties>
 <Item class="Sky"><Properties><string name="Name">Sky</string>
  <Content name="SkyboxBk"><url>rbxassetid://{SKY_IDS[0]}</url></Content>
  <Content name="SkyboxDn"><url>rbxassetid://{SKY_IDS[1]}</url></Content></Properties></Item>
 <Item class="Atmosphere"><Properties><string name="Name">Atmosphere</string></Properties></Item>
 <Item class="BloomEffect"><Properties><string name="Name">Bloom</string></Properties></Item>
 <Item class="DepthOfFieldEffect"><Properties><string name="Name">DepthOfField</string></Properties></Item>
 <Item class="SunRaysEffect"><Properties><string name="Name">SunRays</string></Properties></Item></Item>
<Item class="TextChatService"><Properties><string name="Name">TextChatService</string></Properties></Item>
<Item class="MaterialService"><Properties><string name="Name">MaterialService</string></Properties></Item>
<Item class="Teams"><Properties><string name="Name">Teams</string></Properties></Item>
<Item class="ServerScriptService"><Properties><string name="Name">ServerScriptService</string></Properties>{sc}</Item>
</roblox>'''


def _fp(tmp_path, name, models, scripts):
    p = tmp_path / f"{name}.rbxlx"
    p.write_text(_place(models, scripts), encoding="utf-8")
    return fingerprint(p)


RACE = "local car = workspace.Car\nwhile true do car.Velocity = Vector3.new(0,0,50) task.wait(1) end"
BAKERY = ("local Players = game:GetService('Players')\n"
          "Players.PlayerAdded:Connect(function(p) print(p.Name .. ' joined the bakery') end)")


def test_unrelated_games_on_same_template_are_low(tmp_path):
    a = _fp(tmp_path, "a", ["RaceTrack", "PitStop"], [RACE])
    b = _fp(tmp_path, "b", ["CandyShop", "Oven"], [BAKERY])
    res = compare(a, b)
    assert res["score"] < 0.2, f"같은 템플릿만 공유하는 무관한 게임이 {res['score']:.0%}로 나옴"


def test_template_only_file_without_scripts_is_not_a_copy(tmp_path):
    a = _fp(tmp_path, "a", ["RaceTrack", "PitStop"], [RACE])
    c = _fp(tmp_path, "c", ["CandyShop", "Oven"], [])
    assert compare(c, a)["score"] < 0.2


def test_template_parts_are_not_reported_as_facts(tmp_path):
    a = _fp(tmp_path, "a", ["RaceTrack", "PitStop"], [RACE])
    b = _fp(tmp_path, "b", ["CandyShop", "Oven"], [BAKERY])
    facts = file_facts(b, a)
    assert facts["assets"] == [], "기본 하늘과 바닥 텍스처 ID는 '같은 에셋'으로 내세울 근거가 아니다"
    assert facts["structure"] == [], f"기본 요소가 같은 오브젝트로 나옴: {facts['structure']}"


def test_real_copy_on_template_is_still_caught(tmp_path):
    a = _fp(tmp_path, "a", ["RaceTrack", "PitStop"], [RACE])
    copy = _fp(tmp_path, "copy", ["RaceTrack", "PitStop"], [RACE])
    res = compare(copy, a)
    assert res["score"] >= 0.9
    assert {"/Workspace:Workspace/Model:RaceTrack", "/Workspace:Workspace/Model:PitStop"} <= set(
        file_facts(copy, a)["structure"])
