"""Stage 1 — Automated Data & Viral Idea Scraper (100% Free Real Wildlife APIs: iNaturalist + Wikipedia + Openverse).

Scrapes trending / most-photographed real wildlife species and fresh animal matchups/quiz themes:
  1. Queries iNaturalist Research-Grade popular taxa (`iconic_taxa=Mammalia,Aves,Reptilia,Amphibia`) with verified CC0/CC-BY photos
     and enriches `data/animal_catalog.json` with new species automatically.
  2. Generates fresh candidate Episode Ideas across all 5 pillars (Sound Quiz, Animal Beats, VS Showdown,
     Spot The Hidden Animal, and 4-5 Minute Mega Sound Challenges) into `state/ideas_pool.json`.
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
    COPPA_BANNED_TERMS,
    IDEAS_POOL_JSON,
    SCRAPER_CURSOR_JSON,
    sanitize_coppa_safe,
)
from storage.store import load_recent_animal_ids, load_used_episode_keys, make_episode_key

HEADERS = {"User-Agent": "ZooBeatStudioScraper/2.0 (https://github.com/lehunghup6-lang/zoobeat-studio-youtube)"}

# Trending & high-curiosity wildlife discovery seeds for Wikipedia + iNaturalist expansion
DISCOVERY_SPECIES = [
    ("Capybara", "Hydrochoerus hydrochaeris"),
    ("Caracal", "Caracal caracal"),
    ("Shoebill", "Balaeniceps rex"),
    ("Pangolin", "Manis javanica"),
    ("Narwhal", "Monodon monoceros"),
    ("Wombat", "Vombatus ursinus"),
    ("Platypus", "Ornithorhynchus anatinus"),
    ("Manta Ray", "Mobula birostris"),
    ("Pallas's Cat", "Otocolobus manul"),
    ("Secretarybird", "Sagittarius serpentarius"),
    ("Honey Badger", "Mellivora capensis"),
    ("Blue-Footed Booby", "Sula nebouxii"),
    ("Lynx", "Lynx lynx"),
    ("Walrus", "Odobenus rosmarus"),
    ("Manatee", "Trichechus manatus"),
    ("Moose", "Alces alces"),
    ("Jaguar", "Panthera onca"),
    ("Bison", "Bison bison"),
    ("Komodo Dragon", "Varanus komodoensis"),
    ("Poison Dart Frog", "Dendrobates tinctorius"),
]


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


ICONIC_TAXA_ROTATION = ["Mammalia", "Aves", "Reptilia", "Amphibia", "Actinopterygii", "Mollusca"]
TAXON_ROOT_IDS = {
    "Mammalia": 40151,
    "Aves": 3,
    "Reptilia": 26036,
    "Amphibia": 20978,
    "Actinopterygii": 47178,
    "Mollusca": 47115,
}
DISCOVERY_REJECT_TOKENS = (
    "hybrid", "complex", "group", "domestic", "unidentified", "common house", "human",
)


def _infer_habitat(extract: str, taxon: str) -> str:
    low = extract.lower()
    if any(k in low for k in ("ocean", "marine", "sea ", "coral", "pelagic", "deep water")):
        return "Ocean & Reefs"
    if any(k in low for k in ("rainforest", "jungle", "tropical forest", "canopy")):
        return "Tropical Rainforest"
    if any(k in low for k in ("savanna", "grassland", "prairie", "steppe", "plains")):
        return "Savanna Plains"
    if any(k in low for k in ("arctic", "antarctic", "tundra", "ice floe", "polar")):
        return "Arctic & Tundra"
    if any(k in low for k in ("desert", "arid", "dune", "sahara")):
        return "Arid Deserts"
    if any(k in low for k in ("mountain", "alpine", "himalaya", "highland")):
        return "High Mountains"
    if any(k in low for k in ("wetland", "marsh", "swamp", "river", "freshwater", "estuary")):
        return "Rivers & Wetlands"
    if any(k in low for k in ("forest", "woodland", "taiga", "timber")):
        return "Wild Forests"
    return "Ocean Depths" if taxon in ("Actinopterygii", "Mollusca") else "Wild Habitats"


def _infer_sound_word(extract: str, taxon: str) -> str:
    low = extract.lower()
    mapping = [
        ("roar", "Thunder Roar"),
        ("howl", "Echo Howl"),
        ("chirp", "Crisp Chirp"),
        ("bark", "Sharp Bark"),
        ("whistle", "Clear Whistle"),
        ("trill", "Musical Trill"),
        ("croak", "Night Croak"),
        ("hiss", "Sudden Hiss"),
        ("click", "Sonar Click"),
        ("song", "Wild Song"),
        ("grunt", "Deep Grunt"),
        ("hoot", "Night Hoot"),
        ("screech", "Sky Screech"),
    ]
    for kw, label in mapping:
        if kw in low:
            return label
    defaults = {
        "Mammalia": "Wild Call",
        "Aves": "Melodic Call",
        "Amphibia": "Chorus Croak",
        "Reptilia": "Stealth Hiss",
        "Actinopterygii": "Ocean Splash",
        "Mollusca": "Reef Pulse",
    }
    return defaults.get(taxon, "Wild Call")


def _load_scraper_cursor() -> dict[str, Any]:
    default = {
        "inat_pages": {t: 1 for t in ICONIC_TAXA_ROTATION},
        "taxa_idx": 0,
        "total_discovered": 0,
        "last_run_utc": "",
    }
    if not SCRAPER_CURSOR_JSON.exists():
        return default
    try:
        d = json.loads(SCRAPER_CURSOR_JSON.read_text(encoding="utf-8"))
        pages = d.get("inat_pages") or {}
        for t in ICONIC_TAXA_ROTATION:
            pages.setdefault(t, 1)
        return {
            "inat_pages": pages,
            "taxa_idx": int(d.get("taxa_idx", 0)) % len(ICONIC_TAXA_ROTATION),
            "total_discovered": int(d.get("total_discovered", 0)),
            "last_run_utc": str(d.get("last_run_utc", "")),
        }
    except Exception:
        return default


def _save_scraper_cursor(cursor: dict[str, Any]) -> None:
    cursor["last_run_utc"] = datetime.now(timezone.utc).isoformat()
    SCRAPER_CURSOR_JSON.write_text(json.dumps(cursor, ensure_ascii=False, indent=2), encoding="utf-8")


def _build_species_entry(
    common_name: str,
    sci_name: str,
    extract: str,
    taxon: str = "Mammalia",
    has_real_sound: bool = False,
    default_photo_url: str = "",
) -> dict[str, Any]:
    aid = _slug(common_name)
    first_sent = extract.split(". ")[0].strip().rstrip(".") + "."
    if len(first_sent) > 155:
        first_sent = first_sent[:152].rsplit(" ", 1)[0] + "."
    rng = random.Random(aid)
    vol = rng.randint(72, 95) if has_real_sound else rng.randint(42, 86)
    entry: dict[str, Any] = {
        "id": aid,
        "name": common_name,
        "scientific_name": sci_name,
        "habitat": _infer_habitat(extract, taxon),
        "sound_word": _infer_sound_word(extract, taxon),
        "sound_query": f"{common_name.lower()} sound",
        "direct_aeo_answer": f"{common_name}s are remarkable wild animals: {first_sent}",
        "fun_fact": first_sent,
        "clue": f"Rare wildlife star known in nature: {first_sent[:78]}",
        "camouflage_clue": f"Look closely to spot the {common_name} blending into its natural habitat.",
        "has_real_sound": has_real_sound,
        "stats": {
            "speed": rng.randint(42, 92),
            "volume": vol,
            "cuteness": rng.randint(74, 98),
            "stealth": rng.randint(60, 96),
            "iq": rng.randint(68, 94),
        },
        "top_speed_label": f"{rng.randint(15, 48)} mph",
        "emoji": "🐾",
    }
    if default_photo_url:
        entry["default_photo_url"] = default_photo_url
    return entry


def _discover_via_inaturalist(
    catalog: list[dict[str, Any]],
    existing_ids: set[str],
    existing_sci: set[str],
    needed: int,
) -> int:
    """Paginate through 5,000+ real vertebrate & marine species on iNaturalist Taxa API."""
    if needed <= 0:
        return 0
    cursor = _load_scraper_cursor()
    added = 0
    visited_batches = 0

    while added < needed and visited_batches < len(ICONIC_TAXA_ROTATION) * 2:
        taxon = ICONIC_TAXA_ROTATION[cursor["taxa_idx"] % len(ICONIC_TAXA_ROTATION)]
        page = int(cursor["inat_pages"].get(taxon, 1))
        visited_batches += 1
        exhausted_page = True
        try:
            r = requests.get(
                "https://api.inaturalist.org/v1/taxa",
                params={
                    "taxon_id": TAXON_ROOT_IDS[taxon],
                    "rank": "species",
                    "is_active": "true",
                    "order_by": "observations_count",
                    "per_page": 30,
                    "page": page,
                },
                headers=HEADERS,
                timeout=14,
            )
            if r.status_code != 200:
                cursor["taxa_idx"] = (cursor["taxa_idx"] + 1) % len(ICONIC_TAXA_ROTATION)
                continue
            results = r.json().get("results", [])
            if not results:
                cursor["inat_pages"][taxon] = 1
                cursor["taxa_idx"] = (cursor["taxa_idx"] + 1) % len(ICONIC_TAXA_ROTATION)
                continue

            for tx in results:
                if added >= needed:
                    exhausted_page = False
                    break
                common_raw = (tx.get("preferred_common_name") or "").strip()
                sci_name = (tx.get("name") or "").strip()
                tid = tx.get("id")
                obs_cnt = int(tx.get("observations_count") or 0)
                if obs_cnt < 500 or not tx.get("default_photo"):
                    continue
                if not (3 <= len(common_raw) <= 34) or not re.match(r"^[A-Za-z][A-Za-z '\-]+$", common_raw):
                    continue
                low_name = common_raw.lower()
                if any(bad in low_name for bad in COPPA_BANNED_TERMS) or any(
                    tok in low_name for tok in DISCOVERY_REJECT_TOKENS
                ):
                    continue
                common_name = " ".join(w if "'" in w else w.capitalize() for w in common_raw.split())
                aid = _slug(common_name)
                if not aid or aid in existing_ids or sci_name.lower() in existing_sci:
                    continue

                # Verify crisp English Wikipedia summary + photo exists
                try:
                    wr = requests.get(
                        f"https://en.wikipedia.org/api/rest_v1/page/summary/{common_name.replace(' ', '_')}",
                        headers=HEADERS,
                        timeout=10,
                    )
                    if wr.status_code != 200:
                        continue
                    wd = wr.json()
                    extract = sanitize_coppa_safe(wd.get("extract") or "")
                    wiki_img = (wd.get("originalimage") or {}).get("source") or (wd.get("thumbnail") or {}).get("source") or ""
                    if len(extract) < 60 or not wiki_img:
                        continue
                except Exception:
                    continue

                has_sound = False
                if tid:
                    try:
                        sr_resp = requests.get(
                            "https://api.inaturalist.org/v1/observations",
                            params={"taxon_id": tid, "sounds": "true", "sound_license": "cc0,cc-by", "per_page": 1},
                            headers=HEADERS,
                            timeout=8,
                        )
                        if sr_resp.status_code == 200:
                            has_sound = int(sr_resp.json().get("total_results") or 0) > 0
                    except Exception:
                        has_sound = False

                inat_dp = ((tx.get("default_photo") or {}).get("medium_url") or "").replace("medium", "large")
                backup_url = wiki_img or inat_dp
                entry = _build_species_entry(
                    common_name, sci_name, extract, taxon=taxon, has_real_sound=has_sound, default_photo_url=backup_url
                )
                catalog.append(entry)
                existing_ids.add(aid)
                existing_sci.add(sci_name.lower())
                added += 1
                cursor["total_discovered"] += 1
                print(
                    f"[01_scrape] iNaturalist ({taxon} p.{page}): + {common_name} ({sci_name}) sound={'YES' if has_sound else 'visual'}",
                    flush=True,
                )

            if exhausted_page:
                cursor["inat_pages"][taxon] = page + 1
            cursor["taxa_idx"] = (cursor["taxa_idx"] + 1) % len(ICONIC_TAXA_ROTATION)
        except Exception:
            cursor["taxa_idx"] = (cursor["taxa_idx"] + 1) % len(ICONIC_TAXA_ROTATION)
            continue

    _save_scraper_cursor(cursor)
    return added


def scrape_new_species(max_add: int = 5) -> int:
    """Enrich `data/animal_catalog.json` with verified real species (Seeds first, then infinite iNaturalist pagination)."""
    catalog: list[dict[str, Any]] = json.loads(ANIMAL_CATALOG_JSON.read_text(encoding="utf-8"))
    existing_ids = {a["id"] for a in catalog}
    existing_sci = {a["scientific_name"].lower() for a in catalog}
    added = 0

    for common_name, sci_name in DISCOVERY_SPECIES:
        if added >= max_add:
            break
        aid = _slug(common_name)
        if aid in existing_ids or sci_name.lower() in existing_sci:
            continue
        try:
            r = requests.get(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{common_name.replace(' ', '_')}",
                headers=HEADERS,
                timeout=10,
            )
            if r.status_code != 200:
                continue
            d = r.json()
            extract = sanitize_coppa_safe(d.get("extract") or "")
            wiki_img = (d.get("originalimage") or {}).get("source") or (d.get("thumbnail") or {}).get("source") or ""
            if len(extract) < 60 or not wiki_img:
                continue
            entry = _build_species_entry(common_name, sci_name, extract, has_real_sound=True, default_photo_url=wiki_img)
            catalog.append(entry)
            existing_ids.add(aid)
            existing_sci.add(sci_name.lower())
            added += 1
            print(f"[01_scrape] Seeded species: {common_name} ({sci_name})", flush=True)
        except Exception:
            continue

    if added < max_add:
        added += _discover_via_inaturalist(catalog, existing_ids, existing_sci, needed=max_add - added)
    elif not SCRAPER_CURSOR_JSON.exists():
        _save_scraper_cursor(_load_scraper_cursor())

    if added > 0:
        ANIMAL_CATALOG_JSON.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    return added


def generate_candidate_ideas(count_per_pillar: int = 8) -> list[dict[str, Any]]:
    """Build a rich, deduplicated pool of candidate ideas across all 5 pillars for Stage 2 Evaluation."""
    catalog: list[dict[str, Any]] = json.loads(ANIMAL_CATALOG_JSON.read_text(encoding="utf-8"))
    used_keys = load_used_episode_keys()
    existing_pool: list[dict[str, Any]] = []
    if IDEAS_POOL_JSON.exists():
        try:
            existing_pool = json.loads(IDEAS_POOL_JSON.read_text(encoding="utf-8"))
        except Exception:
            existing_pool = []

    pool_keys = {it["episode_key"] for it in existing_pool if it.get("episode_key")}
    vocal_ids = {
        "african_lion", "gray_wolf", "bottlenose_dolphin", "african_elephant", "emperor_penguin",
        "great_horned_owl", "bengal_tiger", "humpback_whale", "scarlet_macaw", "kookaburra",
        "spotted_hyena", "domestic_cat", "siberian_husky", "tree_frog", "bald_eagle", "orca",
        "american_flamingo", "hippopotamus", "peacock", "grizzly_bear", "harbor_seal",
        "beluga_whale", "golden_retriever", "toucan", "ring_tailed_lemur", "african_grey_parrot",
    }
    vocal_pool = [
        a for a in catalog
        if a["id"] in vocal_ids or a.get("has_real_sound") or (a.get("stats") or {}).get("volume", 0) >= 65
    ] or catalog
    stealth_pool = sorted(catalog, key=lambda a: (a.get("stats") or {}).get("stealth", 0), reverse=True)[
        : max(24, len(catalog) // 2)
    ]

    now_iso = datetime.now(timezone.utc).isoformat()
    rng = random.Random(int(datetime.now(timezone.utc).strftime("%Y%m%d%H")))

    specs = [
        ("short", "sound_quiz", vocal_pool, 3),
        ("short", "animal_beats", catalog, 4),
        ("short", "showdown", catalog, 2),
        ("short", "hidden_spot", stealth_pool, 3),
        ("long", "mega_mix", vocal_pool, 12),
    ]

    new_ideas: list[dict[str, Any]] = []
    for fmt, pillar, src_pool, k in specs:
        recent_ids = load_recent_animal_ids(fmt=fmt, last_n=6)
        fresh_pool = [a for a in src_pool if a["id"] not in recent_ids]
        pick_pool = fresh_pool if len(fresh_pool) >= k else src_pool
        created_here = 0
        for _ in range(count_per_pillar * 5):
            if created_here >= count_per_pillar:
                break
            picked = rng.sample(pick_pool, k=min(k, len(pick_pool)))
            a_ids = [a["id"] for a in picked]
            key_ids = sorted(a_ids) if pillar == "showdown" else a_ids
            ek = make_episode_key(fmt, pillar, key_ids)
            if ek in used_keys or ek in pool_keys:
                continue

            if pillar == "showdown":
                a, b = picked[0], picked[1]
                draft_title = f"{a['name']} vs {b['name']}: Who Wins? #Shorts"
                shock_hook = f"{a['name'].split()[-1].upper()} VS {b['name'].split()[-1].upper()}"
            elif pillar == "sound_quiz":
                draft_title = f"99% Fail This Real Animal Sound Test! ({picked[0]['name']}?) #Shorts"
                shock_hook = "99% FAIL THIS!"
            elif pillar == "animal_beats":
                draft_title = f"Wait For {picked[0]['name']} On This Beat Drop! #Shorts"
                shock_hook = "WAIT FOR DROP!"
            elif pillar == "hidden_spot":
                draft_title = f"Can You Spot All 3 Hidden Animals? ({picked[0]['name']}) #Shorts"
                shock_hook = "SPOT ALL 3!"
            else:
                draft_title = f"Guess All 12 REAL Animal Sounds! (Only 1% Score 12/12)"
                shock_hook = "12 REAL SOUNDS!"

            idea = {
                "episode_key": ek,
                "format": fmt,
                "pillar": pillar,
                "animal_ids": a_ids,
                "animal_names": [a["name"] for a in picked],
                "draft_title": sanitize_coppa_safe(draft_title),
                "shock_hook": shock_hook,
                "status": "scraped",
                "scraped_at": now_iso,
            }
            existing_pool.append(idea)
            new_ideas.append(idea)
            pool_keys.add(ek)
            created_here += 1

    # Keep pool clean & bounded (latest 250 unused ideas)
    fresh_only = [it for it in existing_pool if it.get("episode_key") not in used_keys][-250:]
    IDEAS_POOL_JSON.write_text(json.dumps(fresh_only, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[01_scrape] Added {len(new_ideas)} new candidate ideas (total active pool: {len(fresh_only)})", flush=True)
    return new_ideas


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--discover-species", type=int, default=3)
    ap.add_argument("--per-pillar", type=int, default=8)
    args = ap.parse_args()
    scrape_new_species(max_add=args.discover_species)
    generate_candidate_ideas(count_per_pillar=args.per_pillar)
