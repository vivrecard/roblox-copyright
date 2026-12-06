"""제보 초안 생성. 프로그램은 어디에도 자동 제출하지 않는다."""
from ..evidence.checklist import CHECKLIST_EN
from ..similarity.meta import orig_profile


ROBLOX_COPYRIGHT_MAIL = "copyright_agent@roblox.com"
ROBLOX_IP_PLATFORM = "https://create.roblox.com/docs/production/publishing/rights-manager"
ROBLOX_DMCA_DOC = "https://create.roblox.com/docs/production/publishing/dmca-guidelines"
REPORT_MIN_SCORE = 0.30


def _evidence(item):
    top = item["rows"][0]
    d = top["res"]
    ev = f"name similarity {d['name']:.0%}"
    if d.get("desc") is not None:
        ev += f", description similarity {d['desc']:.0%}"
    if item.get("ai_est") is not None:
        ev += f"; AI-assisted estimate {item['ai_est']}% (unverified)"
    return ev


def _facts_text(item):
    f, L = item.get("facts") or {}, []
    for p in f.get("phrases", []):
        L.append(f'   - Identical phrase in the descriptions: "{p[:100]}"')
    if f.get("image"):
        L.append(f"   - Icon image visual similarity: {f['image']['score']:.0%} (heuristic)")
    pe = item.get("play_evidence") or {}
    for m in pe.get("marks", [])[:5]:
        L.append(f"   - Matching moment in gameplay videos: original {m['orig_url']} vs suspect {m['target_url']}"
                 + (f" ({m['note'][:80]})" if m.get("note") else ""))
    if pe.get("checked_idx"):
        L.append("   - Matching elements I verified by watching both games: " + "; ".join(CHECKLIST_EN[i] for i in pe["checked_idx"]))
    if pe.get("note"):
        L.append(f"   - Reporter note: {pe['note'][:200]}")
    return ("   Observed facts:\n" + "\n".join(L)) if L else ""


def build_report(role, item):
    t, top, orig = item["target"], item["rows"][0], item["orig"]
    o_name, _ = orig_profile(top["orig"], orig)
    o_url = orig.get("url") or "[URL of the original work]"
    owner = orig.get("creator") or "[OWNER NAME]"
    t_name, t_url = t.get("name", ""), t.get("url") or "[URL]"
    t_creator = t.get("creator") or "[creator name shown on the page]"
    ev = _evidence(item)
    fx = _facts_text(item)
    if role == "owner":
        return f"""To: {ROBLOX_COPYRIGHT_MAIL}
Subject: Copyright infringement notice - Roblox experience "{t_name}"

1. Copyrighted work
   "{o_name}" - {o_url}
   Owner: {owner}

2. Allegedly infringing material and its location
   Roblox experience "{t_name}" by {t_creator}
   {t_url}

3. Description of the infringement
   [REQUIRED - describe specifically WHICH elements (code, art, audio, level design, text) were copied
   and HOW YOU VERIFIED it by playing/inspecting both. Do not rely on the automated score.]
   Automated screening note (heuristic only, not proof): {ev}.
{fx}

4. Contact information
   [Full legal name]
   [Physical address]
   [Email address]

5. Good-faith statement
   I have a good faith belief that use of the material in the manner complained of is not authorized
   by the copyright owner, its agent, or the law.

6. Accuracy and authority statement
   The information in this notice is accurate, and under penalty of perjury, I am authorized to act on
   behalf of the owner of an exclusive right that is allegedly infringed.

7. Signature
   [Type your full legal name as your electronic signature]
"""
    return f"""Subject: Possible copy of your game "{o_name}" on Roblox (courtesy heads-up)

Hello,

I am a fellow developer. I am NOT the rights holder and I am not filing any legal claim. While looking at
Roblox experiences, I noticed one that may be copying your game "{o_name}", and I wanted to let you know
so you can review it and decide what to do.

Experience: "{t_name}" by {t_creator}
Link: {t_url}
Your game: {o_url}

What I observed: [Describe what you personally compared, e.g. the same mechanics, art, UI text, or names.]
An automated, name/description-based screening produced: {ev}. This is only a rough heuristic and can be
wrong, for example when titles or genre conventions are common. Please verify it yourself.
{fx}

Roblox accepts copyright notices from the rights holder or an authorized agent, so any formal report
would need to come from you. Feel free to ignore this message if it is a false alarm.

Thanks,
[Your name or handle (optional)]
"""
