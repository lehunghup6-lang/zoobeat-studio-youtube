"""Stage 2 — Automated Viral Idea Evaluator & Scorer (SEO/AEO + Shock CTR + COPPA & Anti-AI Gate).

Scores every scraped candidate idea in `state/ideas_pool.json` across 5 dimensions (0-100):
  1. Shock & Curiosity CTR Potential (25 pts) — contrast, iconic animal star power, surprise factor
  2. Audio & Visual Distinctiveness (25 pts) — distinctive real vocal calls / dramatic visual contrast
  3. SEO & AEO Search Demand (20 pts) — high-volume wildlife sound & trivia query intent
  4. Retention & Comment Bait Potential (20 pts) — quiz scoring, VS voting, camouflage spotting
  5. COPPA General-Audience & Anti-AI Safety (10 pts) — strict zero banned terms

Optionally refines top candidates with Gemini Free Tier to generate ultra-clickable Shock Titles
and 2-3 word GIANT Thumbnail Hooks. Writes ranked scores to `state/idea_evaluations.json`.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from typing import Any

import requests

from config.settings import (
    ANIMAL_CATALOG_JSON,
    COPPA_BANNED_TERMS,
    GEMINI_MODELS,
    GROWTH_INSIGHTS_PATH,
    IDEA_EVAL_JSON,
    IDEAS_POOL_JSON,
    load_gemini_keys,
    sanitize_coppa_safe,
)
from storage.store import load_used_episode_keys

# High-CTR global star animals proven to spike browse/Shorts swipe-stay rates
ICONIC_STARS = {
    "red_panda", "capybara", "african_lion", "gray_wolf", "bengal_tiger", "cheetah",
    "african_elephant", "bottlenose_dolphin", "orca", "humpback_whale", "emperor_penguin",
    "giant_panda", "snow_leopard", "fennec_fox", "quokka", "golden_retriever",
    "siberian_husky", "domestic_cat", "great_horned_owl", "hippopotamus", "octopus",
    "chameleon", "koala", "bald_eagle", "sea_otter", "kookaburra", "beluga_whale",
}


def _load_growth_boosts() -> dict[str, float]:
    if not GROWTH_INSIGHTS_PATH.exists():
        return {}
    try:
        d = json.loads(GROWTH_INSIGHTS_PATH.read_text(encoding="utf-8"))
        avgs = d.get("avg_views_by_pillar") or {}
        if not avgs:
            return {}
        mx = max(avgs.values()) or 1.0
        return {k: round((v / mx) * 6.0, 2) for k, v in avgs.items()}
    except Exception:
        return {}


def _score_idea_deterministic(
    idea: dict[str, Any],
    cat_map: dict[str, dict[str, Any]],
    pillar_boosts: dict[str, float],
) -> dict[str, Any]:
    animals = [cat_map[aid] for aid in idea.get("animal_ids", []) if aid in cat_map]
    pillar = idea.get("pillar", "sound_quiz")
    if not animals:
        return {"total_score": 0, "approved": False, "reason": "No matching catalog species"}

    # 1. Shock & Star Power (0..25)
    star_hits = sum(1 for a in animals if a["id"] in ICONIC_STARS)
    star_ratio = star_hits / max(1, len(animals))
    shock_score = 13.0 + star_ratio * 10.0
    if pillar == "showdown" and len(animals) >= 2:
        # Reward dramatic David-vs-Goliath or apex-vs-apex contrast!
        diff = abs(animals[0]["stats"]["volume"] - animals[1]["stats"]["volume"]) + abs(
            animals[0]["stats"]["speed"] - animals[1]["stats"]["speed"]
        )
        shock_score += min(4.0, diff / 30.0)
    shock_score = min(25.0, shock_score)

    # 2. Audio & Visual Distinctiveness (0..25)
    avg_vol = sum(a["stats"]["volume"] for a in animals) / len(animals)
    avg_cute = sum(a["stats"]["cuteness"] for a in animals) / len(animals)
    avg_stealth = sum(a["stats"]["stealth"] for a in animals) / len(animals)
    if pillar in ("sound_quiz", "mega_mix"):
        av_score = 13.0 + (avg_vol / 100.0) * 12.0
    elif pillar == "hidden_spot":
        av_score = 13.0 + (avg_stealth / 100.0) * 12.0
    else:
        av_score = 13.0 + (avg_cute / 100.0) * 12.0
    av_score = min(25.0, av_score)

    # 3. SEO & AEO Search Demand (0..20)
    aeo_rich = sum(1 for a in animals if len(a.get("direct_aeo_answer", "")) > 45)
    seo_score = 12.0 + (aeo_rich / len(animals)) * 8.0

    # 4. Retention & Comment Bait (0..20)
    base_ret = {"sound_quiz": 19.0, "mega_mix": 19.5, "showdown": 18.5, "hidden_spot": 18.0, "animal_beats": 17.5}.get(pillar, 17.0)
    ret_score = min(20.0, base_ret + pillar_boosts.get(pillar, 0.0) * 0.4)

    # 5. COPPA General-Audience & Anti-AI Safety (0..10)
    blob = (idea.get("draft_title", "") + " " + idea.get("shock_hook", "")).lower()
    coppa_hit = any(bad in blob for bad in COPPA_BANNED_TERMS)
    safety_score = 0.0 if coppa_hit else 10.0

    total = round(shock_score + av_score + seo_score + ret_score + safety_score, 1)
    if idea.get("version") == 4 and idea.get("source") == "weekly_outlier_radar_v2" and not coppa_hit:
        total = min(99.0, round(total + 8.0, 1))
    return {
        "total_score": total,
        "breakdown": {
            "shock_ctr": round(shock_score, 1),
            "audio_visual": round(av_score, 1),
            "seo_aeo": round(seo_score, 1),
            "retention": round(ret_score, 1),
            "safety": round(safety_score, 1),
        },
        "approved": (not coppa_hit) and total >= 78.0,
    }


def _gemini_polish_batch(ideas: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """Polish top candidate titles & 2-3 word GIANT SHOCK thumbnail hooks in 1 compact Gemini call."""
    keys = load_gemini_keys()
    if not keys or not ideas:
        return {}
    brief_list = [
        {
            "key": it["episode_key"],
            "format": it["format"],
            "pillar": it["pillar"],
            "animals": it["animal_names"][:4],
            "draft": it["draft_title"],
        }
        for it in ideas[:10]
    ]
    prompt = (
        "You are a viral MrBeast-level YouTube Shorts & Wildlife Thumbnail Strategist for 'ZooBeat Studio' "
        "(Global English, General Audience family-friendly — STRICTLY NEVER use words: kids, baby, toddler, preschool, nursery). "
        "For each item below, craft:\n"
        "  - `title`: hyper-clickable SEO+AEO YouTube title (<= 66 chars; end with '#Shorts' ONLY if format=='short')\n"
        "  - `thumb_hook`: 2 to 3 ULTRA-SIMPLE Grade-3 English shock words for giant mobile thumbnail text (ALL-CAPS, <= 14 chars, understood in 0.2s — e.g. '99% FAIL!', 'REAL VOICE?!', 'WAIT FOR #3!', 'WHO WINS?!', '99% MISS IT!', 'NO WAY!!', 'IMPOSSIBLE!'). NEVER use fancy words like MIMIC, ODYSSEY, SYMPHONY, TRIVIA.\n"
        "Return strict JSON mapping each `key` to `{title, thumb_hook}`.\n"
        f"Items: {json.dumps(brief_list)}"
    )
    for _, api_key in keys[:3]:
        for model in GEMINI_MODELS[:2]:
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"},
                    },
                    timeout=25,
                )
                if r.status_code != 200:
                    continue
                raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                raw = re.sub(r"^```json\s*|\s*```$", "", raw.strip())
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
    return {}


def evaluate_all_ideas(polish_top: int = 10) -> list[dict[str, Any]]:
    if not IDEAS_POOL_JSON.exists():
        from scripts.scrape_ideas import generate_candidate_ideas
        generate_candidate_ideas()

    pool: list[dict[str, Any]] = json.loads(IDEAS_POOL_JSON.read_text(encoding="utf-8-sig"))
    catalog: list[dict[str, Any]] = json.loads(ANIMAL_CATALOG_JSON.read_text(encoding="utf-8-sig"))
    cat_map = {a["id"]: a for a in catalog}
    used_keys = load_used_episode_keys()
    boosts = _load_growth_boosts()

    evaluated: list[dict[str, Any]] = []
    for idea in pool:
        if idea.get("episode_key") in used_keys:
            continue
        ev = _score_idea_deterministic(idea, cat_map, boosts)
        rec = {
            **idea,
            "viral_score": ev["total_score"],
            "score_breakdown": ev.get("breakdown", {}),
            "approved": ev["approved"],
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
        }
        evaluated.append(rec)

    evaluated.sort(key=lambda x: x["viral_score"], reverse=True)

    # Polish highest-scoring ideas with Gemini if not already polished by Outlier Radar v2
    to_polish = [
        x for x in evaluated
        if x["approved"] and not (x.get("polished_title") and x.get("shock_hook"))
    ][:polish_top]
    polished_map = _gemini_polish_batch(to_polish)
    for rec in evaluated:
        p = polished_map.get(rec["episode_key"])
        if isinstance(p, dict):
            t = sanitize_coppa_safe(str(p.get("title", ""))).strip()
            h = sanitize_coppa_safe(str(p.get("thumb_hook", ""))).strip().upper()
            if 18 <= len(t) <= 80:
                if rec["format"] == "short" and "#shorts" not in t.lower():
                    t = f"{t[:60].strip()} #Shorts"
                elif rec["format"] == "long":
                    t = re.sub(r"#shorts\b", "", t, flags=re.IGNORECASE).strip()
                rec["polished_title"] = t
            if 4 <= len(h) <= 18:
                rec["shock_hook"] = h

    IDEA_EVAL_JSON.write_text(json.dumps(evaluated, ensure_ascii=False, indent=2), encoding="utf-8")
    approved_cnt = sum(1 for x in evaluated if x["approved"])
    print(f"[02_eval] Evaluated {len(evaluated)} ideas | Approved (>=78): {approved_cnt} | Top score: {evaluated[0]['viral_score'] if evaluated else 0}", flush=True)
    return evaluated


def pop_best_evaluated_idea(fmt: str, pillar: str) -> dict[str, Any] | None:
    """Return the highest-scoring unused approved idea matching (fmt, pillar), auto-scraping if needed."""
    used = load_used_episode_keys()
    if not IDEA_EVAL_JSON.exists():
        evaluate_all_ideas()
    items: list[dict[str, Any]] = json.loads(IDEA_EVAL_JSON.read_text(encoding="utf-8-sig"))
    matches = [
        it for it in items
        if it.get("approved")
        and it.get("format") == fmt
        and it.get("pillar") == pillar
        and it.get("episode_key") not in used
    ]
    if not matches:
        from scripts.scrape_ideas import generate_candidate_ideas, scrape_new_species
        try:
            scrape_new_species(max_add=3)
        except Exception:
            pass
        generate_candidate_ideas(count_per_pillar=6)
        items = evaluate_all_ideas(polish_top=8)
        matches = [
            it for it in items
            if it.get("approved")
            and it.get("format") == fmt
            and it.get("pillar") == pillar
            and it.get("episode_key") not in used
        ]
    matches.sort(key=lambda x: (1 if x.get("version") == 4 else 0, float(x.get("viral_score", 0))), reverse=True)
    return matches[0] if matches else None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--polish-top", type=int, default=10)
    args = ap.parse_args()
    evaluate_all_ideas(polish_top=args.polish_top)
