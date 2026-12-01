"""Script 01 — Episode Planner & SEO/AEO Metadata Engine (Anti-AI-Slop + COPPA-Safe General Audience).

Selects fresh, never-duplicated animal combinations from `data/animal_catalog.json`,
builds high-retention scene storyboards for all 4 Shorts pillars + 16:9 Full Episodes,
and polishes Titles, Hooks, and SEO/AEO Descriptions (Direct Answer + Key Facts + FAQ + Chapters)
using the dedicated Gemini Free Tier pool (with rock-solid deterministic fallback).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from config.settings import (
    ANIMAL_CATALOG_JSON,
    CHANNEL_HANDLE,
    CHANNEL_NAME,
    DAILY_LONG_SLOT,
    DAILY_SHORT_SLOTS,
    GEMINI_MODELS,
    JOBS_DIR,
    PILLAR_BADGES,
    PILLAR_PLAYLISTS,
    VISUAL_THEMES,
    load_gemini_keys,
    sanitize_coppa_safe,
)
from storage.store import (
    get_recent_uploaded_long_url,
    load_recent_animal_ids,
    load_used_episode_keys,
    make_episode_key,
    record_episode,
)

EPISODE_THEMES = (
    "Wild Speedsters",
    "Ocean Echoes",
    "Night Voices",
    "Tiny vs Giant",
    "Arctic Legends",
    "Jungle Rhythms",
    "Master Mimics",
    "Hidden Ninjas",
    "Desert Daredevils",
    "Sky Acrobats",
    "Forest Tricksters",
    "Loudest Voices",
    "Cute vs Fierce",
    "Midnight Singers",
    "Rainforest Stars",
    "Savanna Showstoppers",
)

PILLAR_THUMB_BAITS = {
    "sound_quiz": [
        ("99% FAIL!", "GUESS ALL 3 ANIMALS!"),
        ("REAL VOICE?!", "WAIT FOR ANIMAL #3!"),
        ("WAIT FOR #3!", "ONLY 1% SCORE 3/3!"),
        ("NO WAY!!", "CAN YOU GUESS THIS SOUND?"),
    ],
    "animal_beats": [
        ("WAIT FOR IT!", "INSANE ANIMAL BEAT!"),
        ("VOLUME UP!", "WILD ANIMAL BEAT DROP!"),
        ("IMPOSSIBLE!", "TRY NOT TO GROOVE!"),
        ("NO WAY!!", "THIS ANIMAL HIT THE BEAT!"),
    ],
    "showdown": [
        ("WHO WINS?!", "{A} VS {B}!"),
        ("99% PICK WRONG!", "{A} OR {B}?"),
        ("NO WAY!!", "{A} VS {B} FIGHT!"),
    ],
    "hidden_spot": [
        ("99% MISS IT!", "SPOT IT IN 3 SECONDS!"),
        ("FIND IT!!", "CAN YOUR EYES SPOT ALL 3?"),
        ("IMPOSSIBLE!", "WHERE IS THE ANIMAL?!"),
    ],
    "mega_mix": [
        ("99% FAIL!", "{N} REAL ANIMAL SOUNDS!"),
        ("IMPOSSIBLE!", "CAN YOU SCORE {N}/{N}?"),
        ("WAIT FOR #12!", "GUESS ALL {N} REAL VOICES!"),
    ],
}

AI_CLICHE_BANLIST = (
    "delve", "tapestry", "unravel", "testament", "embark on a journey",
    "in the realm of", "let's dive in", "buckle up", "picture this",
    "in conclusion", "fascinating world of", "mind-blowing journey",
    "did you know that", "ever wondered why", "in this video we will",
)


def _strip_ai_cliches(text: str) -> str:
    out = sanitize_coppa_safe(text or "")
    for phrase in AI_CLICHE_BANLIST:
        out = re.sub(re.escape(phrase), "", out, flags=re.IGNORECASE)
    # Preserve line breaks (\n) for crisp YouTube descriptions & 00:00 Chapters!
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def load_catalog() -> list[dict[str, Any]]:
    return json.loads(ANIMAL_CATALOG_JSON.read_text(encoding="utf-8"))


def _call_gemini_json(prompt: str, timeout: int = 24) -> dict[str, Any] | None:
    keys = load_gemini_keys()
    if not keys:
        return None
    for _, api_key in keys:
        for model in GEMINI_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            try:
                r = requests.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.75, "responseMimeType": "application/json"},
                    },
                    timeout=timeout,
                )
                if r.status_code != 200:
                    continue
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                txt = re.sub(r"^```json\s*|\s*```$", "", txt.strip())
                data = json.loads(txt)
                if isinstance(data, dict):
                    return data
            except Exception:
                continue
    return None


VOCAL_STARS = {
    "african_lion", "gray_wolf", "bottlenose_dolphin", "african_elephant", "emperor_penguin",
    "great_horned_owl", "bengal_tiger", "humpback_whale", "scarlet_macaw", "kookaburra",
    "spotted_hyena", "domestic_cat", "siberian_husky", "tree_frog", "bald_eagle", "orca",
    "american_flamingo", "hippopotamus", "peacock", "grizzly_bear", "harbor_seal",
    "beluga_whale", "golden_retriever", "toucan", "ring_tailed_lemur", "african_grey_parrot",
}


def _pick_unique_animals(
    catalog: list[dict[str, Any]],
    fmt: str,
    pillar: str,
    count: int,
    used_keys: set[str],
    seed_hint: int,
) -> tuple[list[dict[str, Any]], str]:
    rng = random.Random(seed_hint)
    # Sound Quiz & Mega Sound Challenge prioritize iconic vocal animals with crystal-clear real recordings!
    if pillar in ("sound_quiz", "mega_mix"):
        pool = [
            a for a in catalog
            if a["id"] in VOCAL_STARS or a.get("has_real_sound") or (a.get("stats") or {}).get("volume", 0) >= 65
        ]
    else:
        pool = catalog
    if len(pool) < count:
        pool = catalog
    recent_ids = load_recent_animal_ids(fmt=fmt, last_n=6)
    fresh_pool = [a for a in pool if a["id"] not in recent_ids]
    active_pool = fresh_pool if len(fresh_pool) >= count else pool
    for attempt in range(80):
        sample = rng.sample(active_pool, k=min(count, len(active_pool)))
        ids = [a["id"] for a in sample]
        # Order-invariant key for showdowns so A vs B isn't duplicated as B vs A
        key_ids = sorted(ids) if pillar == "showdown" else ids
        ek = make_episode_key(fmt, pillar, key_ids)
        if ek not in used_keys:
            return sample, ek
    sample = rng.sample(active_pool, k=min(count, len(active_pool)))
    ek = make_episode_key(fmt, pillar, [a["id"] for a in sample], variant=datetime.now(timezone.utc).strftime("%Y%m%d%H%M"))
    return sample, ek


SHOCK_VOICE_STARS = {
    "cheetah", "bald_eagle", "koala", "giant_panda", "toucan", "humpback_whale",
    "kookaburra", "beluga_whale", "hippopotamus", "spotted_hyena", "red_panda",
}


def _reorder_boss_last(animals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Place a SHOCK_VOICE_STARS animal at the final Boss Round whenever available."""
    out = list(animals)
    for i in range(len(out) - 1, -1, -1):
        if out[i]["id"] in SHOCK_VOICE_STARS:
            boss = out.pop(i)
            out.append(boss)
            return out
    return out


