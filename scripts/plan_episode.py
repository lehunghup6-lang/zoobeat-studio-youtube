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
    load_used_episode_keys,
    make_episode_key,
    record_episode,
)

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
    for _, api_key in keys[:4]:
        for model in GEMINI_MODELS[:3]:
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
    pool = [a for a in catalog if a["id"] in VOCAL_STARS] if pillar in ("sound_quiz", "mega_mix") else catalog
    if len(pool) < count:
        pool = catalog
    for attempt in range(80):
        sample = rng.sample(pool, k=min(count, len(pool)))
        ids = [a["id"] for a in sample]
        # Order-invariant key for showdowns so A vs B isn't duplicated as B vs A
        key_ids = sorted(ids) if pillar == "showdown" else ids
        ek = make_episode_key(fmt, pillar, key_ids)
        if ek not in used_keys:
            return sample, ek
    sample = rng.sample(pool, k=min(count, len(pool)))
    ek = make_episode_key(fmt, pillar, [a["id"] for a in sample], variant=datetime.now(timezone.utc).strftime("%Y%m%d%H%M"))
    return sample, ek


def _build_short_plan(pillar: str, animals: list[dict[str, Any]]) -> dict[str, Any]:
    """Create tight, high-retention 26-40s Short storyboard driven by real animal sounds + music + quick punchlines."""
    scenes: list[dict[str, Any]] = []
    if pillar == "sound_quiz":
        a1, a2, a3 = animals[0], animals[1], animals[2]
        # Fast 3-round sound quiz (target ~32-38s)
        scenes.append({
            "id": "hook",
            "visual_mode": "animal_beats",
            "animal_id": a1["id"],
            "animal_name": "3 REAL SOUNDS",
            "sound_label": "ONLY 1% SCORE 3/3!",
            "badge": "SOUND QUIZ",
            "round_label": "3 ROUNDS",
            "top_prompt": "GUESS THE REAL ANIMAL!",
            "narration": "Can you guess all three real animal sounds? Round one—listen!",
            "caption_text": "Guess all 3 real animal sounds! Round 1!",
            "motion": "zoom_in",
            "sfx": "whoosh",
        })
        for idx, an in enumerate((a1, a2, a3), start=1):
            scenes.append({
                "id": f"r{idx}_guess",
                "visual_mode": "quiz_guess",
                "animal_id": an["id"],
                "badge": "LISTEN CLOSELY",
                "round_label": f"ROUND {idx} / 3",
                "top_prompt": "WHO MAKES THIS SOUND?",
                "clue": an["clue"],
                "play_animal_sound": True,
                "countdown_sec": 3.4,
                "narration": "",  # Let the REAL animal audio shine cleanly!
                "caption_text": f"Round {idx}: Listen closely... 3, 2, 1!",
                "sfx": "tick",
            })
            scenes.append({
                "id": f"r{idx}_reveal",
                "visual_mode": "quiz_reveal",
                "animal_id": an["id"],
                "animal_name": an["name"],
                "sound_label": f"{an['sound_word'].upper()} • {an['habitat'].upper()}",
                "badge": "ANSWER!",
                "round_label": f"ROUND {idx} / 3",
                "top_prompt": f"IT'S THE {an['name'].upper()}!",
                "narration": f"It's the {an['name']}! {an['direct_aeo_answer']}",
                "caption_text": f"{an['name']}! {an['direct_aeo_answer']}",
                "motion": "zoom_out" if idx % 2 else "zoom_in",
                "sfx": "reveal_ding",
            })
        scenes.append({
            "id": "outro",
            "visual_mode": "animal_beats",
            "animal_id": a3["id"],
            "animal_name": "DROP YOUR SCORE!",
            "sound_label": "1/3 • 2/3 • 3/3 IN COMMENTS",
            "badge": "ZOOBEAT",
            "round_label": "COMMENT NOW",
            "top_prompt": "HOW MANY DID YOU GET?",
            "narration": "Comment your score out of three and subscribe for tomorrow's challenge!",
            "caption_text": "Comment your score 0–3 below!",
            "motion": "beat_bounce",
            "sfx": "fanfare",
        })
        base_title = f"Can You Guess These 3 Real Animal Sounds? ({a1['name']} & More!) #Shorts"
        cover_headline = "GUESS THE SOUND!"
        cover_badge = "3-SECOND QUIZ"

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
        cover_headline = "ANIMAL BEAT DROP!"
        cover_badge = "VOLUME UP"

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
            "round_label": "SHOWDOWN",
            "top_prompt": f"{a['name'].upper()} VS {b['name'].upper()}",
            "narration": f"{a['name']} versus {b['name']}! Who wins this wild three-round showdown?",
            "caption_text": f"{a['name']} vs {b['name']} — Who wins?",
            "stats_compare": [],
            "sfx": "vs_clash",
        })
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
                "narration": f"Round {idx}, {m_name}! {round_win} takes the edge at {max(va, vb)} points!",
                "caption_text": f"Round {idx} {m_name}: {round_win} wins ({max(va, vb)})!",
                "stats_compare": top3[:idx],
                "sfx": "pop",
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
            "play_animal_sound": True,
            "narration": f"Final winner: the {winner['name']}! {winner['fun_fact']} Comment who should battle next!",
            "caption_text": f"{winner['name']} wins! Comment the next VS!",
            "motion": "zoom_in",
            "sfx": "fanfare",
        })
        base_title = f"{a['name']} vs {b['name']}: Who Wins This Wild Showdown? #Shorts"
        cover_headline = f"{a['name'].split()[-1]} VS {b['name'].split()[-1]}"
        cover_badge = "WILD SHOWDOWN"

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
        cover_headline = "SPOT THE ANIMAL!"
        cover_badge = "CAMOUFLAGE TEST"

    return {
        "base_title": base_title,
        "cover_headline": cover_headline,
        "cover_badge": cover_badge,
        "scenes": scenes,
    }


