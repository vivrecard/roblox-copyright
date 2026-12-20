"""rbxlx(XML) 파일에서 스크립트, 구조, 에셋 지문을 뽑는다."""
import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path


SCRIPT_CLASSES = {"Script", "LocalScript", "ModuleScript"}
TRIVIAL = {"Baseplate", "SpawnLocation", "Camera", "Terrain", "Workspace", "Lighting",
           "ReplicatedStorage", "ServerStorage", "ServerScriptService", "StarterGui",
           "StarterPack", "StarterPlayer", "StarterPlayerScripts", "StarterCharacterScripts",
           "SoundService", "Players", "Chat", "Part", "Model", "Folder", "Script",
           "LocalScript", "ModuleScript"}
LUA_KW = set("""and break do else elseif end false for function if in local nil not or
repeat return then true until while continue self game workspace script print wait task
Instance Vector3 CFrame Color3 UDim2 Enum math string table pairs ipairs require""".split())
K_RAW, K_SKEL = 5, 8
FP_VERSION = 2  # 분석 방식이 바뀌면 올린다. 다른 방식으로 저장한 원작과 비교하면 점수가 틀어진다
# rbxthumb은 에셋 썸네일만 센다. 프로필 사진(AvatarHeadShot 등)의 id는 에셋이 아니라 사용자 번호다
ASSET_RE = re.compile(r"""rbxthumb://(?=[^\s"'<>]*\btype=Asset\b)[^\s"'<>]*?\bid=(\d{5,})"""
                      r"""|rbxthumb://[^\s"'<>]*"""
                      r"""|(?:rbxassetid://|[?&]id=)(\d{5,})""")


def is_default_named(cls, name):
    """Studio가 붙인 기본 이름 그대로인 오브젝트인지. 서비스(TextChatService 등)와
    새 템플릿의 Sky, Atmosphere, Bloom(BloomEffect) 같은 요소는 어느 게임에나 똑같이 있어
    복제의 근거가 되지 못한다."""
    return name == cls or cls == f"{name}Effect"


def is_template_asset(cls, name, parent_name, is_place=True):
    """새 템플릿이 넣어 둔 에셋(기본 하늘, 바닥 무늬, 스폰 표시)이나 서비스의 값인지.
    Sound, Decal, MeshPart는 이름을 안 바꾸고 쓰는 일이 흔하므로 기본 이름이라는 이유만으로 빼지 않는다"""
    if not is_default_named(cls, name):
        return False
    return ((is_place and not parent_name) or cls == "Sky"
            or (cls in ("Texture", "Decal") and parent_name in ("Baseplate", "SpawnLocation")))


def find_assets(props):
    return {a or b for t in props.itertext() for a, b in ASSET_RE.findall(t) if a or b}


TOKEN_RE = re.compile(r"[A-Za-z_]\w*|==|~=|<=|>=|\.\.\.?|[^\s\w]")


# 주석과 문자열은 앞에서부터 한 번에 읽는다. 주석을 먼저 지우면 "-- 시작" 같은 문자열의 따옴표가
# 깨져 그 뒤 코드가 통째로 문자열로 묻힌다. 닫히지 않은 긴 괄호는 파일 끝까지로 본다
_SKIP_RE = re.compile(r"""(?P<comment>--\[(?P<c>=*)\[.*?(?:\](?P=c)\]|\Z)|--[^\n]*)"""
                      r"""|\[(?P<s>=*)\[.*?(?:\](?P=s)\]|\Z)"""
                      r"""|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?|`(?:\\.|[^`\\])*`?""", re.S)


def strip_comments(src):
    """문자열은 그대로 두고 주석만 지운다. 여러 줄 주석 자리에는 줄바꿈을 남긴다"""
    return _SKIP_RE.sub(lambda m: m[0] if not m["comment"] else "\n" if "\n" in m[0] else " ", src)


def normalize(src):
    src = _SKIP_RE.sub(lambda m: " " if m["comment"] else " S ", src)
    src = re.sub(r"\b\d+(?:\.\d+)?\b", " N ", src)
    raw = TOKEN_RE.findall(src)
    skel = ["I" if (t[0].isalpha() or t[0] == "_") and t not in LUA_KW and t not in ("S", "N") else t
            for t in raw]
    return raw, skel


def shingles(tokens, k):
    if len(tokens) < k:
        return set()
    return {int(hashlib.md5(" ".join(tokens[i:i + k]).encode()).hexdigest()[:12], 16)
            for i in range(len(tokens) - k + 1)}


def fingerprint(path):
    p = Path(path)
    with open(p, "rb") as f:
        head = f.read(16)
    if head.startswith(b"<roblox!"):
        raise ValueError("바이너리 .rbxl / .rbxm 파일입니다.\n"
                         "Roblox Studio에서 File > Save to File As... 로 들어가\n"
                         "형식을 'Roblox XML Place (*.rbxlx)'로 저장한 뒤 다시 시도하세요.")
    text = p.read_text(encoding="utf-8", errors="ignore")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ValueError(f"파일을 읽을 수 없습니다 (XML 형식이 아님): {e}")

    scripts, paths, texts, assets = [], set(), [], set()
    # 게임 파일의 맨 위는 서비스지만, 모델 파일(.rbxmx)의 맨 위는 실제 오브젝트다
    is_place = any(it.get("class") == "Workspace" for it in root.findall("Item"))
    stack = [(it, "", "") for it in root.findall("Item")]
    while stack:
        it, parent, parent_name = stack.pop()
        cls = it.get("class", "")
        props = it.find("Properties")
        name, source = cls, ""
        if props is not None:
            for el in props:
                if el.get("name") == "Name":
                    name = el.text or cls
                elif el.get("name") == "Source":
                    source = el.text or ""
                elif el.get("name") == "Text" and el.text and len(texts) < 60:
                    texts.append(el.text.strip())
        cur = f"{parent}/{cls}:{name}"
        template = is_default_named(cls, name) and cls not in SCRIPT_CLASSES
        if name not in TRIVIAL and not template:
            paths.add(cur)
        if props is not None and not is_template_asset(cls, name, parent_name, is_place):
            assets |= find_assets(props)
        if cls in SCRIPT_CLASSES and source.strip():
            raw, skel = normalize(source)
            scripts.append({"path": cur, "raw": sorted(shingles(raw, K_RAW)),
                            "skel": sorted(shingles(skel, K_SKEL)), "source": source})
        stack.extend((c, cur, name) for c in it.findall("Item"))

    return {"version": FP_VERSION, "file": p.name, "scripts": scripts, "structure": sorted(paths), "assets": sorted(assets),
            "texts": list(dict.fromkeys(t for t in texts if t))}
