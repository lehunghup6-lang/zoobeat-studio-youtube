"""Script 01 — Viral Storyboard Planner & SEO/AEO Metadata Engine (ZooBeat Studio v4).

Produces high-retention, zero-filler storyboards across all 5 pillars:
  1. `sound_quiz`  (Slot 1): Immediate Cold-Open 3-Level Shock Sound Twist (Easy -> Tricky -> Impossible)
  2. `animal_beats`(Slot 2): 1-Species Wild Secret Story (6 punchy fast-cut beats + seamless loop)
  3. `showdown`    (Slot 3): Real Fight Breakdown with curated apex matchups & authentic PSI/MPH/LB stats
  4. `hidden_spot` (Slot 4): 3-Level Predator Camouflage Test (Easy -> Hard -> Impossible)
  5. `mega_mix`    (Slot 5): 3-Act Escalating Full HD Episode (10 Quiz Rounds + 2 Pattern Interrupts, 4-5 min)

Strictly General Audience (`selfDeclaredMadeForKids: False`), Anti-AI Slop clean, and SEO/AEO complete.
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
    "Cute vs Deadly",
    "Weird Biology",
    "Shocking Real Voices",
    "Apex Rivals",
    "Hidden Predators",
    "Deep Ocean Secrets",
    "Speed Legends",
    "Tiny But Terrifying",
    "Night Ambushers",
    "Extreme Survivors",
    "Bite Force Kings",
    "Hollywood Voice Myths",
    "Master Mimics",
    "Arctic Toughness",
    "Jungle Showstoppers",
    "Deadliest Traps",
)

PILLAR_THUMB_BAITS = {
    "sound_quiz": [
        ("99% FAIL!", "GUESS ALL 3 ANIMALS!"),
        ("REAL VOICE?!", "WAIT FOR LEVEL 3!"),
        ("WAIT FOR #3!", "ONLY 1% BEAT LEVEL 3!"),
        ("NO WAY!!", "CAN YOU BEAT THIS TEST?"),
    ],
    "animal_beats": [
        ("99% MISS THIS!", "{A}'S WILD SECRET!"),
        ("CUTE BUT DEADLY!", "WAIT FOR THE TWIST!"),
        ("NO WAY!!", "THIS {A} SECRET IS REAL!"),
        ("WAIT FOR IT!", "WHY {A}S DO THIS!"),
    ],
    "showdown": [
        ("REAL FIGHT!!", "{A} VS {B}!"),
        ("99% PICK WRONG!", "{A} OR {B}?"),
        ("WHO SURVIVES?!", "{A} VS {B} FIGHT!"),
    ],
    "hidden_spot": [
        ("SPOT IT?!", "ONLY IF THEY LET YOU"),
        ("99% MISS IT!", "BEAT LEVEL 3 IN 3 SEC!"),
        ("SPOT IT!!", "ONLY 1% SEE LEVEL 3!"),
        ("IMPOSSIBLE!", "FIND THE HIDDEN BEAST!"),
    ],
    "mega_mix": [
        ("99% FAIL!", "{N} REAL ANIMAL SOUNDS!"),
        ("IMPOSSIBLE!", "BEAT ALL 3 LEVELS!"),
        ("WAIT FOR #10!", "ONLY 1% SCORE 10/10!"),
    ],
}

EPIC_MATCHUPS: list[tuple[str, str]] = [
    ("african_lion", "bengal_tiger"),
    ("grizzly_bear", "african_lion"),
    ("honey_badger", "komodo_dragon"),
    ("orca", "hippopotamus"),
    ("jaguar", "spotted_hyena"),
    ("bengal_tiger", "grizzly_bear"),
    ("african_elephant", "hippopotamus"),
    ("gray_wolf", "spotted_hyena"),
    ("cheetah", "snow_leopard"),
    ("bald_eagle", "great_horned_owl"),
    ("grizzly_bear", "bison"),
    ("gray_wolf", "moose"),
    ("honey_badger", "african_lion"),
    ("komodo_dragon", "spotted_hyena"),
    ("hippopotamus", "bengal_tiger"),
    ("orca", "walrus"),
    ("jaguar", "grizzly_bear"),
    ("secretarybird", "shoebill"),
    ("red_kangaroo", "gray_wolf"),
    ("caracal", "cheetah"),
    ("snow_leopard", "jaguar"),
    ("african_lion", "hippopotamus"),
]

# Authentic real-world metrics for dramatic Fight Breakdowns: (weight_lb, bite_psi, speed_mph, weapon)
REAL_ANIMAL_SPECS: dict[str, dict[str, Any]] = {
    "african_lion": {"weight_num": 420, "weight_label": "420 LB", "bite_num": 650, "bite_label": "650 PSI", "speed_num": 50, "speed_label": "50 MPH", "weapon": "3-Inch Fangs"},
    "bengal_tiger": {"weight_num": 500, "weight_label": "500 LB", "bite_num": 1050, "bite_label": "1,050 PSI", "speed_num": 40, "speed_label": "40 MPH", "weapon": "4-Inch Claws"},
    "grizzly_bear": {"weight_num": 800, "weight_label": "800 LB", "bite_num": 975, "bite_label": "975 PSI", "speed_num": 35, "speed_label": "35 MPH", "weapon": "5-Inch Claws"},
    "hippopotamus": {"weight_num": 3300, "weight_label": "3,300 LB", "bite_num": 1800, "bite_label": "1,800 PSI", "speed_num": 19, "speed_label": "19 MPH", "weapon": "20-Inch Tusks"},
    "african_elephant": {"weight_num": 13000, "weight_label": "13,000 LB", "bite_num": 1200, "bite_label": "TRUNK SLAM", "speed_num": 25, "speed_label": "25 MPH", "weapon": "6-Ton Charge"},
    "orca": {"weight_num": 12000, "weight_label": "12,000 LB", "bite_num": 19000, "bite_label": "19,000 PSI", "speed_num": 35, "speed_label": "35 MPH", "weapon": "Pod Tactics"},
    "spotted_hyena": {"weight_num": 150, "weight_label": "150 LB", "bite_num": 1100, "bite_label": "1,100 PSI", "speed_num": 37, "speed_label": "37 MPH", "weapon": "Bone Crusher"},
    "gray_wolf": {"weight_num": 110, "weight_label": "110 LB", "bite_num": 400, "bite_label": "400 PSI", "speed_num": 40, "speed_label": "40 MPH", "weapon": "Pack Stamina"},
    "jaguar": {"weight_num": 250, "weight_label": "250 LB", "bite_num": 1500, "bite_label": "1,500 PSI", "speed_num": 50, "speed_label": "50 MPH", "weapon": "Skull Bite"},
    "cheetah": {"weight_num": 125, "weight_label": "125 LB", "bite_num": 475, "bite_label": "475 PSI", "speed_num": 70, "speed_label": "70 MPH", "weapon": "0-60 In 3s"},
    "snow_leopard": {"weight_num": 115, "weight_label": "115 LB", "bite_num": 550, "bite_label": "550 PSI", "speed_num": 40, "speed_label": "40 MPH", "weapon": "50-Ft Leap"},
    "honey_badger": {"weight_num": 30, "weight_label": "30 LB", "bite_num": 350, "bite_label": "VENOM IMMUNE", "speed_num": 19, "speed_label": "19 MPH", "weapon": "Loose Armor"},
    "komodo_dragon": {"weight_num": 165, "weight_label": "165 LB", "bite_num": 600, "bite_label": "VENOM BITE", "speed_num": 13, "speed_label": "13 MPH", "weapon": "Chainmail Skin"},
    "bison": {"weight_num": 2000, "weight_label": "2,000 LB", "bite_num": 900, "bite_label": "RAM FORCE", "speed_num": 35, "speed_label": "35 MPH", "weapon": "Curved Horns"},
    "moose": {"weight_num": 1500, "weight_label": "1,500 LB", "bite_num": 700, "bite_label": "HOOF KICK", "speed_num": 35, "speed_label": "35 MPH", "weapon": "6-Ft Antlers"},
    "walrus": {"weight_num": 2600, "weight_label": "2,600 LB", "bite_num": 850, "bite_label": "TUSK STRIKE", "speed_num": 22, "speed_label": "22 MPH", "weapon": "3-Ft Ivory"},
    "bald_eagle": {"weight_num": 14, "weight_label": "14 LB", "bite_num": 400, "bite_label": "400 PSI GRIP", "speed_num": 75, "speed_label": "75 MPH DIVE", "weapon": "2-Inch Talons"},
    "great_horned_owl": {"weight_num": 4, "weight_label": "4 LB", "bite_num": 500, "bite_label": "500 PSI GRIP", "speed_num": 40, "speed_label": "SILENT 40 MPH", "weapon": "Zero-Sound Dive"},
    "red_kangaroo": {"weight_num": 190, "weight_label": "190 LB", "bite_num": 759, "bite_label": "759 LB KICK", "speed_num": 44, "speed_label": "44 MPH", "weapon": "Tail Balance"},
    "caracal": {"weight_num": 40, "weight_label": "40 LB", "bite_num": 320, "bite_label": "320 PSI", "speed_num": 50, "speed_label": "50 MPH", "weapon": "10-Ft Vertical"},
    "secretarybird": {"weight_num": 9, "weight_label": "9 LB", "bite_num": 500, "bite_label": "5X WEIGHT KICK", "speed_num": 20, "speed_label": "20 MPH", "weapon": "Stomp Strike"},
    "shoebill": {"weight_num": 12, "weight_label": "12 LB", "bite_num": 420, "bite_label": "RAZOR BEAK", "speed_num": 25, "speed_label": "25 MPH", "weapon": "9-Inch Clamp"},
}

STORY_ANGLES: tuple[str, ...] = (
    "cute_vs_deadly",
    "hidden_superpower",
    "bizarre_voice",
    "survival_hack",
    "record_breaker",
    "myth_buster",
)

STORY_STARS: list[str] = [
    "cheetah", "orca", "octopus", "hippopotamus", "honey_badger", "platypus",
    "poison_dart_frog", "komodo_dragon", "bald_eagle", "shoebill", "secretarybird",
    "pangolin", "narwhal", "caracal", "chameleon", "hummingbird", "snow_leopard",
    "spotted_hyena", "red_panda", "capybara", "bottlenose_dolphin", "african_elephant",
    "emperor_penguin", "great_horned_owl", "bengal_tiger", "humpback_whale",
    "kookaburra", "sea_otter", "meerkat", "beluga_whale", "red_kangaroo",
    "african_grey_parrot", "pallas_s_cat", "wombat", "manta_ray", "jaguar",
]

SCALE_SERIES: list[dict[str, Any]] = [
    {
        "key": "bite_force",
        "metric": "BITE FORCE",
        "unit": "PSI",
        "human_label": "HUMAN: 160 PSI",
        "human_val": 160,
        "human_short": "Human",
        "title_stem": "Strongest Animal Bite Force",
        "items": [
            ("gray_wolf", 400),
            ("african_lion", 650),
            ("grizzly_bear", 975),
            ("bengal_tiger", 1050),
            ("spotted_hyena", 1100),
            ("jaguar", 1500),
            ("hippopotamus", 1800),
            ("orca", 19000),
        ],
    },
    {
        "key": "top_speed",
        "metric": "TOP SPEED",
        "unit": "MPH",
        "human_label": "HUMAN: 28 MPH",
        "human_val": 28,
        "human_short": "Human",
        "title_stem": "Fastest Animals on Earth",
        "items": [
            ("grizzly_bear", 35),
            ("gray_wolf", 40),
            ("red_kangaroo", 44),
            ("african_lion", 50),
            ("hummingbird", 60),
            ("cheetah", 70),
            ("bald_eagle", 75),
        ],
    },
    {
        "key": "loudest_voice",
        "metric": "SOUND LEVEL",
        "unit": "dB",
        "human_label": "HUMAN: 85 dB",
        "human_val": 85,
        "human_short": "Human",
        "title_stem": "Loudest Animal Voices",
        "items": [
            ("gray_wolf", 90),
            ("african_lion", 114),
            ("hippopotamus", 115),
            ("african_elephant", 117),
            ("bottlenose_dolphin", 160),
            ("humpback_whale", 180),
            ("orca", 188),
        ],
    },
    {
        "key": "lifespan",
        "metric": "LIFESPAN",
        "unit": "YRS",
        "human_label": "HUMMINGBIRD: 5 YRS",
        "human_val": 5,
        "human_short": "Hummingbird",
        "title_stem": "Animal Lifespans Shortest to Longest",
        "items": [
            ("red_panda", 14),
            ("african_lion", 16),
            ("grizzly_bear", 25),
            ("hippopotamus", 45),
            ("african_elephant", 70),
            ("orca", 80),
            ("green_sea_turtle", 100),
        ],
    },
    {
        "key": "heavyweights",
        "metric": "BODY WEIGHT",
        "unit": "LB",
        "human_label": "HUMAN: 170 LB",
        "human_val": 170,
        "human_short": "Human",
        "title_stem": "Heaviest Animals Compared",
        "items": [
            ("african_lion", 420),
            ("grizzly_bear", 800),
            ("bison", 2000),
            ("walrus", 2600),
            ("hippopotamus", 3300),
            ("orca", 12000),
            ("african_elephant", 13000),
            ("humpback_whale", 66000),
        ],
    },
]

AI_CLICHE_BANLIST = (
    "delve", "tapestry", "unravel", "testament", "embark on a journey",
    "in the realm of", "let's dive in", "buckle up", "picture this",
    "in conclusion", "fascinating world of", "mind-blowing journey",
    "did you know that", "ever wondered why", "in this video we will",
)

VOCAL_STARS = {
    "african_lion", "gray_wolf", "bottlenose_dolphin", "african_elephant", "emperor_penguin",
    "great_horned_owl", "bengal_tiger", "humpback_whale", "scarlet_macaw", "kookaburra",
    "spotted_hyena", "domestic_cat", "siberian_husky", "tree_frog", "bald_eagle", "orca",
    "american_flamingo", "hippopotamus", "peacock", "grizzly_bear", "harbor_seal",
    "beluga_whale", "golden_retriever", "toucan", "ring_tailed_lemur", "african_grey_parrot",
}

SHOCK_VOICE_STARS = {
    "cheetah", "bald_eagle", "koala", "giant_panda", "toucan", "humpback_whale",
    "kookaburra", "beluga_whale", "hippopotamus", "spotted_hyena", "red_panda",
}


def _strip_ai_cliches(text: str) -> str:
    out = sanitize_coppa_safe(text or "")
    for phrase in AI_CLICHE_BANLIST:
        out = re.sub(re.escape(phrase), "", out, flags=re.IGNORECASE)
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
                        "generationConfig": {"temperature": 0.78, "responseMimeType": "application/json"},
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


def _get_real_specs(an: dict[str, Any]) -> dict[str, Any]:
    """Return authentic real-world weight/bite/speed metrics for fight breakdowns."""
    aid = an.get("id", "")
    if aid in REAL_ANIMAL_SPECS:
        return REAL_ANIMAL_SPECS[aid]
    m_spd = re.search(r"(\d+)", str(an.get("top_speed_label", "25")))
    mph = int(m_spd.group(1)) if m_spd else 25
    st = an.get("stats") or {}
    vol = int(st.get("volume", 50))
    stealth = int(st.get("stealth", 60))
    est_lb = max(8, min(900, int((100 - min(90, int(st.get("cuteness", 50)))) * 6 + vol * 2)))
    est_psi = max(120, min(1100, vol * 9 + 140))
    return {
        "weight_num": est_lb,
        "weight_label": f"~{est_lb} LB",
        "bite_num": est_psi,
        "bite_label": f"~{est_psi} PSI",
        "speed_num": mph,
        "speed_label": f"{mph} MPH",
        "weapon": "Wild Instincts" if stealth >= 70 else "Natural Armor",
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
    for _ in range(80):
        sample = rng.sample(active_pool, k=min(count, len(active_pool)))
        ids = [a["id"] for a in sample]
        key_ids = sorted(ids) if pillar == "showdown" else ids
        ek = make_episode_key(fmt, pillar, key_ids)
        if ek not in used_keys:
            return sample, ek
    sample = rng.sample(active_pool, k=min(count, len(active_pool)))
    ek = make_episode_key(fmt, pillar, [a["id"] for a in sample], variant=datetime.now(timezone.utc).strftime("%Y%m%d%H%M"))
    return sample, ek


def _pick_story_star(
    catalog: list[dict[str, Any]],
    fmt: str,
    pillar: str,
    used_keys: set[str],
    seed_hint: int,
) -> tuple[list[dict[str, Any]], str, str]:
    """Select 1 star animal + unique narrative angle avoiding recent repeats."""
    cat_map = {a["id"]: a for a in catalog}
    stars = [cat_map[aid] for aid in STORY_STARS if aid in cat_map]
    for a in catalog:
        if a not in stars:
            stars.append(a)
    recent_ids = load_recent_animal_ids(fmt=fmt, last_n=6)
    rng = random.Random(seed_hint)
    ordered_stars = [a for a in stars if a["id"] not in recent_ids] + [a for a in stars if a["id"] in recent_ids]
    # Rotate starting offset deterministically by seed while preserving recency cooldown
    fresh_part = [a for a in stars if a["id"] not in recent_ids]
    rng.shuffle(fresh_part)
    search_stars = fresh_part + [a for a in stars if a["id"] in recent_ids]

    angles = list(STORY_ANGLES)
    rng.shuffle(angles)
    for an in search_stars:
        for ang in angles:
            ek = make_episode_key(fmt, pillar, [an["id"]], variant=ang)
            if ek not in used_keys:
                return [an], ek, ang
    an = search_stars[0]
    ek = make_episode_key(fmt, pillar, [an["id"]], variant=datetime.now(timezone.utc).strftime("%Y%m%d%H%M"))
    return [an], ek, STORY_ANGLES[seed_hint % len(STORY_ANGLES)]


def _pick_epic_matchup(
    catalog: list[dict[str, Any]],
    fmt: str,
    pillar: str,
    used_keys: set[str],
    seed_hint: int,
) -> tuple[list[dict[str, Any]], str]:
    """Select an unused curated apex/contrast matchup before falling back to random pairs."""
    cat_map = {a["id"]: a for a in catalog}
    recent_ids = load_recent_animal_ids(fmt=fmt, last_n=6)
    rng = random.Random(seed_hint)
    valid_pairs = [(cat_map[a], cat_map[b]) for a, b in EPIC_MATCHUPS if a in cat_map and b in cat_map]
    rng.shuffle(valid_pairs)

    for pass_num in (1, 2):
        for a_obj, b_obj in valid_pairs:
            if pass_num == 1 and (a_obj["id"] in recent_ids or b_obj["id"] in recent_ids):
                continue
            ek = make_episode_key(fmt, pillar, sorted([a_obj["id"], b_obj["id"]]))
            if ek not in used_keys:
                return [a_obj, b_obj], ek
    return _pick_unique_animals(catalog, fmt, pillar, 2, used_keys, seed_hint)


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


def _build_story_beats_fallback(an: dict[str, Any], story_angle: str) -> list[dict[str, Any]]:
    """Build 6 tight, punchy Wild Secret story scenes around 1 star animal with zero filler."""
    name = an["name"]
    speed = an["top_speed_label"]
    voice = an["sound_word"]
    aeo = an["direct_aeo_answer"].rstrip(".")
    fact = an["fun_fact"].rstrip(".")
    habitat = an["habitat"]
    angle_hooks = {
        "cute_vs_deadly": (f"Stop scrolling—this {name} looks harmless, but hides a jaw-dropping secret!", "LOOKS CAN KILL"),
        "hidden_superpower": (f"This wild {name} breaks the laws of nature with one insane superpower!", "REAL SUPERPOWER"),
        "bizarre_voice": (f"Think you know what a {name} sounds like? 99% of people get this dead wrong!", "FAKE MOVIE SOUND"),
        "survival_hack": (f"In the brutal {habitat}, the {name} survives using one genius trick!", "SURVIVAL GENIUS"),
        "record_breaker": (f"Wait until you hear the real numbers behind this unstoppable {name}!", "WORLD RECORD"),
        "myth_buster": (f"Everything cartoons told you about the {name} is completely backwards!", "HOLLYWOOD LIED"),
    }
    hook_line, hook_imp = angle_hooks.get(story_angle, angle_hooks["hidden_superpower"])
    return [
        {
            "id": "beat_1",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": "WILD SECRET",
            "round_label": "1 / 6",
            "impact_text": hook_imp,
            "narration": hook_line,
            "caption_text": hook_line,
            "motion": "zoom_in",
            "sfx": "boom_impact",
        },
        {
            "id": "beat_2",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": "WILD SECRET",
            "round_label": "2 / 6",
            "impact_text": voice.upper(),
            "play_animal_sound": True,
            "narration": f"First, listen to its real voice—{aeo}.",
            "caption_text": f"Real voice: {aeo}.",
            "motion": "pan_right",
            "sfx": "riser",
        },
        {
            "id": "beat_3",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": "WILD SECRET",
            "round_label": "3 / 6",
            "impact_text": speed.upper(),
            "narration": f"Even crazier—it hits speeds up to {speed} while ruling the {habitat}!",
            "caption_text": f"Clocked up to {speed} in the wild!",
            "motion": "zoom_out",
            "sfx": "boom_impact",
        },
        {
            "id": "beat_4",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": "WILD SECRET",
            "round_label": "4 / 6",
            "impact_text": "THE REAL TWIST",
            "narration": f"And here is the wildest part: {fact}!",
            "caption_text": f"Wildest secret: {fact}!",
            "motion": "pan_left",
            "sfx": "pop",
        },
        {
            "id": "beat_5",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": "WILD SECRET",
            "round_label": "5 / 6",
            "impact_text": f"100% REAL BEAST",
            "narration": f"That single adaptation turns the {name} into one of Earth's smartest survivors.",
            "caption_text": f"Nature built the {name} differently!",
            "motion": "zoom_in",
            "sfx": "boom_impact",
        },
        {
            "id": "outro",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": "YOUR TURN",
            "round_label": "6 / 6",
            "impact_text": "COMMENT BELOW!",
            "narration": f"Would you ever face a wild {name} up close? Drop yes or no—because...",
            "caption_text": f"Face a wild {name}? Comment YES or NO!",
            "motion": "beat_bounce",
            "sfx": "fanfare",
        },
    ]


def _build_short_plan(
    pillar: str,
    animals: list[dict[str, Any]],
    catalog: list[dict[str, Any]],
    story_angle: str = "hidden_superpower",
) -> dict[str, Any]:
    """Create tight, zero-filler 34-48s Short storyboards driven by fast cuts, real stats, and shock twists."""
    scenes: list[dict[str, Any]] = []

    if pillar == "sound_quiz":
        ordered = _reorder_boss_last(animals)
        a1, a2, a3 = ordered[0], ordered[1], ordered[2]
        level_labels = ("LEVEL 1: EASY", "LEVEL 2: TRICKY", "LEVEL 3: IMPOSSIBLE!")
        for idx, an in enumerate((a1, a2, a3), start=1):
            choices, corr_ltr = _make_abc_choices(an, catalog, f"short_v4_{a1['id']}_{an['id']}_{idx}")
            if idx == 1:
                narr_g = "99% fail Level 3! Listen closely—A, B, or C?"
                top_g = "99% FAIL LEVEL 3!"
            elif idx == 2:
                narr_g = "Level 2 gets tricky! Which real animal makes this?"
                top_g = "LEVEL 2: TRICKY SOUND!"
            else:
                narr_g = "Final boss—almost everyone misses this! A, B, or C?"
                top_g = "IMPOSSIBLE LEVEL 3!"

            scenes.append({
                "id": f"r{idx}_guess",
                "visual_mode": "quiz_guess",
                "animal_id": an["id"],
                "choices": choices,
                "correct_letter": corr_ltr,
                "badge": "BOSS ROUND!" if idx == 3 else level_labels[idx - 1],
                "round_label": f"ROUND {idx} / 3",
                "top_prompt": top_g,
                "clue": an["clue"],
                "bait_banner": "COMMENT A, B OR C NOW!" if idx == 3 else "",
                "play_animal_sound": True,
                "countdown_sec": 3.2 if idx == 3 else 2.8,
                "narration": narr_g,
                "caption_text": top_g if idx == 1 else f"Level {idx}: A, B, or C?",
                "sfx": "drum_roll" if idx == 3 else "tick",
            })
            scenes.append({
                "id": f"r{idx}_reveal",
                "visual_mode": "quiz_reveal",
                "animal_id": an["id"],
                "animal_name": an["name"],
                "correct_letter": corr_ltr,
                "sound_label": f"{an['sound_word'].upper()} • {an['habitat'].upper()}",
                "badge": "REVEAL!",
                "round_label": f"ROUND {idx} / 3",
                "top_prompt": f"IT'S THE {an['name'].upper()}!",
                "bait_banner": "TAP LIKE IF YOU GOT #1!" if idx == 1 else "",
                "narration": f"Boom—{corr_ltr}, the {an['name']}! {an['direct_aeo_answer']}",
                "caption_text": f"Answer {corr_ltr}: {an['name']}!",
                "motion": "zoom_out" if idx % 2 else "zoom_in",
                "sfx": "cheer_applause" if idx == 3 else ("pop_combo" if idx == 1 else "reveal_ding"),
            })
        scenes.append({
            "id": "outro",
            "visual_mode": "animal_beats",
            "animal_id": a3["id"],
            "animal_name": "DROP YOUR SCORE!",
            "sound_label": "0/3 • 1/3 • 2/3 • 3/3 BELOW!",
            "badge": "SOUND TWIST",
            "round_label": "COMMENT NOW",
            "top_prompt": "DID YOU BEAT LEVEL 3?",
            "narration": "Drop your score out of 3—and if you missed the first sound, listen closely because...",
            "caption_text": "Comment 0–3! Wait for the loop!",
            "motion": "beat_bounce",
            "sfx": "fanfare",
        })
        base_title = f"99% Fail Level 3 of This Real Animal Sound Test! #Shorts"
        bait_pair = PILLAR_THUMB_BAITS["sound_quiz"][sum(ord(c) for c in a1["id"]) % len(PILLAR_THUMB_BAITS["sound_quiz"])]
        cover_headline, cover_badge = bait_pair

    elif pillar == "animal_beats":
        an = animals[0]
        scenes = _build_story_beats_fallback(an, story_angle)
        short_n = an["name"].upper()
        base_title = f"Why {an['name']}s Are Way Crazier Than You Think! #Shorts"
        raw_hl, raw_sb = PILLAR_THUMB_BAITS["animal_beats"][sum(ord(c) for c in an["id"]) % len(PILLAR_THUMB_BAITS["animal_beats"])]
        cover_headline = raw_hl
        cover_badge = raw_sb.format(A=short_n if len(short_n) <= 12 else short_n.split()[-1])

    elif pillar == "showdown":
        a, b = animals[0], animals[1]
        sa, sb = _get_real_specs(a), _get_real_specs(b)
        max_w = max(sa["weight_num"], sb["weight_num"], 1)
        max_b = max(sa["bite_num"], sb["bite_num"], 1)
        max_s = max(sa["speed_num"], sb["speed_num"], 1)
        # Tuple: (label, norm_a_0_100, norm_b_0_100, text_a, text_b)
        metrics = [
            ("WEIGHT", max(12, int(sa["weight_num"] / max_w * 96)), max(12, int(sb["weight_num"] / max_w * 96)), sa["weight_label"], sb["weight_label"]),
            ("BITE FORCE", max(12, int(sa["bite_num"] / max_b * 96)), max(12, int(sb["bite_num"] / max_b * 96)), sa["bite_label"], sb["bite_label"]),
            ("TOP SPEED", max(12, int(sa["speed_num"] / max_s * 96)), max(12, int(sb["speed_num"] / max_s * 96)), sa["speed_label"], sb["speed_label"]),
        ]
        score_a = sum(1 for _, va, vb, _, _ in metrics if va >= vb)
        score_b = 3 - score_a
        winner = a if score_a >= score_b else b
        win_spec = sa if winner["id"] == a["id"] else sb
        lose_name = b["name"] if winner["id"] == a["id"] else a["name"]

        scenes.append({
            "id": "intro_vs",
            "visual_mode": "showdown",
            "animal_id": a["id"],
            "animal_b_id": b["id"],
            "name_a": a["name"],
            "name_b": b["name"],
            "badge": "REAL FIGHT",
            "round_label": "PICK ONE!",
            "top_prompt": f"{a['name'].upper()} VS {b['name'].upper()}",
            "bait_banner": "LOCK YOUR WINNER BEFORE ROUND 1!",
            "narration": f"Real fight—{a['name']} versus {b['name']}! Who walks away alive? Lock your pick now!",
            "caption_text": f"{a['name']} vs {b['name']} — Pick your winner!",
            "stats_compare": [],
            "sfx": "vs_clash",
        })
        round_narrs = [
            f"Size check! The {a['name']} is {sa['weight_label']} versus {sb['weight_label']} for the {b['name']}!",
            f"Deadly power! {sa['bite_label']} clashes against {sb['bite_label']}!",
            f"Who lands first? {sa['speed_label']} with {sa['weapon']} versus {sb['speed_label']} and {sb['weapon']}!",
        ]
        sfx_vs = ("boom_impact", "boom_impact", "riser")
        for idx, (m_name, va, vb, ta, tb) in enumerate(metrics, start=1):
            lead_name = a["name"] if va >= vb else b["name"]
            scenes.append({
                "id": f"stat_{idx}",
                "visual_mode": "showdown",
                "animal_id": a["id"],
                "animal_b_id": b["id"],
                "name_a": a["name"],
                "name_b": b["name"],
                "badge": f"ROUND {idx}: {m_name}",
                "round_label": f"{idx} / 3",
                "top_prompt": f"{m_name} CLASH!",
                "bait_banner": f"{lead_name.upper()} TAKES ROUND {idx}!",
                "narration": round_narrs[idx - 1],
                "caption_text": f"{m_name}: {a['name']} ({ta}) vs {b['name']} ({tb})",
                "stats_compare": metrics[:idx],
                "sfx": sfx_vs[idx - 1],
            })
        scenes.append({
            "id": "winner",
            "visual_mode": "quiz_reveal",
            "animal_id": winner["id"],
            "animal_name": f"{winner['name']} WINS!",
            "sound_label": f"{win_spec['weight_label']} • {win_spec['bite_label']} • {win_spec['weapon'].upper()}",
            "badge": "SURVIVOR",
            "round_label": "VERDICT",
            "top_prompt": f"WINNER: {winner['name'].upper()}!",
            "bait_banner": "DISAGREE? COMMENT WHO WINS!",
            "play_animal_sound": True,
            "narration": f"In the wild, the {winner['name']} overwhelms the {lose_name} with {win_spec['weapon']}! Disagree? Argue below—before watching...",
            "caption_text": f"{winner['name']} wins! Comment if you disagree!",
            "motion": "zoom_in",
            "sfx": "cheer_applause",
        })
        base_title = f"{a['name']} vs {b['name']}: Who Survives This Real Fight? #Shorts"
        short_a = a["name"].split()[-1].upper()
        short_b = b["name"].split()[-1].upper()
        raw_hl, raw_sb = PILLAR_THUMB_BAITS["showdown"][sum(ord(c) for c in a["id"]) % len(PILLAR_THUMB_BAITS["showdown"])]
        cover_headline = raw_hl
        cover_badge = raw_sb.format(A=short_a, B=short_b)

    else:  # hidden_spot — 3 Escalating Camouflage Levels (zero wasted intro!)
        sorted_spot = sorted(animals[:3], key=lambda x: (x.get("stats") or {}).get("stealth", 50))
        a1, a2, a3 = sorted_spot[0], sorted_spot[1], sorted_spot[2]
        lvl_names = ("LEVEL 1: EASY", "LEVEL 2: HARD", "LEVEL 3: IMPOSSIBLE!")
        for idx, an in enumerate((a1, a2, a3), start=1):
            narr_scan = (
                f"Only 1% beat Level 3! Spot the hidden animal right now—{an['camouflage_clue']}"
                if idx == 1
                else (f"Level {idx}! Your eyes have three seconds—{an['camouflage_clue']}")
            )
            scenes.append({
                "id": f"spot_{idx}_scan",
                "visual_mode": "spot_guess",
                "animal_id": an["id"],
                "badge": "SPOT IT!",
                "round_label": lvl_names[idx - 1],
                "top_prompt": "99% MISS LEVEL 3!" if idx == 3 else "FIND IT BEFORE ZERO!",
                "countdown_sec": 3.2,
                "narration": narr_scan,
                "caption_text": f"{lvl_names[idx - 1]}: Find the hidden animal!",
                "motion": "pan_right" if idx % 2 else "pan_left",
                "sfx": "riser" if idx == 3 else "radar_ping",
            })
            scenes.append({
                "id": f"spot_{idx}_reveal",
                "visual_mode": "spot_reveal",
                "animal_id": an["id"],
                "animal_name": an["name"],
                "sound_label": f"STEALTH {an['stats']['stealth']}/100 • {an['habitat'].upper()}",
                "badge": "SPOTTED!",
                "round_label": f"{idx} / 3",
                "top_prompt": f"RIGHT THERE — {an['name'].upper()}!",
                "narration": f"Boom—the {an['name']}! Stealth {an['stats']['stealth']} out of 100 in the {an['habitat']}!",
                "caption_text": f"Spotted: {an['name']} (Stealth {an['stats']['stealth']}/100)!",
                "motion": "zoom_in",
                "sfx": "boom_impact" if idx == 3 else "reveal_ding",
            })
        scenes.append({
            "id": "outro",
            "visual_mode": "story_beat",
            "animal_id": a3["id"],
            "badge": "YOUR EYES",
            "round_label": "SCORE?",
            "impact_text": "SPOTTED ALL 3?",
            "narration": "Did your eyes catch Level 3? Drop 1, 2, or 3 below—and watch again because...",
            "caption_text": "Comment 0–3! Rewatch if you blinked!",
            "motion": "beat_bounce",
            "sfx": "fanfare",
        })
        base_title = f"You Will Spot Them Only If They Let You (Level 3!) #Shorts"
        bait_pair = PILLAR_THUMB_BAITS["hidden_spot"][sum(ord(c) for c in a3["id"]) % len(PILLAR_THUMB_BAITS["hidden_spot"])]
        cover_headline, cover_badge = bait_pair

    return {
        "base_title": base_title,
        "cover_headline": cover_headline,
        "cover_badge": cover_badge,
        "scenes": scenes,
    }


def _build_ranking_top5_short(animals: list[dict[str, Any]], catalog: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a Ranking Top 5 Unique Animal Voices Short with pinned #1-#5 ladder."""
    cat_map = {a["id"]: a for a in catalog}
    pool_5 = list(animals[:5])
    if len(pool_5) < 5:
        for vid_id in VOCAL_STARS:
            if vid_id in cat_map and all(x["id"] != vid_id for x in pool_5):
                pool_5.append(cat_map[vid_id])
            if len(pool_5) >= 5:
                break
    ordered = _reorder_boss_last(pool_5[:5])  # Index 4 = #1 Shock Star!
    # Map rank 5 -> 1 in presentation order (5, 4, 3, 2, 1)
    by_rank = {5: ordered[0], 4: ordered[1], 3: ordered[2], 2: ordered[3], 1: ordered[4]}
    scenes: list[dict[str, Any]] = []

    for rank_pos in (5, 4, 3, 2, 1):
        an = by_rank[rank_pos]
        rank_list = []
        for r in (1, 2, 3, 4, 5):
            is_rev = r >= rank_pos
            rank_list.append({
                "rank": r,
                "label": by_rank[r]["name"] if is_rev else "???",
                "active": r == rank_pos,
                "revealed": is_rev,
            })
        if rank_pos == 5:
            narr = f"Ranking the 5 craziest animal voices! Number 5, the {an['name']}—listen!"
        elif rank_pos == 1:
            narr = f"Number one! The {an['name']}—{an['direct_aeo_answer']}"
        else:
            narr = f"Number {rank_pos}, the {an['name']}! {an['direct_aeo_answer']}"
        scenes.append({
            "id": f"rank_{rank_pos}",
            "visual_mode": "ranking_top5",
            "animal_id": an["id"],
            "animal_name": an["name"],
            "sound_label": f"{an['sound_word'].upper()} • {an['habitat'].upper()}",
            "badge": "SOUND RANK",
            "round_label": f"RANK #{rank_pos}",
            "rank_pos": rank_pos,
            "rank_list": rank_list,
            "play_animal_sound": True,
            "narration": narr,
            "caption_text": f"#{rank_pos}: {an['name']} — {an['sound_word']}!",
            "motion": "zoom_in" if rank_pos % 2 else "pan_right",
            "sfx": "boom_impact" if rank_pos == 1 else "pop",
        })

    top_an = by_rank[1]
    full_ranks = [{"rank": r, "label": by_rank[r]["name"], "active": r == 1, "revealed": True} for r in (1, 2, 3, 4, 5)]
    scenes.append({
        "id": "outro",
        "visual_mode": "ranking_top5",
        "animal_id": top_an["id"],
        "animal_name": top_an["name"],
        "sound_label": "COMMENT YOUR #1 BELOW!",
        "badge": "SOUND RANK",
        "round_label": "TOP 5",
        "rank_pos": 1,
        "rank_list": full_ranks,
        "narration": f"Should the {top_an['name']} stay number 1? Comment your order—starting from number 5 because...",
        "caption_text": f"Agree with #1 {top_an['name']}? Vote below!",
        "motion": "beat_bounce",
        "sfx": "cheer_applause",
    })
    return {
        "base_title": f"Ranking 5 Craziest Real Animal Voices! (#1 {top_an['name']}!) #Shorts",
        "cover_headline": "RANKING #1",
        "cover_badge": "WAIT FOR VOICE #1!",
        "scenes": scenes,
    }