def _make_abc_choices(
    target: dict[str, Any],
    catalog: list[dict[str, Any]],
    seed_str: str,
) -> tuple[list[dict[str, str]], str]:
    """Build 3 deterministic A/B/C Game Show options (1 correct + 2 distractors) and return (choices, correct_letter)."""
    rng = random.Random(hashlib.md5(seed_str.encode("utf-8")).hexdigest())
    pool = [a for a in catalog if a["id"] != target["id"]]
    distractors = rng.sample(pool, k=min(2, len(pool)))
    items = [target] + distractors
    rng.shuffle(items)
    letters = ("A", "B", "C")
    choices: list[dict[str, str]] = []
    correct_letter = "A"
    for ltr, item in zip(letters, items):
        if item["id"] == target["id"]:
            correct_letter = ltr
        choices.append({"letter": ltr, "animal_id": item["id"], "name": item["name"]})
    return choices, correct_letter


def _build_short_plan(pillar: str, animals: list[dict[str, Any]], catalog: list[dict[str, Any]]) -> dict[str, Any]:
    """Create tight, high-retention 32-45s Short storyboard driven by real animal videos/sounds + A/B/C Game Show."""
    scenes: list[dict[str, Any]] = []
    if pillar == "sound_quiz":
        ordered = _reorder_boss_last(animals)
        a1, a2, a3 = ordered[0], ordered[1], ordered[2]
        scenes.append({
            "id": "hook",
            "visual_mode": "animal_beats",
            "animal_id": a1["id"],
            "animal_name": "3 REAL SOUNDS",
            "sound_label": "ONLY 1% SCORE 3/3!",
            "badge": "SOUND QUIZ",
            "round_label": "3 ROUNDS",
            "top_prompt": "GUESS THE REAL ANIMAL!",
            "narration": "Can you guess all three real animal sounds? Pick A, B, or C—Round one, listen!",
            "caption_text": "Pick A, B, or C for 3 real animal sounds!",
            "motion": "zoom_in",
            "sfx": "whoosh",
        })
        for idx, an in enumerate((a1, a2, a3), start=1):
            choices, corr_ltr = _make_abc_choices(an, catalog, f"short_{a1['id']}_{an['id']}_{idx}")
            scenes.append({
                "id": f"r{idx}_guess",
                "visual_mode": "quiz_guess",
                "animal_id": an["id"],
                "choices": choices,
                "correct_letter": corr_ltr,
                "badge": "BOSS ROUND!" if idx == 3 else "A • B • C?",
                "round_label": f"ROUND {idx} / 3",
                "top_prompt": "BOSS SOUND — 99% PICK WRONG!" if idx == 3 else f"ROUND {idx}: A, B, OR C?",
                "clue": an["clue"],
                "bait_banner": "FINAL BOSS! COMMENT A, B OR C!" if idx == 3 else ("DOUBLE-TAP IF YOU KNOW IT!" if idx == 2 else ""),
                "play_animal_sound": True,
                "countdown_sec": 3.5,
                "narration": "Final boss round—almost everyone picks wrong!" if idx == 3 else f"Round {idx}—is it A, B, or C?",
                "caption_text": "Boss Round 3: A, B, or C?!" if idx == 3 else f"Round {idx}: Is it A, B, or C?",
                "sfx": "drum_roll" if idx == 3 else "tick",
            })
            scenes.append({
                "id": f"r{idx}_reveal",
                "visual_mode": "quiz_reveal",
                "animal_id": an["id"],
                "animal_name": an["name"],
                "correct_letter": corr_ltr,
                "sound_label": f"{an['sound_word'].upper()} • {an['habitat'].upper()}",
                "badge": "BOOM! ANSWER!",
                "round_label": f"ROUND {idx} / 3",
                "top_prompt": f"ANSWER {corr_ltr}: {an['name'].upper()}!",
                "bait_banner": "GOT IT? TAP LIKE TO LOCK YOUR POINT!" if idx == 1 else "",
                "narration": (
                    f"Answer {corr_ltr}—it's the {an['name']}! {an['direct_aeo_answer']}"
                    + (" Got it right? Tap like right now to lock your point!" if idx == 1 else "")
                ),
                "caption_text": f"Answer {corr_ltr}: {an['name']}! {an['direct_aeo_answer']}",
                "motion": "zoom_out" if idx % 2 else "zoom_in",
                "sfx": "cheer_applause" if idx == 3 else ("pop_combo" if idx == 1 else "reveal_ding"),
            })
        scenes.append({
            "id": "outro",
            "visual_mode": "animal_beats",
            "animal_id": a3["id"],
            "animal_name": "DROP YOUR SCORE!",
            "sound_label": "0/3 • 1/3 • 2/3 • 3/3 BELOW!",
            "badge": "ZOOBEAT",
            "round_label": "COMMENT NOW",
            "top_prompt": "HOW MANY DID YOU GET?",
            "bait_banner": "COMMENT YOUR SCORE + FAVORITE ANIMAL!",
            "narration": "Comment your score out of three plus your favorite animal right now—and subscribe for tomorrow's challenge!",
            "caption_text": "Comment 0–3 + your favorite animal!",
            "motion": "beat_bounce",
            "sfx": "fanfare",
        })
        base_title = f"99% Fail This Real Animal Sound Test! ({a1['name']}?) #Shorts"
        bait_pair = PILLAR_THUMB_BAITS["sound_quiz"][sum(ord(c) for c in a1["id"]) % len(PILLAR_THUMB_BAITS["sound_quiz"])]
        cover_headline, cover_badge = bait_pair

    elif pillar == "animal_beats":
        # 4 animals grooving to an infectious original rhythm + surprising sound/fact payoff (~28-35s)
        scenes.append({
            "id": "hook",
            "visual_mode": "animal_beats",
            "animal_id": animals[0]["id"],
            "animal_name": animals[0]["name"],
            "sound_label": "WAIT FOR THE BEAT DROP!",
            "badge": "ANIMAL BEATS",
            "round_label": "VOLUME UP",
            "top_prompt": "WILD ANIMALS ON THE BEAT!",
            "narration": "Turn the sound up—four wild legends hitting the beat right now!",
            "caption_text": "Turn the sound up for the beat drop!",
            "motion": "beat_bounce",
            "sfx": "whoosh",
        })
        motions = ("beat_bounce", "pan_right", "zoom_in", "pan_left")
        for idx, an in enumerate(animals[:4], start=1):
            scenes.append({
                "id": f"beat_{idx}",
                "visual_mode": "animal_beats",
                "animal_id": an["id"],
                "animal_name": an["name"],
                "sound_label": f"{an['sound_word'].upper()} • {an['top_speed_label'].upper()}",
                "badge": "ANIMAL BEATS",
                "round_label": f"TRACK {idx} / 4",
                "top_prompt": f"#{idx} {an['name'].upper()}",
                "play_animal_sound": idx in (1, 3),
                "narration": f"Number {idx}, the {an['name']}! {an['fun_fact']}",
                "caption_text": f"#{idx} {an['name']}: {an['fun_fact']}",
                "motion": motions[(idx - 1) % len(motions)],
                "sfx": "pop",
            })
        scenes.append({
            "id": "outro",
            "visual_mode": "animal_beats",
            "animal_id": animals[0]["id"],
            "animal_name": "PICK YOUR FAVORITE!",
            "sound_label": "COMMENT 1, 2, 3 OR 4!",
            "badge": "ZOOBEAT",
            "round_label": "VOTE NOW",
            "top_prompt": "WHO HAD THE BEST VIBE?",
            "narration": "Which animal had the best vibe? Drop number one to four in the comments!",
            "caption_text": "Who had the best vibe? Vote 1–4!",
            "motion": "beat_bounce",
            "sfx": "fanfare",
        })
        base_title = f"{animals[0]['name']} & {animals[1]['name']} Hit The Beat! Wild Animal Remix #Shorts"
        bait_pair = PILLAR_THUMB_BAITS["animal_beats"][sum(ord(c) for c in animals[0]["id"]) % len(PILLAR_THUMB_BAITS["animal_beats"])]
        cover_headline, cover_badge = bait_pair

    elif pillar == "showdown":
        a, b = animals[0], animals[1]
        metrics = [
            ("Speed", a["stats"]["speed"], b["stats"]["speed"]),
            ("Volume", a["stats"]["volume"], b["stats"]["volume"]),
            ("Stealth", a["stats"]["stealth"], b["stats"]["stealth"]),
            ("IQ", a["stats"]["iq"], b["stats"]["iq"]),
            ("Cuteness", a["stats"]["cuteness"], b["stats"]["cuteness"]),
        ]
        # Pick 3 most dramatic contrasting metrics
        metrics.sort(key=lambda x: abs(x[1] - x[2]), reverse=True)
        top3 = metrics[:3]
        score_a = sum(1 for _, va, vb in top3 if va >= vb)
        score_b = 3 - score_a
        winner = a if score_a >= score_b else b

        scenes.append({
            "id": "intro_vs",
            "visual_mode": "showdown",
            "animal_id": a["id"],
            "animal_b_id": b["id"],
            "name_a": a["name"],
            "name_b": b["name"],
            "badge": "ANIMAL VS",
            "round_label": "PICK ONE!",
            "top_prompt": f"{a['name'].upper()} VS {b['name'].upper()}",
            "bait_banner": "LOCK YOUR PICK BEFORE ROUND 1!",
            "narration": f"Pick your fighter right now! {a['name']} versus {b['name']}—who wins this wild three-round showdown?",
            "caption_text": f"Pick your winner! {a['name']} vs {b['name']}!",
            "stats_compare": [],
            "sfx": "vs_clash",
        })
        sfx_vs = ("boing", "laser_zap", "drum_roll")
        for idx, (m_name, va, vb) in enumerate(top3, start=1):
            round_win = a["name"] if va >= vb else b["name"]
            scenes.append({
                "id": f"stat_{idx}",
                "visual_mode": "showdown",
                "animal_id": a["id"],
                "animal_b_id": b["id"],
                "name_a": a["name"],
                "name_b": b["name"],
                "badge": f"ROUND {idx}: {m_name.upper()}",
                "round_label": f"{idx} / 3",
                "top_prompt": f"{m_name.upper()} BATTLE!",
                "bait_banner": "IS YOUR PICK STILL WINNING?" if idx == 2 else "",
                "narration": f"Round {idx}, {m_name}! {round_win} takes the crown with a huge {max(va, vb)} points!",
                "caption_text": f"Round {idx} {m_name}: {round_win} leads ({max(va, vb)})!",
                "stats_compare": top3[:idx],
                "sfx": sfx_vs[(idx - 1) % len(sfx_vs)],
            })
        scenes.append({
            "id": "winner",
            "visual_mode": "quiz_reveal",
            "animal_id": winner["id"],
            "animal_name": f"{winner['name']} WINS!",
            "sound_label": f"SCORE {max(score_a, score_b)}–{min(score_a, score_b)} • {winner['top_speed_label'].upper()}",
            "badge": "CHAMPION",
            "round_label": "FINAL",
            "top_prompt": "AND THE WINNER IS...",
            "bait_banner": "COMMENT THE NEXT BATTLE!",
            "play_animal_sound": True,
            "narration": f"Boom! Final champion: the {winner['name']}! {winner['fun_fact']} Did your pick win? Comment the next dream battle below!",
            "caption_text": f"{winner['name']} wins! Comment the next VS!",
            "motion": "zoom_in",
            "sfx": "cheer_applause",
        })
        base_title = f"{a['name']} vs {b['name']}: Who Wins This Wild Showdown? #Shorts"
        short_a = a["name"].split()[-1].upper()
        short_b = b["name"].split()[-1].upper()
        raw_hl, raw_sb = PILLAR_THUMB_BAITS["showdown"][sum(ord(c) for c in a["id"]) % len(PILLAR_THUMB_BAITS["showdown"])]
        cover_headline = raw_hl
        cover_badge = raw_sb.format(A=short_a, B=short_b)

    else:  # hidden_spot
        a1, a2, a3 = animals[0], animals[1], animals[2]
        scenes.append({
            "id": "hook",
            "visual_mode": "animal_beats",
            "animal_id": a1["id"],
            "animal_name": "CAMOUFLAGE TEST",
            "sound_label": "EYES SHARP — 3 ROUNDS!",
            "badge": "SPOT IT!",
            "round_label": "VISION TEST",
            "top_prompt": "CAN YOU SPOT ALL 3?",
            "narration": "Nature's ultimate camouflage test! Can your eyes spot all three hidden animals before time runs out?",
            "caption_text": "Can your eyes spot all 3 hidden animals?",
            "motion": "zoom_in",
            "sfx": "whoosh",
        })
        for idx, an in enumerate((a1, a2, a3), start=1):
            scenes.append({
                "id": f"spot_{idx}_scan",
                "visual_mode": "spot_guess",
                "animal_id": an["id"],
                "badge": "SPOT IT!",
                "round_label": f"LEVEL {idx} / 3",
                "top_prompt": f"FIND THE HIDDEN ANIMAL!",
                "countdown_sec": 3.8,
                "narration": f"Level {idx}: {an['camouflage_clue']}",
                "caption_text": f"Level {idx}: {an['camouflage_clue']}",
                "motion": "pan_right" if idx % 2 else "pan_left",
                "sfx": "radar_ping",
            })
            scenes.append({
                "id": f"spot_{idx}_reveal",
                "visual_mode": "spot_reveal",
                "animal_id": an["id"],
                "animal_name": an["name"],
                "sound_label": f"STEALTH {an['stats']['stealth']}/100 • {an['habitat'].upper()}",
                "badge": "SPOTTED!",
                "round_label": f"LEVEL {idx} / 3",
                "top_prompt": f"THERE IT IS — {an['name'].upper()}!",
                "narration": f"Spotted! That's the {an['name']}—stealth rating {an['stats']['stealth']} out of 100!",
                "caption_text": f"Spotted: {an['name']} (Stealth {an['stats']['stealth']}/100)!",
                "motion": "zoom_in",
                "sfx": "reveal_ding",
            })
        scenes.append({
            "id": "outro",
            "visual_mode": "animal_beats",
            "animal_id": a3["id"],
            "animal_name": "WHAT'S YOUR SCORE?",
            "sound_label": "COMMENT 1/3, 2/3 OR 3/3!",
            "badge": "ZOOBEAT",
            "round_label": "COMMENT NOW",
            "top_prompt": "DID YOU PASS ALL 3?",
            "narration": "Drop your score in the comments and subscribe for tomorrow's camouflage test!",
            "caption_text": "Comment your score 0–3 & Subscribe!",
            "motion": "beat_bounce",
            "sfx": "fanfare",
        })
        base_title = f"Spot The Hidden Animal! ({a1['name']} Camouflage Challenge) #Shorts"
        bait_pair = PILLAR_THUMB_BAITS["hidden_spot"][sum(ord(c) for c in a1["id"]) % len(PILLAR_THUMB_BAITS["hidden_spot"])]
        cover_headline, cover_badge = bait_pair

    return {
        "base_title": base_title,
        "cover_headline": cover_headline,
        "cover_badge": cover_badge,
        "scenes": scenes,
    }