def _build_long_plan(animals: list[dict[str, Any]], episode_num: int) -> dict[str, Any]:
    """Create a 3.5-5.5 min (10-round) 16:9 Full HD Mega Animal Sound Quiz & Musical Wildlife Journey."""
    scenes: list[dict[str, Any]] = []
    n_rounds = len(animals)
    scenes.append({
        "id": "intro",
        "visual_mode": "animal_beats",
        "animal_id": animals[0]["id"],
        "animal_name": f"{n_rounds} WILD SOUNDS",
        "sound_label": "MEGA SOUND & BEAT CHALLENGE",
        "badge": "FULL EPISODE",
        "round_label": f"{n_rounds} ROUNDS",
        "panel_title": "READY TO PLAY?",
        "panel_chips": [
            ("CHALLENGE", f"{n_rounds} Real Sounds"),
            ("TIME LIMIT", "4 Seconds / Round"),
            ("GOAL", "Score 8+ To Win!"),
        ],
        "chapter_title": "Intro & Challenge Rules",
        "narration": (
            f"Welcome to ZooBeat Studio! Today we're putting your ears to the test with {n_rounds} authentic "
            "wildlife voices from around the planet, plus surprising facts and original beats. Grab a friend, "
            "keep track of your score, and let's jump straight into Round One!"
        ),
        "caption_text": f"Can you identify all {n_rounds} authentic animal voices? Keep track of your score!",
        "motion": "zoom_in",
        "sfx": "fanfare",
    })

    for idx, an in enumerate(animals, start=1):
        # Phase 1: Authentic Sound + Mystery Silhouette Guess (4.2s)
        scenes.append({
            "id": f"round_{idx:02d}_guess",
            "visual_mode": "quiz_guess",
            "animal_id": an["id"],
            "badge": "LISTEN & GUESS",
            "round_label": f"ROUND {idx} / {n_rounds}",
            "clue": an["clue"],
            "play_animal_sound": True,
            "countdown_sec": 4.2,
            "panel_title": f"ROUND {idx}",
            "panel_chips": [
                ("HABITAT", an["habitat"]),
                ("HINT", an["sound_word"]),
                ("TIMER", "4 Seconds"),
            ],
            "chapter_title": f"Round {idx}: Mystery Sound ({an['habitat']})",
            "narration": f"Round {idx}. Listen to this real sound from the {an['habitat']}!",
            "caption_text": f"Round {idx} Clue: {an['clue']}",
            "sfx": "tick",
        })
        # Phase 2: Full HD Real Animal Photo Reveal + Direct AEO Answer + Fun Fact (~11-13s)
        scenes.append({
            "id": f"round_{idx:02d}_reveal",
            "visual_mode": "quiz_reveal",
            "animal_id": an["id"],
            "animal_name": an["name"],
            "sound_label": f"{an['sound_word'].upper()} • {an['habitat'].upper()}",
            "badge": "REVEALED!",
            "round_label": f"ROUND {idx} / {n_rounds}",
            "panel_title": an["name"],
            "panel_chips": [
                ("REAL SOUND", an["sound_word"]),
                ("TOP SPEED", an["top_speed_label"]),
                ("CUTENESS", f"{an['stats']['cuteness']} / 100"),
            ],
            "narration": f"It is the {an['name']}! {an['direct_aeo_answer']} And here's a cool bonus: {an['fun_fact']}",
            "caption_text": f"{an['name']} — {an['direct_aeo_answer']}",
            "motion": ("zoom_in", "pan_right", "zoom_out", "pan_left")[idx % 4],
            "sfx": "reveal_ding",
        })

        # Every 5 rounds insert a fast high-energy VS Showdown interlude to keep long-form retention sky-high!
        if idx == 5 and len(animals) >= 6:
            va, vb = animals[3], animals[4]
            scenes.append({
                "id": "halftime_vs",
                "visual_mode": "showdown",
                "animal_id": va["id"],
                "animal_b_id": vb["id"],
                "name_a": va["name"],
                "name_b": vb["name"],
                "badge": "HALFTIME SHOWDOWN",
                "round_label": "BONUS VS",
                "chapter_title": f"Bonus Showdown: {va['name']} vs {vb['name']}",
                "stats_compare": [
                    ("Speed", va["stats"]["speed"], vb["stats"]["speed"]),
                    ("Volume", va["stats"]["volume"], vb["stats"]["volume"]),
                    ("IQ", va["stats"]["iq"], vb["stats"]["iq"]),
                ],
                "winner_name": va["name"] if va["stats"]["speed"] >= vb["stats"]["speed"] else vb["name"],
                "narration": (
                    f"Halftime bonus showdown! {va['name']} versus {vb['name']}! "
                    f"Compare their speed, volume, and brainpower—who gets your vote? Now let's kick off the second half!"
                ),
                "caption_text": f"Halftime Bonus: {va['name']} vs {vb['name']} — Who gets your vote?",
                "sfx": "vs_clash",
            })

    scenes.append({
        "id": "outro",
        "visual_mode": "animal_beats",
        "animal_id": animals[-1]["id"],
        "animal_name": "FINAL SCORE CHECK!",
        "sound_label": f"COMMENT YOUR SCORE OUT OF {n_rounds}!",
        "badge": "ZOOBEAT STUDIO",
        "round_label": "WELL PLAYED!",
        "panel_title": "YOUR RANK",
        "panel_chips": [
            ("9–10 / 10", "Wildlife Master"),
            ("6–8 / 10", "Nature Explorer"),
            ("0–5 / 10", "Beat Rookie"),
        ],
        "chapter_title": "Final Score & Next Episode",
        "narration": (
            f"Awesome job completing all {n_rounds} rounds! Tell us your final score in the comments below—did you hit "
            "Wildlife Master rank? Subscribe to ZooBeat Studio for brand new animal beats and sound challenges every single day!"
        ),
        "caption_text": f"How many out of {n_rounds} did you guess right? Drop your score in the comments!",
        "motion": "beat_bounce",
        "sfx": "fanfare",
    })

    featured_names = ", ".join(a["name"] for a in animals[:3])
    base_title = f"Guess The Real Animal Sound Challenge! ({n_rounds} Wildlife Voices: {featured_names})"
    return {
        "base_title": base_title,
        "cover_headline": f"GUESS {n_rounds} REAL SOUNDS!",
        "cover_badge": f"MEGA QUIZ #{episode_num}",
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
        n_animals = 10
    elif pillar == "showdown":
        n_animals = 2
    elif pillar == "animal_beats":
        n_animals = 4
    else:
        n_animals = 3

    animals, episode_key = _pick_unique_animals(catalog, fmt, pillar, n_animals, used_keys, seed)
    ep_num = len(used_keys) + 1

    if fmt == "long":
        draft = _build_long_plan(animals, ep_num)
    else:
        draft = _build_short_plan(pillar, animals)

    title = draft["base_title"]
    cover_headline = draft["cover_headline"]

    # Optional Gemini SEO/AEO Title & Hook polish (zero AI clichés, strictly General Audience!)
    gem_prompt = (
        f"You are an expert YouTube SEO & AEO title writer for '{CHANNEL_NAME}', a global English family-friendly "
        f"animal sounds & music entertainment channel (General Audience — STRICTLY NEVER use words like kids, baby, "
        f"toddler, preschool, nursery, children). Format: {fmt.upper()}, Pillar: {pillar}. "
        f"Featured animals: {', '.join(a['name'] for a in animals[:4])}. "
        f"Current draft title: '{title}'. "
        "Return strict JSON with keys: "
        "`title` (curiosity-driven, natural spoken English, <= 68 chars, end with '#Shorts' ONLY if format is SHORT), "
        "`cover_headline` (2-4 ALL-CAPS punchy words for thumbnail/cover), "
        "`pinned_comment` (1 short playful question to spark comments). "
        "NEVER use AI clichés like delve, tapestry, buckle up, mind-blowing journey, did you know."
    )
    gem = _call_gemini_json(gem_prompt)
    if gem:
        cand_t = _strip_ai_cliches(str(gem.get("title", ""))).strip()
        if 24 <= len(cand_t) <= 82:
            if fmt == "short" and "#shorts" not in cand_t.lower():
                cand_t = f"{cand_t[:62].strip()} #Shorts"
            elif fmt == "long":
                cand_t = re.sub(r"#shorts\b", "", cand_t, flags=re.IGNORECASE).strip()
            title = cand_t
        cand_hl = _strip_ai_cliches(str(gem.get("cover_headline", ""))).strip()
        if 4 <= len(cand_hl) <= 28:
            cover_headline = cand_hl.upper()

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
        "cover_badge": draft["cover_badge"],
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