def _pick_scale_episode(catalog: list[dict[str, Any]], ep_num: int, used_keys: set[str], fmt: str) -> tuple[dict[str, Any], list[tuple[dict[str, Any], float]], str]:
    cat_map = {a["id"]: a for a in catalog}
    n_want = 7 if fmt == "long" else 5
    for shift in range(len(SCALE_SERIES)):
        scfg = SCALE_SERIES[(ep_num + shift) % len(SCALE_SERIES)]
        pairs = [(cat_map[aid], val) for aid, val in scfg["items"] if aid in cat_map]
        if len(pairs) > n_want and fmt == "short":
            step = (len(pairs) - 1) / (n_want - 1)
            chosen = [pairs[int(round(i * step))] for i in range(n_want)]
        else:
            chosen = pairs[:n_want]
        ek = make_episode_key(fmt, "scale_compare", [a["id"] for a, _ in chosen], variant=scfg["key"])
        if ek not in used_keys or shift == len(SCALE_SERIES) - 1:
            return scfg, chosen, ek
    scfg = SCALE_SERIES[0]
    chosen = [(cat_map[aid], val) for aid, val in scfg["items"] if aid in cat_map][:n_want]
    return scfg, chosen, make_episode_key(fmt, "scale_compare", [a["id"] for a, _ in chosen], variant=scfg["key"])