def _build_long_plan(animals: list[dict[str, Any]], episode_num: int, catalog: list[dict[str, Any]]) -> dict[str, Any]:
    """Create a 4-5 min (12-round) 16:9 Full HD Mega A/B/C Animal Sound Quiz & Wildlife Journey."""
    ordered_animals = _reorder_boss_last(animals)
    scenes: list[dict[str, Any]] = []
    n_rounds = len(ordered_animals)
    scenes.append({
        "id": "intro",
        "visual_mode": "animal_beats",
        "animal_id": ordered_animals[0]["id"],
        "animal_name": f"{n_rounds} WILD SOUNDS",
        "sound_label": "MEGA SOUND & BEAT CHALLENGE",
        "badge": "FULL EPISODE",
        "round_label": f"{n_rounds} ROUNDS",
        "panel_title": "READY TO PLAY?",
        "panel_chips": [
            ("CHALLENGE", f"{n_rounds} Real Sounds"),
            ("FORMAT", "A • B • C Quiz"),
            ("GOAL", "Score 10+ Legend!"),
        ],
        "chapter_title": "Intro & Challenge Rules",
        "narration": (
            f"Welcome to ZooBeat Studio! Today we're testing your ears with {n_rounds} authentic "
            "wildlife voices—just pick A, B, or C before the timer hits zero! Grab a friend, "
            "keep score, and let's jump straight into Round One!"
        ),
        "caption_text": f"Pick A, B, or C for all {n_rounds} real animal voices! Keep track of your score!",
        "motion": "zoom_in",
        "sfx": "fanfare",
    })

    for idx, an in enumerate(ordered_animals, start=1):
        is_boss = idx == n_rounds
        choices, corr_ltr = _make_abc_choices(an, catalog, f"long_{episode_num}_{an['id']}_{idx}")
        scenes.append({
            "id": f"round_{idx:02d}_guess",
            "visual_mode": "quiz_guess",
            "animal_id": an["id"],
            "choices": choices,
            "correct_letter": corr_ltr,
            "badge": "FINAL BOSS!" if is_boss else "A • B • C?",
            "round_label": f"ROUND {idx} / {n_rounds}",
            "clue": an["clue"],
            "bait_banner": "FINAL BOSS ROUND — 99% PICK WRONG!" if is_boss else ("BONUS SPEED ROUND!" if idx == 9 else ""),
            "play_animal_sound": True,
            "countdown_sec": 4.2,
            "panel_title": f"ROUND {idx}",
            "panel_chips": [
                ("HABITAT", an["habitat"]),
                ("HINT", an["sound_word"]),
                ("TIMER", "4 Seconds"),
            ],
            "chapter_title": f"Round {idx}: Mystery Sound ({an['habitat']})",
            "narration": (
                f"Final boss round {idx}! Almost everyone misses this surprise voice—A, B, or C?"
                if is_boss
                else f"Round {idx}. Is this real {an['habitat']} sound A, B, or C?"
            ),
            "caption_text": f"Round {idx} Clue: {an['clue']}",
            "sfx": "drum_roll" if is_boss else "tick",
        })
        scenes.append({
            "id": f"round_{idx:02d}_reveal",
            "visual_mode": "quiz_reveal",
            "animal_id": an["id"],
            "animal_name": an["name"],
            "correct_letter": corr_ltr,
            "sound_label": f"{an['sound_word'].upper()} • {an['habitat'].upper()}",
            "badge": "REVEALED!",
            "round_label": f"ROUND {idx} / {n_rounds}",
            "panel_title": an["name"],
            "panel_chips": [
                ("REAL SOUND", an["sound_word"]),
                ("TOP SPEED", an["top_speed_label"]),
                ("CUTENESS", f"{an['stats']['cuteness']} / 100"),
            ],
            "narration": f"Answer {corr_ltr}—it is the {an['name']}! {an['direct_aeo_answer']} Plus: {an['fun_fact']}",
            "caption_text": f"Answer {corr_ltr}: {an['name']} — {an['direct_aeo_answer']}",
            "motion": ("zoom_in", "pan_right", "zoom_out", "pan_left")[idx % 4],
            "sfx": "cheer_applause" if is_boss else "reveal_ding",
        })

        if idx == 6 and len(ordered_animals) >= 8:
            va, vb = ordered_animals[4], ordered_animals[5]
            scenes.append({
                "id": "halftime_vs",
                "visual_mode": "showdown",
                "animal_id": va["id"],
                "animal_b_id": vb["id"],
                "name_a": va["name"],
                "name_b": vb["name"],
                "badge": "HALFTIME SHOWDOWN",
                "round_label": "BONUS VS",
                "bait_banner": "TAP LIKE FOR YOUR FAVORITE!",
                "chapter_title": f"Bonus Showdown: {va['name']} vs {vb['name']}",
                "stats_compare": [
                    ("Speed", va["stats"]["speed"], vb["stats"]["speed"]),
                    ("Volume", va["stats"]["volume"], vb["stats"]["volume"]),
                    ("IQ", va["stats"]["iq"], vb["stats"]["iq"]),
                ],
                "winner_name": va["name"] if va["stats"]["speed"] >= vb["stats"]["speed"] else vb["name"],
                "narration": (
                    f"Halftime bonus showdown! {va['name']} versus {vb['name']}! "
                    "Tap like if you got at least four right so far, and vote for your champion—now let's dive into Round Seven!"
                ),
                "caption_text": f"Halftime Bonus: {va['name']} vs {vb['name']} — Tap LIKE & vote!",
                "sfx": "vs_clash",
            })

    scenes.append({
        "id": "outro",
        "visual_mode": "animal_beats",
        "animal_id": ordered_animals[-1]["id"],
        "animal_name": "FINAL SCORE CHECK!",
        "sound_label": f"COMMENT YOUR SCORE OUT OF {n_rounds}!",
        "badge": "ZOOBEAT STUDIO",
        "round_label": "WELL PLAYED!",
        "bait_banner": "DROP YOUR SCORE + FAVORITE ANIMAL BELOW!",
        "panel_title": "YOUR RANK",
        "panel_chips": [
            (f"{n_rounds - 1}–{n_rounds} / {n_rounds}", "WILDLIFE LEGEND"),
            ("7–10", "PRO EXPLORER"),
            ("0–6", "BEAT ROOKIE"),
        ],
        "chapter_title": "Final Score & Next Episode",
        "narration": (
            f"Awesome job completing all {n_rounds} rounds! Drop your final score in the comments below—did you hit "
            "Wildlife Legend rank? Subscribe to ZooBeat Studio for brand new animal beats and sound challenges every single day!"
        ),
        "caption_text": f"How many out of {n_rounds} did you nail? Drop your score in the comments!",
        "motion": "beat_bounce",
        "sfx": "cheer_applause",
    })

    featured_names = ", ".join(a["name"] for a in ordered_animals[:3])
    base_title = f"99% Fail This {n_rounds}-Sound REAL Animal Quiz! ({featured_names})"
    raw_hl, raw_sb = PILLAR_THUMB_BAITS["mega_mix"][episode_num % len(PILLAR_THUMB_BAITS["mega_mix"])]
    return {
        "base_title": base_title,
        "cover_headline": raw_hl,
        "cover_badge": raw_sb.format(N=n_rounds),
        "scenes": scenes,
    }


