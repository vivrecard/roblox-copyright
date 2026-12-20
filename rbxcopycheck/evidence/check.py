"""대상 하나(파일 또는 공개 게임)를 모든 원작과 대조한다."""

from ..ai.client import ai_ready
from ..ai.estimate import split_estimate
from ..ai.prompts import ai_cross_check, ai_meta_check
from ..engine.compare import compare
from ..similarity.meta import meta_score, orig_profile, same_creator, same_game, target_profile
from .facts import file_facts, pub_facts
from .strength import MID_FILE


def check_target(t, db, cfg=None, ai_min=0.0, img_min=0.3):
    """파일(fingerprint) 또는 공개 게임(rec) 하나를 모든 원작과 대조하고 '사실' 근거를 함께 만든다"""
    is_file = "scripts" in t
    tp = target_profile(t)
    rows, skipped = [], []
    for n, o in db.items():
        if same_game(t, o):
            skipped.append(f"{n} (동일 게임)")
        elif same_creator(t, o):
            skipped.append(f"{n} (같은 제작자 - 후속작, 자기 작품 제외)")
        elif is_file and "scripts" in o:
            res = compare(t, o)
            rows.append({"orig": n, "score": res["score"], "mode": "코드, 구조, 에셋", "res": res})
        else:
            ms = meta_score(tp, orig_profile(n, o))
            rows.append({"orig": n, "score": ms["score"], "mode": "공개 정보(이름, 설명)", "res": ms})
    # 코드 점수와 이름 점수는 뜻이 달라 크기만으로 줄을 세울 수 없다. 코드가 의심 수준으로 겹치면
    # 그 원작이 먼저다. 아니면 파일 이름이 비슷한 공개 원작에 밀려 코드 근거가 화면에서 사라진다
    rows.sort(key=lambda r: (not (r["mode"].startswith("코드") and r["score"] >= MID_FILE), -r["score"]))
    out = {"rows": rows, "skipped": skipped, "ai": None, "ai_est": None, "facts": None, "facts_orig": None}
    if rows:
        o = db[rows[0]["orig"]]
        if is_file and "scripts" in o:
            out["facts"] = file_facts(t, o)
        elif is_file:
            # 이름이 비슷한 공개 원작이 대표여도, 파일 원작과 똑같은 요소는 점수가 낮다고 숨기지 않는다
            best = next((r["orig"] for r in rows if "scripts" in db[r["orig"]]), None)
            facts = file_facts(t, db[best]) if best else {}
            if any(facts.values()):
                out["facts"], out["facts_orig"] = facts, best
        elif not is_file:
            out["facts"] = pub_facts(t, o, with_image=(img_min is not None and rows[0]["score"] >= img_min))
    if cfg and rows and max(r["score"] for r in rows) >= ai_min:
        ok, why = ai_ready(cfg)
        if not ok:
            out["ai"] = why
        else:
            if is_file:
                results = [(r["res"], r["orig"]) for r in rows if r["mode"].startswith("코드")]
                webs = {r["orig"]: db[r["orig"]] for r in rows if not r["mode"].startswith("코드")}
                text = ai_cross_check(cfg, t, results, webs)
            else:
                text = ai_meta_check(cfg, t, rows, db)
            est, text = split_estimate(text)
            if est is not None:
                out["ai_est"] = est
            out["ai"] = text
    return out