def _build_scale_compare_short(scale_cfg: dict[str, Any], pairs: list[tuple[dict[str, Any], float]]) -> dict[str, Any]:
    """Build an Extreme Scale Comparison Short ascending from Human baseline to Apex Predator."""
    unit = scale_cfg["unit"]
    metric = scale_cfg["metric"]
    human_val = max(1.0, float(scale_cfg["human_val"]))
    human_lbl = scale_cfg["human_label"]
    n = len(pairs)
    fills = [round(0.24 + (0.76 * i / max(1, n - 1)), 2) for i in range(n)]
    scenes: list[dict[str, Any]] = []

    for idx, (an, val) in enumerate(pairs, start=1):
        val_txt = f"{int(val):,} {unit}"
        ratio = round(val / human_val, 1)
        ratio_txt = f"{ratio:g}x BASELINE" if "HUMMINGBIRD" in human_lbl else f"{ratio:g}x HUMAN"
        if idx == 1:
            narr = f"{human_lbl.lower()}. Now watch the {an['name']} hit {val_txt}!"
        elif idx == n:
            narr = f"And number one—the unstoppable {an['name']} at a shocking {val_txt}!"
        else:
            narr = f"Next up, the {an['name']} surges past {val_txt}—{ratio_txt.lower()}!"

        scenes.append({
            "id": f"scale_{idx}",
            "visual_mode": "scale_compare",
            "animal_id": an["id"],
            "animal_name": an["name"],
            "badge": f"SCALE • {metric}",
            "round_label": f"{idx} / {n}",
            "scale_metric": metric,
            "scale_value_label": val_txt,
            "scale_human_label": human_lbl,
            "scale_ratio_label": ratio_txt,
            "scale_fill_frac": fills[idx - 1],
            "play_animal_sound": idx in (1, n),
            "narration": narr,
            "caption_text": f"{an['name']}: {val_txt} ({ratio_txt})",
            "motion": "zoom_in" if idx % 2 else "pan_left",
            "sfx": "boom_impact" if idx == n else "pop",
        })

    top_an, top_val = pairs[-1]
    top_txt = f"{int(top_val):,} {unit}"
    scenes.append({
        "id": "outro",
        "visual_mode": "scale_compare",
        "animal_id": top_an["id"],
        "animal_name": top_an["name"],
        "badge": f"SCALE • {metric}",
        "round_label": "CHAMPION",
        "scale_metric": metric,
        "scale_value_label": top_txt,
        "scale_human_label": human_lbl,
        "scale_ratio_label": f"{round(top_val / human_val, 1):g}x",
        "scale_fill_frac": 1.0,
        "narration": f"That's {top_txt}! Which animal surprised you most? Drop it below while watching from {scale_cfg['human_short']} because...",
        "caption_text": f"#1 {top_an['name']} ({top_txt})! Comment below!",
        "motion": "beat_bounce",
        "sfx": "cheer_applause",
    })
    return {
        "base_title": f"{scale_cfg['title_stem']}: {scale_cfg['human_short']} to {top_an['name']}! #Shorts",
        "cover_headline": f"{top_txt}?!",
        "cover_badge": f"{scale_cfg['human_short'].upper()} VS WILD SCALE!",
        "scenes": scenes,
    }