def build_seo_aeo_description(
    title: str,
    fmt: str,
    pillar: str,
    animals: list[dict[str, Any]],
    chapters: list[tuple[str, str]] | None = None,
) -> tuple[str, list[str], str]:
    """Generate rich SEO + AEO YouTube description (Direct Answer + Key Facts + FAQ + Chapters + Funnel Link)."""
    # 1. AEO Direct Answer Lead (lines 1-2 indexed directly by Google AI Overviews & YouTube Ask AI!)
    lead_facts = " ".join(a["direct_aeo_answer"] for a in animals[:2])
    a0_name = animals[0]["name"]
    a0_plural = f"{a0_name}es" if a0_name.lower().endswith(("s", "x", "ch", "sh")) else f"{a0_name}s"
    lines: list[str] = [
        f"What sounds do real {a0_plural} and wild animals actually make? {lead_facts}",
        "",
        f"Welcome to {CHANNEL_NAME} ({CHANNEL_HANDLE}) — authentic wildlife sounds, real nature photography, and original upbeat rhythm beats for animal lovers of all ages!",
        "",
    ]

    # 2. If Short -> link directly to latest Long episode to build watch-time funnel!
    if fmt == "short":
        lt, lurl = get_recent_uploaded_long_url()
        if lurl:
            lines.extend([f"🎬 Watch the Full Mega Challenge: {lt} → {lurl}", ""])

    # 3. Structured Entity & Key Facts Block (High AEO citation score!)
    lines.append("🐾 Featured Animals & Real Wildlife Facts:")
    for idx, an in enumerate(animals, start=1):
        lines.append(
            f"{idx}. {an['name']} ({an['scientific_name']}) — Sound: {an['sound_word']} | "
            f"Habitat: {an['habitat']} | Top Speed: {an['top_speed_label']}. {an['fun_fact']}"
        )
    lines.append("")

    # 4. Timestamps / Chapters (mandatory for Long-Form SEO & Google Key Moments!)
    if chapters:
        lines.append("⏱️ Episode Chapters:")
        for ts, ch_lbl in chapters:
            lines.append(f"{ts} {ch_lbl}")
        lines.append("")

    # 5. AEO Mini-FAQ Block (targets People Also Ask & voice search queries!)
    lines.append("❓ Quick Wildlife FAQ:")
    for an in animals[:3]:
        art = "an" if an["name"][0].lower() in "aeiou" else "a"
        lines.append(f"• What sound does {art} {an['name']} make? {an['direct_aeo_answer']}")
    lines.append("")

    lines.extend([
        f"🎵 Playlist: {PILLAR_PLAYLISTS.get(pillar, PILLAR_PLAYLISTS['sound_quiz'])}",
        "📸 Media & Audio Credits: Authentic CC0/CC-BY wildlife photography & natural field recordings via iNaturalist, Openverse & Wikimedia Commons. Original background music composed exclusively by ZooBeat Studio.",
        "",
        f"🔔 Subscribe to {CHANNEL_HANDLE} for 4 daily Shorts & 1 Full HD wildlife episode every day!",
    ])

    tag_hashtag_base = [
        "#ZooBeatStudio", "#AnimalSounds", "#WildlifeFacts", "#GuessTheAnimal",
        "#PetsAndAnimals", "#AnimalQuiz" if "quiz" in pillar or fmt == "long" else "#AnimalBeats",
    ]
    if fmt == "short":
        tag_hashtag_base.append("#Shorts")
    lines.append(" ".join(tag_hashtag_base))

    # Clean SEO Tags (<= 460 chars total, strictly COPPA-safe General Audience)
    raw_tags = [
        "ZooBeat Studio",
        "guess the animal sound",
        "real animal sounds",
        "animal sound quiz",
        "wildlife facts",
        "animal beats",
        "cute animals",
        "funny animals",
        "animal showdown",
        "spot the hidden animal",
        "pets and animals",
        "wildlife trivia",
    ]
    for an in animals[:6]:
        raw_tags.append(an["name"].lower())
        raw_tags.append(f"{an['name'].lower()} sound")
    # Deduplicate and cap total character budget under YouTube 500-char limit
    clean_tags: list[str] = []
    char_budget = 0
    for tg in raw_tags:
        tg_s = _strip_ai_cliches(tg).strip()
        if not tg_s or tg_s.lower() in {x.lower() for x in clean_tags}:
            continue
        if char_budget + len(tg_s) + 2 > 450:
            break
        clean_tags.append(tg_s)
        char_budget += len(tg_s) + 2

    pinned_comment = (
        f"🐾 How many did you recognize—and which animal surprised you most? "
        f"Drop your score + suggest an animal for tomorrow's episode below! 🎧"
    )
    return _strip_ai_cliches("\n".join(lines)), clean_tags, _strip_ai_cliches(pinned_comment)