def _build_long_tier_list(animals: list[dict[str, Any]], episode_num: int, catalog: list[dict[str, Any]]) -> dict[str, Any]:
    """Long Format 2 (~245-285s): Animal Power & Voice Tier List (D -> C -> B -> A -> S-Tier)."""
    ordered = _reorder_boss_last(animals[:10])
    tiers = ("D-TIER", "D-TIER", "C-TIER", "C-TIER", "B-TIER", "B-TIER", "A-TIER", "A-TIER", "S-TIER", "S-TIER")
    scenes: list[dict[str, Any]] = []
    s_boss = ordered[-1]

    scenes.append({
        "id": "intro",
        "visual_mode": "story_beat",
        "animal_id": s_boss["id"],
        "badge": "TIER LIST",
        "round_label": "D TO S-TIER",
        "impact_text": "WHO MAKES S-TIER?!",
        "play_animal_sound": True,
        "chapter_title": "Intro: Ranking 10 Wild Animals (D to S-Tier)",
        "narration": (
            f"Today we're ranking ten incredible wild animals from D-Tier all the way to unstoppable S-Tier! "
            f"Wait until you hear who takes the S-Tier crown—let's kick off with D-Tier!"
        ),
        "caption_text": "Ranking 10 wild legends from D-Tier to S-Tier!",
        "motion": "zoom_in",
        "sfx": "boom_impact",
    })

    for idx, an in enumerate(ordered):
        t_lbl = tiers[idx]
        t_order = ("S-TIER", "A-TIER", "B-TIER", "C-TIER", "D-TIER")
        t_idx = t_order.index(t_lbl)
        rank_list = [
            {
                "rank": ti + 1,
                "label": f"{tl}: {an['name']}" if ti == t_idx else (tl if ti > t_idx else f"{tl}: ???"),
                "active": ti == t_idx,
                "revealed": ti >= t_idx,
            }
            for ti, tl in enumerate(t_order)
        ]
        sp = _get_real_specs(an)
        scenes.append({
            "id": f"tier_{idx + 1:02d}_voice",
            "visual_mode": "ranking_top5",
            "animal_id": an["id"],
            "animal_name": an["name"],
            "sound_label": f"{t_lbl} • {an['sound_word'].upper()}",
            "badge": "TIER LIST",
            "round_label": t_lbl,
            "rank_list": rank_list,
            "play_animal_sound": True,
            "chapter_title": f"{t_lbl}: {an['name']} ({an['sound_word']})",
            "narration": f"Landing in {t_lbl} is the {an['name']}! Listen to its real voice—{an['direct_aeo_answer']}",
            "caption_text": f"{t_lbl}: {an['name']} — {an['direct_aeo_answer']}",
            "motion": ("zoom_in", "pan_right", "zoom_out", "pan_left")[idx % 4],
            "sfx": "boom_impact" if t_lbl == "S-TIER" else "pop",
        })
        scenes.append({
            "id": f"tier_{idx + 1:02d}_fact",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": t_lbl,
            "round_label": f"#{idx + 1} / 10",
            "impact_text": sp["bite_label"],
            "narration": f"Why {t_lbl}? {an['fun_fact']} Clocked at {sp['speed_label']} with {sp['weapon']} in the {an['habitat']}!",
            "caption_text": f"{an['name']} ({sp['speed_label']}): {an['fun_fact']}",
            "motion": ("pan_left", "zoom_out", "zoom_in", "pan_right")[idx % 4],
            "sfx": "riser" if t_lbl == "S-TIER" else "reveal_ding",
        })

    scenes.append({
        "id": "outro",
        "visual_mode": "story_beat",
        "animal_id": s_boss["id"],
        "badge": "FINAL VERDICT",
        "round_label": "S-TIER CROWN",
        "impact_text": f"{s_boss['name'].upper()} = S!",
        "chapter_title": "Final Tier List & Your Ranking",
        "narration": (
            f"The {s_boss['name']} locks down our top S-Tier spot! Which animal would you move higher or lower? "
            "Drop your tier list in the comments and subscribe for tomorrow's challenge!"
        ),
        "caption_text": f"Agree with S-Tier {s_boss['name']}? Comment your ranking!",
        "motion": "beat_bounce",
        "sfx": "cheer_applause",
    })
    return {
        "base_title": f"Animal Power & Sound Tier List: D-Tier to S-Tier! ({s_boss['name']})",
        "cover_headline": "S-TIER BEAST?!",
        "cover_badge": "WHO MAKES S-TIER?",
        "scenes": scenes,
    }


def _build_long_scale_compare(scale_cfg: dict[str, Any], pairs: list[tuple[dict[str, Any], float]], catalog: list[dict[str, Any]]) -> dict[str, Any]:
    """Long Format 3 (~245-285s): Extreme Scale Comparison from Human Baseline to #1 + Real Fight Break."""
    unit = scale_cfg["unit"]
    metric = scale_cfg["metric"]
    human_val = max(1.0, float(scale_cfg["human_val"]))
    human_lbl = scale_cfg["human_label"]
    n = len(pairs)
    fills = [round(0.18 + (0.82 * i / max(1, n - 1)), 2) for i in range(n)]
    top_an, top_val = pairs[-1]
    scenes: list[dict[str, Any]] = []

    scenes.append({
        "id": "intro",
        "visual_mode": "scale_compare",
        "animal_id": top_an["id"],
        "animal_name": top_an["name"],
        "badge": f"SCALE • {metric}",
        "round_label": "FULL SCALE",
        "scale_metric": metric,
        "scale_value_label": f"{int(top_val):,} {unit}",
        "scale_human_label": human_lbl,
        "scale_ratio_label": "CAN ANYTHING BEAT THIS?",
        "scale_fill_frac": 1.0,
        "play_animal_sound": True,
        "chapter_title": f"Intro: {scale_cfg['title_stem']} From {scale_cfg['human_short']} to #1",
        "narration": (
            f"{human_lbl.lower()}. Seems tough—until nature shows up! Today we're climbing the real scale of {metric.lower()} "
            f"all the way to an astonishing {int(top_val):,} {unit}. Step one starts right now!"
        ),
        "caption_text": f"Climbing {scale_cfg['title_stem']} from {scale_cfg['human_short']} to {int(top_val):,} {unit}!",
        "motion": "zoom_in",
        "sfx": "boom_impact",
    })

    for idx, (an, val) in enumerate(pairs, start=1):
        val_txt = f"{int(val):,} {unit}"
        ratio = round(val / human_val, 1)
        ratio_txt = f"{ratio:g}x BASELINE" if "HUMMINGBIRD" in human_lbl else f"{ratio:g}x HUMAN"
        scenes.append({
            "id": f"scale_{idx:02d}_bar",
            "visual_mode": "scale_compare",
            "animal_id": an["id"],
            "animal_name": an["name"],
            "badge": f"RANK #{n - idx + 1}",
            "round_label": f"STEP {idx} / {n}",
            "scale_metric": metric,
            "scale_value_label": val_txt,
            "scale_human_label": human_lbl,
            "scale_ratio_label": ratio_txt,
            "scale_fill_frac": fills[idx - 1],
            "play_animal_sound": True,
            "chapter_title": f"#{n - idx + 1}: {an['name']} ({val_txt})",
            "narration": f"At number {n - idx + 1}, the {an['name']} clocks {val_txt}—{ratio_txt.lower()}!",
            "caption_text": f"{an['name']}: {val_txt} ({ratio_txt})",
            "motion": "zoom_in" if idx % 2 else "pan_right",
            "sfx": "boom_impact" if idx == n else "pop",
        })
        scenes.append({
            "id": f"scale_{idx:02d}_why",
            "visual_mode": "story_beat",
            "animal_id": an["id"],
            "badge": an["name"].upper(),
            "round_label": val_txt,
            "impact_text": ratio_txt,
            "narration": f"How does it do it? {an['fun_fact']} Plus: {an['direct_aeo_answer']}",
            "caption_text": f"{an['fun_fact']}",
            "motion": "pan_left" if idx % 2 else "zoom_out",
            "sfx": "riser" if idx == n else "reveal_ding",
        })

        if idx == n // 2 and n >= 5:
            va, vb = pairs[idx - 1][0], pairs[idx][0]
            sa, sb = _get_real_specs(va), _get_real_specs(vb)
            mw = max(sa["weight_num"], sb["weight_num"], 1)
            mb = max(sa["bite_num"], sb["bite_num"], 1)
            ms = max(sa["speed_num"], sb["speed_num"], 1)
            scenes.append({
                "id": "mid_vs",
                "visual_mode": "showdown",
                "animal_id": va["id"],
                "animal_b_id": vb["id"],
                "name_a": va["name"],
                "name_b": vb["name"],
                "badge": "REAL FIGHT BREAK",
                "round_label": "HALFTIME",
                "bait_banner": "WHO WINS HEAD-TO-HEAD?",
                "chapter_title": f"Mid-Episode Real Fight: {va['name']} vs {vb['name']}",
                "stats_compare": [
                    ("WEIGHT", max(12, int(sa["weight_num"] / mw * 96)), max(12, int(sb["weight_num"] / mw * 96)), sa["weight_label"], sb["weight_label"]),
                    ("BITE FORCE", max(12, int(sa["bite_num"] / mb * 96)), max(12, int(sb["bite_num"] / mb * 96)), sa["bite_label"], sb["bite_label"]),
                    ("TOP SPEED", max(12, int(sa["speed_num"] / ms * 96)), max(12, int(sb["speed_num"] / ms * 96)), sa["speed_label"], sb["speed_label"]),
                ],
                "narration": f"Quick halftime fight! {va['name']} versus {vb['name']}—drop your winner before we reveal the final heavyweights!",
                "caption_text": f"{va['name']} vs {vb['name']} — Comment your winner!",
                "sfx": "vs_clash",
            })

    top_txt = f"{int(top_val):,} {unit}"
    scenes.append({
        "id": "outro",
        "visual_mode": "scale_compare",
        "animal_id": top_an["id"],
        "animal_name": top_an["name"],
        "badge": "CHAMPION",
        "round_label": "#1 APEX",
        "scale_metric": metric,
        "scale_value_label": top_txt,
        "scale_human_label": human_lbl,
        "scale_ratio_label": f"{round(top_val / human_val, 1):g}x",
        "scale_fill_frac": 1.0,
        "chapter_title": f"#1 Champion: {top_an['name']} ({top_txt})",
        "narration": (
            f"And the {top_an['name']} claims #1 at {top_txt}! Which scale should we compare next—lifespans, speed, or bite force? "
            "Comment below and subscribe!"
        ),
        "caption_text": f"#1 {top_an['name']} ({top_txt})! Suggest the next scale below!",
        "motion": "beat_bounce",
        "sfx": "cheer_applause",
    })
    return {
        "base_title": f"{scale_cfg['title_stem']}: {scale_cfg['human_short']} to {top_an['name']} ({top_txt})",
        "cover_headline": f"{top_txt}?!",
        "cover_badge": f"{scale_cfg['human_short'].upper()} TO #1!",
        "scenes": scenes,
    }