def plan_episode(
    fmt: str = "short",
    pillar: str = "sound_quiz",
    slot: int = 1,
    seed: int | None = None,
) -> Path:
    catalog = load_catalog()
    used_keys = load_used_episode_keys()
    now = datetime.now(timezone.utc)
    if seed is None:
        seed = int(hashlib.md5(f"{now.strftime('%Y%m%d%H%M%S')}_{fmt}_{pillar}_{slot}".encode()).hexdigest()[:8], 16)

    if fmt == "long":
        pillar = "mega_mix"
        n_animals = 12  # Targets exact 4-5 minute (240-310s) high-retention Full Episode!
    elif pillar == "showdown":
        n_animals = 2
    elif pillar == "animal_beats":
        n_animals = 4
    else:
        n_animals = 3

    # Stage 2 Integration: Pull highest-scoring approved idea from `state/idea_evaluations.json` first!
    cat_map = {a["id"]: a for a in catalog}
    chosen_idea = None
    try:
        from scripts.evaluate_ideas import pop_best_evaluated_idea
        chosen_idea = pop_best_evaluated_idea(fmt, pillar)
    except Exception:
        chosen_idea = None

    if chosen_idea and all(aid in cat_map for aid in chosen_idea.get("animal_ids", [])):
        animals = [cat_map[aid] for aid in chosen_idea["animal_ids"][:n_animals]]
        episode_key = chosen_idea["episode_key"]
        print(f"[03_plan] Picked top Stage-2 evaluated idea (score={chosen_idea.get('viral_score')}): {chosen_idea.get('polished_title') or chosen_idea.get('draft_title')}", flush=True)
    else:
        animals, episode_key = _pick_unique_animals(catalog, fmt, pillar, n_animals, used_keys, seed)
    ep_num = len(used_keys) + 1

    if fmt == "long":
        draft = _build_long_plan(animals, ep_num, catalog)
    else:
        draft = _build_short_plan(pillar, animals, catalog)

    title = (chosen_idea.get("polished_title") if chosen_idea else None) or draft["base_title"]
    cover_headline = (chosen_idea.get("shock_hook") if chosen_idea else None) or draft["cover_headline"]
    cover_badge = draft["cover_badge"]
    ep_theme = EPISODE_THEMES[(ep_num + seed) % len(EPISODE_THEMES)]

    # Single-call Gemini Script, Fact & SEO/AEO Polish (anti-repetition across 365 days!)
    animal_briefs = [{"id": a["id"], "name": a["name"]} for a in animals[:12]]
    gem_prompt = (
        f"You are a viral YouTube script & SEO/AEO writer for '{CHANNEL_NAME}', a global English family-friendly "
        f"wildlife & music entertainment channel (General Audience — STRICTLY NEVER use words: kids, baby, toddler, preschool, nursery, children). "
        f"Episode #{ep_num} | Theme Angle: '{ep_theme}' | Format: {fmt.upper()} | Pillar: {pillar}. "
        f"Animals: {json.dumps(animal_briefs)}. Current draft title: '{title}'. "
        "Return strict JSON with keys:\n"
        "- `title`: curiosity-driven natural English title (<= 68 chars, end with '#Shorts' ONLY if format is SHORT)\n"
        "- `cover_headline`: 2-3 ULTRA-SIMPLE Grade-3 English shock/ego-bait words (ALL-CAPS, <= 14 chars) understood in 0.2s — examples ONLY like: '99% FAIL!', 'REAL VOICE?!', 'WAIT FOR #3!', 'WHO WINS?!', '99% MISS IT!', 'NO WAY!!', 'IMPOSSIBLE!'. STRICTLY FORBID fancy/abstract words like MIMIC, ODYSSEY, SYMPHONY, TRIVIA, SONIC.\n"
        "- `cover_sub_bait`: 3-5 super-clear words explaining the exact challenge (ALL-CAPS, <= 24 chars) — examples: 'GUESS ALL 3 ANIMALS!', 'LION VS SHARK FIGHT!', 'SPOT IT IN 3 SECONDS!', 'WAIT FOR THE DROP!', '12 REAL ANIMAL SOUNDS'.\n"
        "- `pinned_comment`: 1 short playful interactive question (<= 140 chars)\n"
        "- `hook_narration`: fresh energetic opening line matching the Theme Angle (<= 20 spoken words, no clichés)\n"
        "- `outro_narration`: fresh upbeat CTA asking viewers their score/favorite animal (<= 22 spoken words)\n"
        "- `animal_facts`: object mapping each animal `id` above to `{\"fresh_fact\": \"<1 surprising real wildlife fact <= 18 words>\", \"fresh_clue\": \"<1 short riddle clue <= 13 words>\"}`\n"
        "NEVER use AI clichés like delve, tapestry, buckle up, mind-blowing journey, did you know."
    )
    gem = _call_gemini_json(gem_prompt, timeout=28)
    fancy_ban = ("mimic", "odyssey", "symphony", "trivia", "sonic", "enigma", "chronicle")
    if gem:
        cand_t = _strip_ai_cliches(str(gem.get("title", ""))).strip()
        if 24 <= len(cand_t) <= 82:
            if fmt == "short" and "#shorts" not in cand_t.lower():
                cand_t = f"{cand_t[:62].strip()} #Shorts"
            elif fmt == "long":
                cand_t = re.sub(r"#shorts\b", "", cand_t, flags=re.IGNORECASE).strip()
            title = cand_t
        cand_hl = _strip_ai_cliches(str(gem.get("cover_headline", ""))).strip()
        if (
            4 <= len(cand_hl) <= 18
            and len(cand_hl.split()) <= 4
            and not any(fw in cand_hl.lower() for fw in fancy_ban)
        ):
            cover_headline = cand_hl.upper()
        cand_sb = _strip_ai_cliches(str(gem.get("cover_sub_bait", ""))).strip()
        if (
            6 <= len(cand_sb) <= 28
            and len(cand_sb.split()) <= 6
            and not any(fw in cand_sb.lower() for fw in fancy_ban)
        ):
            cover_badge = cand_sb.upper()

        hook_n = _strip_ai_cliches(str(gem.get("hook_narration", ""))).strip()
        outro_n = _strip_ai_cliches(str(gem.get("outro_narration", ""))).strip()
        af_raw = gem.get("animal_facts") if isinstance(gem.get("animal_facts"), dict) else {}
        an_map = {a["id"]: a for a in animals}

        for sc in draft["scenes"]:
            sid = sc.get("id", "")
            vm = sc.get("visual_mode", "")
            aid = sc.get("animal_id", "")
            if sid in ("hook", "intro", "intro_vs") and 20 <= len(hook_n) <= 150 and len(hook_n.split()) <= 24:
                sc["narration"] = hook_n
                sc["caption_text"] = hook_n
            elif sid == "outro" and 20 <= len(outro_n) <= 165 and len(outro_n.split()) <= 26:
                sc["narration"] = outro_n
                sc["caption_text"] = outro_n
            elif aid in af_raw and isinstance(af_raw[aid], dict) and aid in an_map:
                an_obj = an_map[aid]
                f_clue = _strip_ai_cliches(str(af_raw[aid].get("fresh_clue", ""))).strip()
                f_fact = _strip_ai_cliches(str(af_raw[aid].get("fresh_fact", ""))).strip()
                if vm == "quiz_guess" and 12 <= len(f_clue) <= 110:
                    sc["clue"] = f_clue
                    if fmt == "long":
                        sc["caption_text"] = f"{sc.get('round_label', 'Quiz')}: {f_clue}"
                elif vm == "quiz_reveal" and sid != "winner" and 18 <= len(f_fact) <= 145:
                    corr_ltr = sc.get("correct_letter", "A")
                    bait_tail = " Got it right? Tap like right now to lock your point!" if sid == "r1_reveal" else ""
                    sc["narration"] = f"Answer {corr_ltr}—it's the {an_obj['name']}! {f_fact}{bait_tail}"
                    sc["caption_text"] = f"Answer {corr_ltr}: {an_obj['name']} — {f_fact}"
                elif sid.startswith("beat_") and 18 <= len(f_fact) <= 145:
                    num_lbl = sid.split("_")[-1]
                    sc["narration"] = f"Number {num_lbl}, the {an_obj['name']}! {f_fact}"
                    sc["caption_text"] = f"#{num_lbl} {an_obj['name']}: {f_fact}"

    description, tags, pinned_comment = build_seo_aeo_description(title, fmt, pillar, animals)
    if gem and gem.get("pinned_comment"):
        pc = _strip_ai_cliches(str(gem["pinned_comment"])).strip()
        if 12 <= len(pc) <= 180:
            pinned_comment = pc

    job_id = f"{now.strftime('%Y%m%d_%H%M%S')}_{fmt}_s{slot}_{pillar}_{episode_key[:6]}"
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    plan = {
        "job_id": job_id,
        "episode_key": episode_key,
        "format": fmt,
        "pillar": pillar,
        "slot": slot,
        "playlist_title": PILLAR_PLAYLISTS[pillar],
        "title": title,
        "cover_headline": cover_headline,
        "cover_badge": cover_badge,
        "description": description,
        "tags": tags,
        "pinned_comment": pinned_comment,
        "theme": VISUAL_THEMES[pillar],
        "animals": animals,
        "scenes": draft["scenes"],
        "created_utc": now.isoformat(),
    }
    (job_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    record_episode(episode_key, fmt, pillar, title, [a["id"] for a in animals], status="planned")
    print(f"[01_plan] Created job: {job_dir.name} | Title: {title}", flush=True)
    return job_dir


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--format", choices=["short", "long"], default="short")
    ap.add_argument("--pillar", choices=["sound_quiz", "animal_beats", "showdown", "hidden_spot", "mega_mix"], default="sound_quiz")
    ap.add_argument("--slot", type=int, default=1)
    args = ap.parse_args()
    plan_episode(fmt=args.format, pillar=args.pillar, slot=args.slot)