def _build_long_plan(animals: list[dict[str, Any]], episode_num: int, catalog: list[dict[str, Any]]) -> dict[str, Any]:
    """Create a 3-Act 4-5 min 16:9 Episode: Cold Open + 10 Escalating Quiz Rounds + Story Interrupt + Real Fight."""
    ordered_animals = _reorder_boss_last(animals[:10])
    n_rounds = len(ordered_animals)
    scenes: list[dict[str, Any]] = []
    boss_an = ordered_animals[-1]

    # Cold Open with Round 10 teaser sound
    scenes.append({
        "id": "intro",
        "visual_mode": "animal_beats",
        "animal_id": boss_an["id"],
        "animal_name": "CAN YOU SURVIVE?",
        "sound_label": f"ACT 1 EASY • ACT 2 TRICKY • ACT 3 IMPOSSIBLE",
        "badge": "3-ACT QUIZ",
        "round_label": "COLD OPEN",
        "play_animal_sound": True,
        "panel_title": "3-ACT CHALLENGE",
        "panel_chips": [
            ("ACT 1", "Rounds 1-4 Easy"),
            ("ACT 2", "Rounds 5-8 Tricky"),
            ("ACT 3", "Rounds 9-10 Boss"),
        ],
        "chapter_title": "Cold Open: Wait Until Round 10",
        "narration": (
            f"99% of people fail Act Three today—wait until you hear Round {n_rounds}! "
            "Pick A, B, or C before the clock hits zero. Keep score—Act One starts right now!"
        ),
        "caption_text": f"Can you beat all 3 Acts & {n_rounds} real wildlife voices? Act 1 starts NOW!",
        "motion": "zoom_in",
        "sfx": "boom_impact",
    })

    for idx, an in enumerate(ordered_animals, start=1):
        act_lbl = "ACT 1: EASY" if idx <= 4 else ("ACT 2: TRICKY" if idx <= 8 else "ACT 3: IMPOSSIBLE!")
        is_boss = idx >= 9
        choices, corr_ltr = _make_abc_choices(an, catalog, f"long_v4_{episode_num}_{an['id']}_{idx}")
        scenes.append({
            "id": f"round_{idx:02d}_guess",
            "visual_mode": "quiz_guess",
            "animal_id": an["id"],
            "choices": choices,
            "correct_letter": corr_ltr,
            "badge": act_lbl,
            "round_label": f"ROUND {idx} / {n_rounds}",
            "clue": an["clue"],
            "bait_banner": "99% MISS THIS FINAL BOSS!" if idx == n_rounds else ("ACT 3 IMPOSSIBLE LEVEL!" if idx == 9 else ""),
            "play_animal_sound": True,
            "countdown_sec": 3.8,
            "panel_title": f"ROUND {idx}",
            "panel_chips": [
                ("HABITAT", an["habitat"]),
                ("LEVEL", act_lbl.split(":")[-1].strip()),
                ("TIMER", "4 Seconds"),
            ],
            "chapter_title": f"Round {idx} ({act_lbl}): Mystery Sound",
            "narration": (
                f"Impossible final round {idx}! Which animal makes this shocking voice—A, B, or C?"
                if is_boss
                else f"Round {idx}—{act_lbl.split(':')[-1].strip()} level! Is this A, B, or C?"
            ),
            "caption_text": f"Round {idx} ({act_lbl}): {an['clue']}",
            "sfx": "drum_roll" if is_boss else "tick",
        })
        scenes.append({
            "id": f"round_{idx:02d}_reveal",
            "visual_mode": "quiz_reveal",
            "animal_id": an["id"],
            "animal_name": an["name"],
            "correct_letter": corr_ltr,
            "sound_label": f"{an['sound_word'].upper()} • {an['top_speed_label'].upper()}",
            "badge": "REVEALED!",
            "round_label": f"ROUND {idx} / {n_rounds}",
            "panel_title": an["name"],
            "panel_chips": [
                ("REAL SOUND", an["sound_word"]),
                ("TOP SPEED", an["top_speed_label"]),
                ("HABITAT", an["habitat"]),
            ],
            "narration": f"Answer {corr_ltr}—the {an['name']}! {an['direct_aeo_answer']}",
            "caption_text": f"Answer {corr_ltr}: {an['name']} — {an['direct_aeo_answer']}",
            "motion": ("zoom_in", "pan_right", "zoom_out", "pan_left")[idx % 4],
            "sfx": "cheer_applause" if idx == n_rounds else "reveal_ding",
        })

        # Pattern Interrupt #1 after Round 4: Wild Myth-Buster Mini-Story
        if idx == 4:
            story_an = ordered_animals[3]
            scenes.append({
                "id": "story_interlude",
                "visual_mode": "story_beat",
                "animal_id": story_an["id"],
                "badge": "WILD SECRET BREAK",
                "round_label": "ACT 1 BONUS",
                "impact_text": "HOLLYWOOD LIED?!",
                "chapter_title": f"Wild Secret Break: {story_an['name']}",
                "panel_title": f"{story_an['name'].upper()} SECRET",
                "panel_chips": [
                    ("HABITAT", story_an["habitat"]),
                    ("TOP SPEED", story_an["top_speed_label"]),
                    ("FACT", story_an["sound_word"]),
                ],
                "narration": (
                    f"Quick wild secret before Act Two! {story_an['fun_fact']} "
                    f"Tap like if you nailed at least three in Act One—now let's turn up the heat in Act Two!"
                ),
                "caption_text": f"Wild Secret: {story_an['fun_fact']} — Act 2 starts next!",
                "motion": "zoom_in",
                "sfx": "boom_impact",
            })

        # Pattern Interrupt #2 after Round 8: Halftime Real Fight Breakdown (Real Units!)
        if idx == 8:
            va, vb = ordered_animals[6], ordered_animals[7]
            sa, sb = _get_real_specs(va), _get_real_specs(vb)
            mw = max(sa["weight_num"], sb["weight_num"], 1)
            mb = max(sa["bite_num"], sb["bite_num"], 1)
            ms = max(sa["speed_num"], sb["speed_num"], 1)
            stats_cmp = [
                ("WEIGHT", max(12, int(sa["weight_num"] / mw * 96)), max(12, int(sb["weight_num"] / mw * 96)), sa["weight_label"], sb["weight_label"]),
                ("BITE FORCE", max(12, int(sa["bite_num"] / mb * 96)), max(12, int(sb["bite_num"] / mb * 96)), sa["bite_label"], sb["bite_label"]),
                ("TOP SPEED", max(12, int(sa["speed_num"] / ms * 96)), max(12, int(sb["speed_num"] / ms * 96)), sa["speed_label"], sb["speed_label"]),
            ]
            win_name = va["name"] if (sa["weight_num"] + sa["bite_num"]) >= (sb["weight_num"] + sb["bite_num"]) else vb["name"]
            scenes.append({
                "id": "halftime_vs",
                "visual_mode": "showdown",
                "animal_id": va["id"],
                "animal_b_id": vb["id"],
                "name_a": va["name"],
                "name_b": vb["name"],
                "badge": "REAL FIGHT BREAKDOWN",
                "round_label": "BEFORE ACT 3",
                "bait_banner": "COMMENT WHO WINS THIS FIGHT!",
                "chapter_title": f"Real Fight Breakdown: {va['name']} vs {vb['name']}",
                "stats_compare": stats_cmp,
                "winner_name": win_name,
                "narration": (
                    f"Real fight showdown before Act Three! {va['name']} at {sa['weight_label']} and {sa['bite_label']} "
                    f"versus {vb['name']} at {sb['weight_label']} and {sb['bite_label']}! "
                    f"Who wins in the wild? Comment now—and get ready for Impossible Act Three!"
                ),
                "caption_text": f"Real Fight: {va['name']} ({sa['bite_label']}) vs {vb['name']} ({sb['bite_label']})!",
                "sfx": "vs_clash",
            })

    scenes.append({
        "id": "outro",
        "visual_mode": "story_beat",
        "animal_id": boss_an["id"],
        "badge": "FINAL RANK",
        "round_label": f"{n_rounds} ROUNDS DONE",
        "impact_text": "DROP YOUR SCORE!",
        "panel_title": "YOUR RANK",
        "panel_chips": [
            ("9-10 / 10", "WILDLIFE LEGEND"),
            ("6-8 / 10", "PRO TRACKER"),
            ("0-5 / 10", "ROOKIE"),
        ],
        "chapter_title": "Final Score & Your Rank",
        "narration": (
            f"All 3 Acts complete! Comment your final score out of {n_rounds} below—did you hit Wildlife Legend rank? "
            "Subscribe for brand new animal secrets and impossible sound tests every day!"
        ),
        "caption_text": f"Comment your score out of {n_rounds}! Subscribe for daily challenges!",
        "motion": "beat_bounce",
        "sfx": "cheer_applause",
    })

    featured_names = ", ".join(a["name"] for a in ordered_animals[:3])
    base_title = f"99% Fail Act 3! {n_rounds} Real Animal Sounds (Easy to Impossible)"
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
    lead_facts = " ".join(a["direct_aeo_answer"] for a in animals[:2])
    a0_name = animals[0]["name"]
    a0_plural = f"{a0_name}es" if a0_name.lower().endswith(("s", "x", "ch", "sh")) else f"{a0_name}s"
    lines: list[str] = [
        f"What wild secrets and real sounds do {a0_plural} actually hide? {lead_facts}",
        "",
        f"Welcome to {CHANNEL_NAME} ({CHANNEL_HANDLE}) — astonishing real wildlife secrets, head-to-head real animal fights, and impossible animal sound challenges for curious minds!",
        "",
    ]

    if fmt == "short":
        lt, lurl = get_recent_uploaded_long_url()
        if lurl:
            lines.extend([f"🎬 Watch the Full 3-Act Challenge: {lt} → {lurl}", ""])

    lines.append("🐾 Featured Animals & Real Wildlife Facts:")
    for idx, an in enumerate(animals, start=1):
        if pillar == "showdown" or an.get("id") in REAL_ANIMAL_SPECS:
            sp = _get_real_specs(an)
            spec_str = f"Weight: {sp['weight_label']} | Speed: {sp['speed_label']} | Power: {sp['bite_label']}"
        else:
            spec_str = f"Habitat: {an['habitat']} | Top Speed: {an['top_speed_label']}"
        lines.append(
            f"{idx}. {an['name']} ({an['scientific_name']}) — Voice: {an['sound_word']} | "
            f"{spec_str}. {an['fun_fact']}"
        )
    lines.append("")

    if chapters:
        lines.append("⏱️ Episode Chapters:")
        for ts, ch_lbl in chapters:
            lines.append(f"{ts} {ch_lbl}")
        lines.append("")

    lines.append("❓ Quick Wildlife FAQ:")
    for an in animals[:3]:
        art = "an" if an["name"][0].lower() in "aeiou" else "a"
        lines.append(f"• What sound does {art} {an['name']} make? {an['direct_aeo_answer']}")
    lines.append("")

    lines.extend([
        f"🎵 Playlist: {PILLAR_PLAYLISTS.get(pillar, PILLAR_PLAYLISTS['sound_quiz'])}",
        "📸 Media & Audio Credits: Authentic CC0/CC-BY wildlife footage, photography & field recordings via Pexels, Pixabay, Freesound, iNaturalist, Openverse & Wikimedia Commons.",
        "",
        f"🔔 Subscribe to {CHANNEL_HANDLE} for daily wildlife secrets, real fights, and sound challenges!",
    ])

    tag_hashtag_base = [
        "#ZooBeatStudio", "#AnimalFacts", "#WildlifeSecrets", "#AnimalSounds",
        "#PetsAndAnimals", "#AnimalShowdown" if pillar == "showdown" else "#WildlifeQuiz",
    ]
    if fmt == "short":
        tag_hashtag_base.append("#Shorts")
    lines.append(" ".join(tag_hashtag_base))

    raw_tags = [
        "ZooBeat Studio", "weird animal facts", "cute but deadly animals", "real animal sounds",
        "animal sound quiz", "wildlife secrets", "who would win animal fight",
        "spot the hidden animal", "pets and animals", "wildlife trivia",
    ]
    for an in animals[:6]:
        raw_tags.append(an["name"].lower())
        raw_tags.append(f"{an['name'].lower()} facts")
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
        "🐾 Did that last twist surprise you? Drop your take + nominate tomorrow's wild animal below!"
    )
    return _strip_ai_cliches("\n".join(lines)), clean_tags, _strip_ai_cliches(pinned_comment)


def _apply_gemini_v4_polish(
    fmt: str,
    pillar: str,
    ep_num: int,
    ep_theme: str,
    story_angle: str,
    animals: list[dict[str, Any]],
    draft: dict[str, Any],
    title: str,
    cover_headline: str,
    cover_badge: str,
    story_premise: str = "",
    subformat: str = "auto",
) -> tuple[str, str, str, str | None]:
    """Single-call Gemini viral copy polish tailored cleanly per pillar & subformat."""
    animal_briefs = [{"id": a["id"], "name": a["name"], "sound": a["sound_word"], "fact": a["fun_fact"], "aeo": a["direct_aeo_answer"]} for a in animals[:10]]
    premise_line = (
        f"MANDATORY VIRAL PREMISE (build the entire hook, beats & payoff around this verified real-world curiosity angle): {story_premise}\n"
        if story_premise
        else ""
    )
    common_header = (
        f"You are a viral YouTube Shorts & Wildlife Storyteller for '{CHANNEL_NAME}' "
        f"(style: Zack D. Films / Casual Geographic / Nature Lens — punchy, conversational, zero textbook phrasing, "
        f"General Audience family-friendly: STRICTLY NEVER use words kids, baby, toddler, preschool, nursery, children).\n"
        f"Episode #{ep_num} | Theme: '{ep_theme}' | Format: {fmt.upper()} | Pillar: {pillar} | Subformat: {subformat}.\n"
        f"Animals: {json.dumps(animal_briefs)}. Draft title: '{title}'.\n"
        f"{premise_line}"
        "Always return strict JSON with common keys:\n"
        "- `title`: high-CTR curiosity title (<= 66 chars, end with '#Shorts' ONLY if format is SHORT)\n"
        "- `cover_headline`: 2-3 ULTRA-SIMPLE Grade-3 shock words ALL-CAPS <= 14 chars (e.g. '99% FAIL!', 'RANKING #1', '19,000 PSI?!', 'REAL FIGHT!!', 'HOLLYWOOD LIED'). NEVER use words like MIMIC, ODYSSEY, SYMPHONY, TRIVIA.\n"
        "- `cover_sub_bait`: 3-5 clear words ALL-CAPS <= 22 chars.\n"
        "- `pinned_comment`: 1 debate/curiosity question <= 135 chars.\n"
    )

    if fmt == "short" and subformat == "ranking_top5":
        ranked_names = [sc.get("animal_name", "") for sc in draft["scenes"][:5]]
        spec_prompt = (
            f"Countdown Top 5 order (#5 down to #1): {ranked_names}.\n"
            "Also return:\n"
            "- `rank_lines`: list of 5 punchy 12-word lines (#5 first, building suspense to #1!)\n"
            "- `outro_line`: 14-word debate question + unfinished 'because...' seamless loop back to #5."
        )
    elif fmt == "short" and subformat == "scale_compare":
        milestones = [f"{sc.get('animal_name', '')} ({sc.get('scale_value_label', '')})" for sc in draft["scenes"][:-1]]
        spec_prompt = (
            f"Ascending scale milestones: {milestones}.\n"
            "Also return:\n"
            "- `scale_lines`: list of punchy 11-word lines (one per milestone above, using the EXACT stat values!)\n"
            "- `outro_line`: 14-word shock reaction + comment CTA + seamless loop back to step 1."
        )
    elif fmt == "short" and pillar == "animal_beats":
        spec_prompt = (
            f"Story angle: '{story_angle}'. Write a jaw-dropping 6-beat single-animal micro-story (`story_beats`: list of 6 objects `{{\"narration\": str, \"impact_text\": str}}`):\n"
            "- Beat 1: Scroll-stopping paradox hook (<= 15 words, zero 'welcome'/'turn up sound')\n"
            "- Beat 2: Setup leading directly into the animal's real voice (`impact_text`: 2-3 ALL-CAPS words)\n"
            "- Beat 3: Biological superpower or shocking stat (<= 16 words)\n"
            "- Beat 4: Unexpected twist nobody guesses (<= 16 words)\n"
            "- Beat 5: Wild payoff conclusion (<= 15 words)\n"
            "- Beat 6 (Outro): Comment question + unfinished 'because...' / 'before...' seamless loop back to Beat 1 (<= 15 words, `impact_text`: 'COMMENT BELOW!')."
        )
    elif fmt == "short" and pillar == "showdown":
        sa, sb = _get_real_specs(animals[0]), _get_real_specs(animals[1])
        spec_prompt = (
            f"Fighters: {animals[0]['name']} ({sa['weight_label']}, {sa['bite_label']}, {sa['speed_label']}, {sa['weapon']}) VS "
            f"{animals[1]['name']} ({sb['weight_label']}, {sb['bite_label']}, {sb['speed_label']}, {sb['weapon']}).\n"
            "Also return:\n"
            "- `intro_line`: instant 10-word fight hook asking viewers to lock their pick\n"
            "- `round_lines`: list of 3 punchy 12-word play-by-play lines (Round 1 Weight, Round 2 Bite/Weapon, Round 3 Speed/Tactics using the EXACT numbers above!)\n"
            "- `winner_line`: dramatic 15-word verdict naming the realistic winner + debate question + seamless loop tail."
        )
    else:
        spec_prompt = (
            "Also return:\n"
            "- `hook_narration`: urgent 13-word cold-open line (NO 'welcome to', NO 'turn up volume')\n"
            "- `outro_narration`: 15-word score/comment CTA with a seamless loop bridge\n"
            "- `animal_facts`: object mapping each animal `id` to `{\"fresh_fact\": \"<= 15 surprising words\", \"fresh_clue\": \"<= 11 crisp riddle words\"}`."
        )

    gem = _call_gemini_json(common_header + spec_prompt, timeout=28)
    fancy_ban = ("mimic", "odyssey", "symphony", "trivia", "sonic", "enigma", "chronicle")
    custom_pinned: str | None = None
    if not gem:
        return title, cover_headline, cover_badge, custom_pinned

    cand_t = _strip_ai_cliches(str(gem.get("title", ""))).strip()
    if 22 <= len(cand_t) <= 82:
        if fmt == "short" and "#shorts" not in cand_t.lower():
            cand_t = f"{cand_t[:60].strip()} #Shorts"
        elif fmt == "long":
            cand_t = re.sub(r"#shorts\b", "", cand_t, flags=re.IGNORECASE).strip()
        title = cand_t

    cand_hl = _strip_ai_cliches(str(gem.get("cover_headline", ""))).strip()
    if 4 <= len(cand_hl) <= 18 and len(cand_hl.split()) <= 4 and not any(fw in cand_hl.lower() for fw in fancy_ban):
        cover_headline = cand_hl.upper()
    cand_sb = _strip_ai_cliches(str(gem.get("cover_sub_bait", ""))).strip()
    if 6 <= len(cand_sb) <= 24 and len(cand_sb.split()) <= 6 and not any(fw in cand_sb.lower() for fw in fancy_ban):
        cover_badge = cand_sb.upper()

    pc = _strip_ai_cliches(str(gem.get("pinned_comment", ""))).strip()
    if 12 <= len(pc) <= 180:
        custom_pinned = pc

    scenes = draft["scenes"]
    if fmt == "short" and subformat == "ranking_top5":
        rls = gem.get("rank_lines")
        ol = _strip_ai_cliches(str(gem.get("outro_line", ""))).strip()
        if isinstance(rls, list) and len(rls) >= 5:
            for sc, r_line in zip(scenes[:5], rls[:5]):
                rt = _strip_ai_cliches(str(r_line)).strip()
                if 14 <= len(rt) <= 135 and len(rt.split()) <= 20:
                    sc["narration"] = rt
        if 16 <= len(ol) <= 135 and len(ol.split()) <= 20:
            scenes[-1]["narration"] = ol
    elif fmt == "short" and subformat == "scale_compare":
        sls = gem.get("scale_lines")
        ol = _strip_ai_cliches(str(gem.get("outro_line", ""))).strip()
        if isinstance(sls, list) and len(sls) >= len(scenes) - 1:
            for sc, s_line in zip(scenes[:-1], sls[: len(scenes) - 1]):
                st = _strip_ai_cliches(str(s_line)).strip()
                if 14 <= len(st) <= 135 and len(st.split()) <= 20:
                    sc["narration"] = st
        if 16 <= len(ol) <= 135 and len(ol.split()) <= 20:
            scenes[-1]["narration"] = ol
    elif fmt == "short" and pillar == "animal_beats":
        sb_list = gem.get("story_beats")
        if isinstance(sb_list, list) and len(sb_list) >= 6:
            for sc, item in zip(scenes, sb_list[:6]):
                if not isinstance(item, dict):
                    continue
                n_txt = _strip_ai_cliches(str(item.get("narration", ""))).strip()
                imp_txt = _strip_ai_cliches(str(item.get("impact_text", ""))).strip().upper()
                if 16 <= len(n_txt) <= 135 and len(n_txt.split()) <= 20:
                    sc["narration"] = n_txt
                    sc["caption_text"] = n_txt
                if 3 <= len(imp_txt) <= 26 and len(imp_txt.split()) <= 4:
                    sc["impact_text"] = imp_txt
    elif fmt == "short" and pillar == "showdown":
        il = _strip_ai_cliches(str(gem.get("intro_line", ""))).strip()
        rls = gem.get("round_lines")
        wl = _strip_ai_cliches(str(gem.get("winner_line", ""))).strip()
        if 18 <= len(il) <= 130 and len(il.split()) <= 19:
            scenes[0]["narration"] = il
            scenes[0]["caption_text"] = il
        if isinstance(rls, list) and len(rls) >= 3:
            for sc, r_line in zip(scenes[1:4], rls[:3]):
                rt = _strip_ai_cliches(str(r_line)).strip()
                if 18 <= len(rt) <= 135 and len(rt.split()) <= 20:
                    sc["narration"] = rt
        if 18 <= len(wl) <= 145 and len(wl.split()) <= 22:
            scenes[-1]["narration"] = wl
            scenes[-1]["caption_text"] = wl
    else:
        hook_n = _strip_ai_cliches(str(gem.get("hook_narration", ""))).strip()
        outro_n = _strip_ai_cliches(str(gem.get("outro_narration", ""))).strip()
        af_raw = gem.get("animal_facts") if isinstance(gem.get("animal_facts"), dict) else {}
        an_map = {a["id"]: a for a in animals}
        for sc in scenes:
            sid = sc.get("id", "")
            vm = sc.get("visual_mode", "")
            aid = sc.get("animal_id", "")
            if sid in ("intro",) and 20 <= len(hook_n) <= 150 and len(hook_n.split()) <= 24:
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
                elif vm == "quiz_reveal" and 18 <= len(f_fact) <= 145:
                    corr_ltr = sc.get("correct_letter", "A")
                    sc["narration"] = f"Boom—{corr_ltr}, the {an_obj['name']}! {f_fact}"
                    sc["caption_text"] = f"Answer {corr_ltr}: {an_obj['name']} — {f_fact}"

    return title, cover_headline, cover_badge, custom_pinned


def plan_episode(
    fmt: str = "short",
    pillar: str = "sound_quiz",
    slot: int = 1,
    seed: int | None = None,
    subformat: str = "auto",
) -> Path:
    catalog = load_catalog()
    used_keys = load_used_episode_keys()
    ep_num = len(used_keys) + 1
    now = datetime.now(timezone.utc)
    if seed is None:
        seed = int(hashlib.md5(f"{now.strftime('%Y%m%d%H%M%S')}_{fmt}_{pillar}_{slot}_{subformat}".encode()).hexdigest()[:8], 16)

    if fmt == "long":
        pillar = "mega_mix"
        target_sub = subformat if subformat in ("sound_quiz", "tier_list", "scale_compare") else ("sound_quiz", "tier_list", "scale_compare")[ep_num % 3]
        n_animals = 10
    else:
        if subformat != "auto":
            target_sub = subformat
        elif pillar == "sound_quiz" and ep_num % 2 == 0:
            target_sub = "ranking_top5"
        elif pillar == "showdown" and ep_num % 2 == 1:
            target_sub = "scale_compare"
        else:
            target_sub = pillar
        n_animals = 5 if target_sub in ("ranking_top5", "scale_compare") else (2 if pillar == "showdown" else (1 if pillar == "animal_beats" else 3))

    cat_map = {a["id"]: a for a in catalog}
    chosen_idea = None
    if target_sub not in ("ranking_top5", "scale_compare", "tier_list"):
        try:
            from scripts.evaluate_ideas import pop_best_evaluated_idea
            cand_idea = pop_best_evaluated_idea(fmt, pillar)
            if cand_idea and cand_idea.get("version") == 4:
                chosen_idea = cand_idea
        except Exception:
            chosen_idea = None

    story_angle = STORY_ANGLES[seed % len(STORY_ANGLES)]
    if chosen_idea and all(aid in cat_map for aid in chosen_idea.get("animal_ids", [])) and len(chosen_idea.get("animal_ids", [])) >= n_animals:
        animals = [cat_map[aid] for aid in chosen_idea["animal_ids"][:n_animals]]
        episode_key = chosen_idea["episode_key"]
        print(f"[03_plan] Picked v4 evaluated idea (score={chosen_idea.get('viral_score')}): {chosen_idea.get('polished_title') or chosen_idea.get('draft_title')}", flush=True)
        draft = _build_long_plan(animals, ep_num, catalog) if fmt == "long" else _build_short_plan(pillar, animals, catalog, story_angle=story_angle)
    elif fmt == "long" and target_sub == "scale_compare":
        scfg, pairs, episode_key = _pick_scale_episode(catalog, ep_num, used_keys, "long")
        animals = [a for a, _ in pairs]
        draft = _build_long_scale_compare(scfg, pairs, catalog)
    elif fmt == "long" and target_sub == "tier_list":
        animals, episode_key = _pick_unique_animals(catalog, fmt, pillar, 10, used_keys, seed)
        draft = _build_long_tier_list(animals, ep_num, catalog)
    elif fmt == "long":
        animals, episode_key = _pick_unique_animals(catalog, fmt, pillar, 10, used_keys, seed)
        draft = _build_long_plan(animals, ep_num, catalog)
    elif target_sub == "ranking_top5":
        animals, raw_ek = _pick_unique_animals(catalog, fmt, "sound_quiz", 5, used_keys, seed)
        episode_key = make_episode_key("short", "ranking_top5", [a["id"] for a in animals])
        draft = _build_ranking_top5_short(animals, catalog)
    elif target_sub == "scale_compare":
        scfg, pairs, episode_key = _pick_scale_episode(catalog, ep_num, used_keys, "short")
        animals = [a for a, _ in pairs]
        draft = _build_scale_compare_short(scfg, pairs)
    elif pillar == "animal_beats":
        animals, episode_key, story_angle = _pick_story_star(catalog, fmt, pillar, used_keys, seed)
        draft = _build_short_plan(pillar, animals, catalog, story_angle=story_angle)
    elif pillar == "showdown":
        animals, episode_key = _pick_epic_matchup(catalog, fmt, pillar, used_keys, seed)
        draft = _build_short_plan(pillar, animals, catalog, story_angle=story_angle)
    else:
        animals, episode_key = _pick_unique_animals(catalog, fmt, pillar, n_animals, used_keys, seed)
        draft = _build_short_plan(pillar, animals, catalog, story_angle=story_angle)

    title = (chosen_idea.get("polished_title") if chosen_idea else None) or draft["base_title"]
    cover_headline = (chosen_idea.get("shock_hook") if chosen_idea else None) or draft["cover_headline"]
    cover_badge = (chosen_idea.get("cover_sub_bait") if chosen_idea else None) or draft["cover_badge"]
    story_premise = str(chosen_idea.get("story_premise") or "").strip() if chosen_idea else ""
    ep_theme = EPISODE_THEMES[(ep_num + seed) % len(EPISODE_THEMES)]

    title, cover_headline, cover_badge, custom_pinned = _apply_gemini_v4_polish(
        fmt, pillar, ep_num, ep_theme, story_angle, animals, draft, title, cover_headline, cover_badge,
        story_premise=story_premise, subformat=target_sub,
    )

    description, tags, pinned_comment = build_seo_aeo_description(title, fmt, pillar, animals)
    if custom_pinned:
        pinned_comment = custom_pinned

    job_id = f"{now.strftime('%Y%m%d_%H%M%S')}_{fmt}_s{slot}_{pillar}_{episode_key[:6]}"
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    plan = {
        "job_id": job_id,
        "episode_key": episode_key,
        "format": fmt,
        "pillar": pillar,
        "subformat": target_sub,
        "slot": slot,
        "story_angle": story_angle if pillar == "animal_beats" else "",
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
    print(f"[01_plan] Created job ({target_sub}): {job_dir.name} | Title: {title}", flush=True)
    return job_dir


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--format", choices=["short", "long"], default="short")
    ap.add_argument("--pillar", choices=["sound_quiz", "animal_beats", "showdown", "hidden_spot", "mega_mix"], default="sound_quiz")
    ap.add_argument("--slot", type=int, default=1)
    ap.add_argument("--subformat", choices=["auto", "ranking_top5", "scale_compare", "tier_list", "sound_quiz", "showdown"], default="auto")
    args = ap.parse_args()
    plan_episode(fmt=args.format, pillar=args.pillar, slot=args.slot, subformat=args.subformat)
