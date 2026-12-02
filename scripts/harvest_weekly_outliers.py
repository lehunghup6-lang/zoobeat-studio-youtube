"""ZooBeat Studio — Weekly Self-Evolving Zero-Quota Wildlife Outlier Radar v2.

Adapted directly from `YOUTUBE_IDEA_MINING_PLAYBOOK.md` (0 YouTube Data API units):
  - Tier 1A (Watchlist RSS Radar): Scans breakout channels via public YouTube Atom RSS, computes
    exact channel median & outlier_ratio (`views / max(median, 1500)`).
  - Tier 1B (Global Unknown-Channel Discovery): Rotates 24 wildlife search queries (6/week by ISO week),
    validates breakout small/mid English channels via RSS (`>= 2.5x` or `>= 250k views`), and auto-promotes
    up to 5 fresh channels/week into `config/outlier_watchlist.json` (pruning cold channels > 48).
  - Tier 2 (Pre-YouTube Wildlife Feeds): Concurrently pulls 7 zero-rate-limit science & wildlife feeds
    (`PhysOrg_Animals`, `ScienceDaily_Animals`, `ScienceDaily_Strange`, `LiveScience`, `Smithsonian_SmartNews`,
    `AtlasObscura`, `Wikipedia_DYK`) to catch viral animal stories 1-4 weeks before YouTube competitors.
  - 4-Axis Original Synthesis + 5-Point Filter: Calls Gemini to transmute signals into 100% original
    `version: 4` ZooBeat story concepts grounded in `data/animal_catalog.json` & writes to `state/ideas_pool.json`.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import html
import json
import math
import os
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import requests

from config.settings import (
    ANIMAL_CATALOG_JSON,
    COPPA_BANNED_TERMS,
    GEMINI_MODELS,
    IDEAS_POOL_JSON,
    OUTLIER_WATCHLIST_JSON,
    WEEKLY_OUTLIERS_REPORT_JSON,
    load_gemini_keys,
    sanitize_coppa_safe,
)
from scripts.plan_episode import AI_CLICHE_BANLIST, VOCAL_STARS, _strip_ai_cliches
from storage.store import load_used_episode_keys, make_episode_key

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/134.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
RADAR_HEADERS = {
    "User-Agent": "ZooBeatStudioOutlierRadar/2.0 (https://github.com/lehunghup6-lang/zoobeat-studio-youtube)"
}
NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "m": "http://search.yahoo.com/mrss/",
}
VALID_PILLARS = ("animal_beats", "showdown", "sound_quiz", "hidden_spot", "mega_mix")
MAX_WATCHLIST_CHANNELS = 48

GLOBAL_DISCOVERY_QUERIES: list[tuple[str, str]] = [
    ("why do animals", "animal_beats"),
    ("smartest animal behavior", "animal_beats"),
    ("deep ocean creature fact", "animal_beats"),
    ("nature unwritten rule", "animal_beats"),
    ("cute but deadly animal", "animal_beats"),
    ("weird animal biology", "animal_beats"),
    ("animals that broke nature", "animal_beats"),
    ("why predators never attack", "animal_beats"),
    ("animal superpower explained", "animal_beats"),
    ("animals smarter than humans", "animal_beats"),
    ("tiny but deadly creature", "animal_beats"),
    ("why whales dolphins", "animal_beats"),
    ("real sound of animal", "sound_quiz"),
    ("scariest animal sound", "sound_quiz"),
    ("weirdest bird sound", "sound_quiz"),
    ("guess the animal sound", "sound_quiz"),
    ("who would win animal fight", "showdown"),
    ("strongest bite force animal", "showdown"),
    ("animal fight breakdown", "showdown"),
    ("apex predator vs", "showdown"),
    ("spot the hidden animal", "hidden_spot"),
    ("animal camouflage test", "hidden_spot"),
    ("hidden wildlife secret", "hidden_spot"),
    ("strangest ocean animal", "mega_mix"),
]

DISCOVERY_REJECT_TOKENS = (
    "election", "trump", "biden", "putin", "israel", "gaza", "ukraine", "war with",
    "politics", "political", "parliament", "president", "senate", "stock market",
    "crypto", "bitcoin", "minecraft", "roblox", "fortnite", "gta", "gameplay",
    "trailer", "official video", "music video", "lyrics", "podcast", "clips",
    "reacts", "reaction", "drama", "celebrity", "kardashian", "nfl", "nba",
    "premier league", "soccer", "football", "anime", "manga", "marvel",
    "movie recap", "asmr", "mukbang", "prank", "haul", "makeup",
    "finance", "investing", "economy", "tariff", "cnn", "fox news", "wsj",
    "slaughter", "gore", "graphic", "surgery",
) + tuple(COPPA_BANNED_TERMS)

PRE_YOUTUBE_RSS_FEEDS: list[tuple[str, str, str]] = [
    ("PhysOrg_Animals", "https://phys.org/rss-feed/biology-news/plants-animals/", "animal_beats"),
    ("ScienceDaily_Animals", "https://www.sciencedaily.com/rss/plants_animals/animals.xml", "animal_beats"),
    ("ScienceDaily_Strange", "https://www.sciencedaily.com/rss/strange_offbeat.xml", "animal_beats"),
    ("LiveScience", "https://www.livescience.com/feeds/all", "animal_beats"),
    ("Smithsonian_SmartNews", "https://www.smithsonianmag.com/rss/smart-news/", "sound_quiz"),
    ("AtlasObscura", "https://www.atlasobscura.com/feeds/latest", "hidden_spot"),
]


def _parse_iso_dt(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except Exception:
        return None


def _parse_human_views(txt: str) -> int:
    s = (txt or "").lower().replace(",", "").strip()
    m = re.search(r"([\d.]+)\s*([kmb])?\s*view", s)
    if not m:
        return 0
    val = float(m.group(1))
    u = m.group(2)
    if u == "m":
        val *= 1_000_000
    elif u == "k":
        val *= 1_000
    elif u == "b":
        val *= 1_000_000_000
    return int(val)


def _is_clean_english_wildlife(title: str, channel_name: str = "") -> bool:
    comb = f"{title} {channel_name}".lower()
    if not title or len(title) < 10:
        return False
    if any(bad in comb for bad in DISCOVERY_REJECT_TOKENS):
        return False
    ascii_chars = sum(1 for c in title if ord(c) < 128)
    return (ascii_chars / max(1, len(title))) >= 0.82


# ==================== TIER 1A: WATCHLIST RSS OUTLIER RADAR ====================

def _scan_one_channel(ch: dict[str, Any], max_age_days: int = 45) -> list[dict[str, Any]]:
    cid = ch.get("channel_id", "").strip()
    if not cid:
        return []
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
    try:
        r = requests.get(url, headers=RADAR_HEADERS, timeout=12)
        if r.status_code != 200 or "<entry>" not in r.text:
            return []
        root = ET.fromstring(r.text)
    except Exception:
        return []

    now = datetime.now(timezone.utc)
    entries: list[dict[str, Any]] = []
    for e in root.findall("a:entry", NS):
        vid = (e.findtext("yt:videoId", "", NS) or "").strip()
        title = re.sub(r"\s+", " ", (e.findtext("a:title", "", NS) or "")).strip()
        pub_raw = (e.findtext("a:published", "", NS) or "").strip()
        pub_dt = _parse_iso_dt(pub_raw)
        st = e.find("m:group/m:community/m:statistics", NS)
        views = int(st.attrib.get("views", "0")) if (st is not None and st.attrib.get("views", "").isdigit()) else 0
        if not vid or not title:
            continue
        age_days = max(0.1, (now - pub_dt).total_seconds() / 86400.0) if pub_dt else 999.0
        entries.append(
            {
                "video_id": vid,
                "title": title,
                "views": views,
                "published": pub_raw,
                "age_days": round(age_days, 1),
                "channel_id": cid,
                "channel_name": ch.get("name", ""),
                "pillar_hint": ch.get("pillar_hint", "animal_beats"),
                "format_focus": ch.get("format_focus", "shorts"),
            }
        )

    if len(entries) < 3:
        return []
    view_vals = [x["views"] for x in entries if x["views"] > 0]
    if not view_vals:
        return []
    median_v = max(1500.0, float(statistics.median(view_vals)))

    outliers: list[dict[str, Any]] = []
    for x in entries:
        if x["age_days"] > max_age_days:
            continue
        ratio = round(x["views"] / median_v, 2)
        if ratio >= 2.2 or x["views"] >= 300_000:
            x["channel_median_views"] = int(median_v)
            x["outlier_ratio"] = ratio
            x["breakout_score"] = round(min(ratio, 80.0) * math.log10(max(x["views"], 1000)), 2)
            outliers.append(x)
    return outliers


def scan_watchlist_outliers(max_age_days: int = 45) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not OUTLIER_WATCHLIST_JSON.exists():
        return [], {}
    wl = json.loads(OUTLIER_WATCHLIST_JSON.read_text(encoding="utf-8-sig"))
    channels = wl.get("channels") or []
    all_outliers: list[dict[str, Any]] = []
    active_cids: set[str] = set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_scan_one_channel, ch, max_age_days) for ch in channels]
        for f in concurrent.futures.as_completed(futs):
            try:
                res = f.result()
                for o in res:
                    active_cids.add(o["channel_id"])
                all_outliers.extend(res)
            except Exception:
                continue
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for ch in channels:
        if ch.get("channel_id") in active_cids:
            ch["last_breakout_at"] = today_str
    all_outliers.sort(key=lambda x: (x["breakout_score"], x["views"]), reverse=True)
    return all_outliers, wl


# ==================== TIER 1B: GLOBAL UNKNOWN-CHANNEL DISCOVERY ====================

def _resolve_channel_from_vid(vid: str) -> tuple[str, str] | None:
    try:
        r = requests.get(
            f"https://www.youtube.com/watch?v={vid}",
            headers=HEADERS,
            cookies={"CONSENT": "YES+cb", "PREF": "hl=en&gl=US"},
            timeout=10,
        )
        if r.status_code != 200:
            return None
        m_id = re.search(r'"channelId":"(UC[a-zA-Z0-9_-]{20,26})"', r.text)
        m_nm = re.search(r'"author":"([^"]+)"', r.text)
        if m_id:
            return m_id.group(1), (m_nm.group(1) if m_nm else "")
    except Exception:
        pass
    return None


def _search_youtube_global(query: str, pillar_hint: str) -> list[dict[str, Any]]:
    url = f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}&sp=EgIIBA%3D%3D"
    try:
        r = requests.get(
            url,
            headers=HEADERS,
            cookies={"CONSENT": "YES+cb", "PREF": "hl=en&gl=US"},
            timeout=14,
        )
        if r.status_code != 200:
            return []
        m = re.search(r"var ytInitialData = (\{.*?\});</script>", r.text)
        if not m:
            return []
        data = json.loads(m.group(1))
    except Exception:
        return []

    found: list[dict[str, Any]] = []

    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            if "videoRenderer" in obj:
                vr = obj["videoRenderer"]
                vid = vr.get("videoId", "")
                title = "".join(x.get("text", "") for x in vr.get("title", {}).get("runs", [])).strip()
                vt = vr.get("viewCountText", {}).get("simpleText", "") or "".join(
                    x.get("text", "") for x in vr.get("viewCountText", {}).get("runs", [])
                )
                views = _parse_human_views(vt)
                ot = (vr.get("ownerText", {}).get("runs") or [{}])[0]
                ch_name = (ot.get("text") or "").strip()
                cid = ot.get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId", "")
                if vid and cid and views >= 40_000 and _is_clean_english_wildlife(title, ch_name):
                    found.append(
                        {
                            "video_id": vid,
                            "channel_id": cid,
                            "channel_name": ch_name,
                            "title": title,
                            "views": views,
                            "pillar_hint": pillar_hint,
                            "format_focus": "long",
                            "query": query,
                        }
                    )
            if "shortsLockupViewModel" in obj:
                sl = obj["shortsLockupViewModel"]
                vid = sl.get("onTap", {}).get("innertubeCommand", {}).get("reelWatchEndpoint", {}).get("videoId", "")
                ov = sl.get("overlayMetadata", {})
                title = (ov.get("primaryText", {}).get("content") or "").strip()
                vt = (ov.get("secondaryText", {}).get("content") or "").strip()
                views = _parse_human_views(vt)
                if vid and views >= 50_000 and _is_clean_english_wildlife(title):
                    found.append(
                        {
                            "video_id": vid,
                            "channel_id": "",
                            "channel_name": "",
                            "title": title,
                            "views": views,
                            "pillar_hint": pillar_hint,
                            "format_focus": "shorts",
                            "query": query,
                        }
                    )
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for x in obj:
                walk(x)

    walk(data)
    return found


def discover_new_breakout_channels(
    watchlist_meta: dict[str, Any],
    *,
    num_queries: int = 6,
    max_promote: int = 5,
    max_age_days: int = 45,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    existing_channels = watchlist_meta.get("channels") or []
    known_cids = {c.get("channel_id") for c in existing_channels if c.get("channel_id")}

    iso_week = datetime.now(timezone.utc).isocalendar().week
    n_q = len(GLOBAL_DISCOVERY_QUERIES)
    start_idx = ((iso_week - 1) * num_queries) % n_q
    selected_queries = [GLOBAL_DISCOVERY_QUERIES[(start_idx + i) % n_q] for i in range(num_queries)]

    raw_candidates: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_search_youtube_global, q, p) for q, p in selected_queries]
        for f in concurrent.futures.as_completed(futs):
            try:
                raw_candidates.extend(f.result())
            except Exception:
                continue

    raw_candidates.sort(key=lambda x: x["views"], reverse=True)
    to_check: list[dict[str, Any]] = []
    seen_new_cids: set[str] = set()
    shorts_resolved = 0

    for cand in raw_candidates:
        if len(to_check) >= 18:
            break
        cid = cand.get("channel_id", "")
        if not cid:
            if shorts_resolved >= 10:
                continue
            res = _resolve_channel_from_vid(cand["video_id"])
            shorts_resolved += 1
            if not res:
                continue
            cid, author = res
            cand["channel_id"] = cid
            cand["channel_name"] = author
            if not _is_clean_english_wildlife(cand["title"], author):
                continue
        if cid in known_cids or cid in seen_new_cids:
            continue
        seen_new_cids.add(cid)
        to_check.append(cand)

    discovered_outliers: list[dict[str, Any]] = []
    promoted_channels: list[dict[str, Any]] = []
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _validate_unknown(c: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        ch_stub = {
            "channel_id": c["channel_id"],
            "name": c["channel_name"],
            "pillar_hint": c["pillar_hint"],
            "format_focus": c["format_focus"],
        }
        return c, _scan_one_channel(ch_stub, max_age_days=max_age_days)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_validate_unknown, c) for c in to_check]
        for f in concurrent.futures.as_completed(futs):
            try:
                cand, ch_outliers = f.result()
            except Exception:
                continue
            if not ch_outliers:
                continue
            clean_outs = [o for o in ch_outliers if _is_clean_english_wildlife(o["title"], o["channel_name"])]
            if not clean_outs:
                continue
            best = max(clean_outs, key=lambda x: (x["breakout_score"], x["views"]))
            if best["outlier_ratio"] >= 2.5 or best["views"] >= 250_000:
                best["newly_discovered_channel"] = True
                discovered_outliers.append(best)
                if len(promoted_channels) < max_promote:
                    promoted_channels.append(
                        {
                            "channel_id": cand["channel_id"],
                            "name": cand["channel_name"] or best["channel_name"],
                            "pillar_hint": cand["pillar_hint"],
                            "format_focus": cand["format_focus"],
                            "seed_outlier_title": best["title"],
                            "discovered_via": "global_search",
                            "discovered_at": today_str,
                            "last_breakout_at": today_str,
                        }
                    )

    discovered_outliers.sort(key=lambda x: (x["breakout_score"], x["views"]), reverse=True)

    if promoted_channels and watchlist_meta:
        existing_channels.extend(promoted_channels)
        if len(existing_channels) > MAX_WATCHLIST_CHANNELS:
            existing_channels.sort(
                key=lambda c: (c.get("last_breakout_at") or "2000-01-01", c.get("discovered_at") or "2026-12-02"),
                reverse=True,
            )
            watchlist_meta["channels"] = existing_channels[:MAX_WATCHLIST_CHANNELS]
        else:
            watchlist_meta["channels"] = existing_channels
        watchlist_meta["updated_at"] = today_str
        OUTLIER_WATCHLIST_JSON.write_text(json.dumps(watchlist_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    return discovered_outliers, promoted_channels


# ==================== TIER 2: PRE-YOUTUBE WILDLIFE CURIOSITY FEEDS ====================

def _strip_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


def _fetch_one_rss_feed(name: str, url: str, pillar_hint: str, limit: int = 8) -> list[dict[str, Any]]:
    try:
        r = requests.get(url, headers=RADAR_HEADERS, timeout=14)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.text)
    except Exception:
        return []

    out: list[dict[str, Any]] = []
    items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
    for el in items:
        if len(out) >= limit:
            break
        title = _strip_html(el.findtext("title") or el.findtext("{http://www.w3.org/2005/Atom}title") or "")
        desc = _strip_html(el.findtext("description") or el.findtext("{http://www.w3.org/2005/Atom}summary") or "")[:260]
        if len(title) < 18 or not _is_clean_english_wildlife(title):
            continue
        out.append({"source": name, "pillar_hint": pillar_hint, "title": title, "summary": desc})
    return out


def _fetch_wiki_dyk(limit: int = 8) -> list[dict[str, Any]]:
    try:
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "parse", "page": "Template:Did_you_know", "prop": "text", "format": "json"},
            headers=RADAR_HEADERS,
            timeout=12,
        )
        if r.status_code != 200:
            return []
        body = r.json().get("parse", {}).get("text", {}).get("*", "")
        hooks = re.findall(r"<li>\s*\.\.\.\s*that\s+(.*?)</li>", body, flags=re.I | re.S)
        out: list[dict[str, Any]] = []
        for h in hooks[:limit]:
            clean = _strip_html(h)
            if len(clean) > 25 and _is_clean_english_wildlife(clean):
                out.append({"source": "Wikipedia_DYK", "pillar_hint": "animal_beats", "title": f"That {clean[:150]}", "summary": clean[:240]})
        return out
    except Exception:
        return []


def harvest_pre_youtube_leads() -> list[dict[str, Any]]:
    leads: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=7) as ex:
        futs = [ex.submit(_fetch_one_rss_feed, nm, u, p, 6) for nm, u, p in PRE_YOUTUBE_RSS_FEEDS]
        futs.append(ex.submit(_fetch_wiki_dyk, 8))
        for f in concurrent.futures.as_completed(futs):
            try:
                leads.extend(f.result())
            except Exception:
                continue
    return leads


# ==================== 4-AXIS ORIGINAL SYNTHESIS + 5-POINT FILTER ====================

def synthesize_wildlife_ideas(
    watchlist_outliers: list[dict[str, Any]],
    discovered_outliers: list[dict[str, Any]],
    pre_youtube_leads: list[dict[str, Any]],
    watchlist_meta: dict[str, Any],
    catalog: list[dict[str, Any]],
    count: int = 18,
) -> list[dict[str, Any]]:
    keys = load_gemini_keys()
    if not keys:
        return []

    sig_watchlist = [
        {"title": o["title"], "channel": o["channel_name"], "views": o["views"], "outlier_x": f"{o['outlier_ratio']}x"}
        for o in watchlist_outliers[:10]
    ]
    sig_new_channels = [
        {"title": o["title"], "channel": o["channel_name"], "views": o["views"], "outlier_x": f"{o['outlier_ratio']}x"}
        for o in discovered_outliers[:8]
    ]
    sig_pre_yt = [
        {"source": x["source"], "title": x["title"], "summary": x["summary"][:160]}
        for x in pre_youtube_leads[:18]
    ]
    catalog_ref = [f"{a['id']} ({a['name']})" for a in catalog]
    patterns = watchlist_meta.get("title_patterns") or {}

    prompt = f"""You are the Lead Viral Wildlife Content Strategist for "ZooBeat Studio" (English General Audience family-friendly wildlife Shorts & Long channel).

Combine ALL THREE LIVE INTELLIGENCE STREAMS below to invent EXACTLY {count} brand-new, 100% ORIGINAL wildlife video ideas grounded in our available catalog species:

STREAM 1 — WATCHLIST BREAKOUT OUTLIERS (2.2x to 100x+ above channel median):
{json.dumps(sig_watchlist, ensure_ascii=False)}

STREAM 2 — BRAND-NEW UNKNOWN BREAKOUT CHANNELS DISCOVERED THIS WEEK:
{json.dumps(sig_new_channels, ensure_ascii=False)}

STREAM 3 — PRE-YOUTUBE WILDLIFE & SCIENCE DISCOVERIES (PhysOrg, ScienceDaily, LiveScience, Smithsonian, AtlasObscura, Wikipedia DYK):
{json.dumps(sig_pre_yt, ensure_ascii=False)}

PROVEN PLAYBOOK TITLE PATTERNS:
{json.dumps(patterns, ensure_ascii=False)}

4-AXIS REMIX ENGINE (NEVER copy any competitor topic verbatim — remix using one of these 4 axes):
1. `adjacent_animal`: take a proven viral mechanic/curiosity from Stream 1/2/3 and apply it to an unexpected cousin/predator/ocean species in our catalog.
2. `you_what_if`: frame danger/survival/weird biology directly around YOU ("Why You Should Never...", "What Happens If...").
3. `myth_contradiction`: shatter a popular Hollywood or cartoon misconception ("Hollywood Lied About...", "Looks Cute But...").
4. `three_act_long`: combine 10 catalog species into an escalating Easy -> Tricky -> Impossible 3-Act sound challenge.

5-POINT VIRAL FILTER (Score 1-5; ONLY output ideas scoring >= 4/5):
- 0.5-second instant hook readability on mobile thumbnail (Grade-3 English, zero fancy words like MIMIC/ODYSSEY/TRIVIA)
- Genuine curiosity gap / unexpected twist
- Immediately visual with real wildlife footage
- Mass general-audience appeal (NOT baby/kids talk — STRICTLY FORBID words: kids, baby, toddler, preschool, nursery, children)
- 100% YouTube Advertiser-Safe (no gore/politics/unverified claims)

ALLOWED CATALOG SPECIES IDS (MUST pick exact lowercase `id` strings from this list):
{", ".join(catalog_ref)}

DISTRIBUTION across {count} items:
- ~50% `animal_beats` (format="short", EXACTLY 1 `animal_id` — Wild Secret / Weird Biology / Cute vs Deadly micro-story)
- ~20% `showdown` (format="short", EXACTLY 2 `animal_ids` — Real Fight Breakdown between mismatched/iconic contenders)
- ~15% `sound_quiz` (format="short", EXACTLY 3 `animal_ids` — Shock Sound Twist Easy->Tricky->Impossible)
- ~10% `hidden_spot` (format="short", EXACTLY 3 `animal_ids` — 3-Level Camouflage Predator test)
- At least 1 `mega_mix` (format="long", 10 `animal_ids` — 3-Act Escalating Sound Challenge)

RETURN STRICT JSON ARRAY ONLY:
[
  {{
    "pillar": "animal_beats",
    "format": "short",
    "animal_ids": ["octopus"],
    "title": "Why You Never Underestimate an Octopus Brain #Shorts",
    "shock_hook": "99% MISS THIS!",
    "cover_sub_bait": "OCTOPUS GENETIC HACK!",
    "story_premise": "2 concise verified sentences explaining the exact outlier curiosity hook, mechanism, and surprising payoff twist.",
    "inspired_by": "Stream3: PhysOrg_Animals",
    "remix_axis": "myth_contradiction",
    "filter_score": 5
  }}
]
"""
    for kid, api_key in keys:
        for model in GEMINI_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            try:
                r = requests.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "temperature": 0.84,
                            "topP": 0.92,
                            "maxOutputTokens": 4096,
                            "responseMimeType": "application/json",
                        },
                    },
                    timeout=55,
                )
                if r.status_code == 200:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt.strip())
                    arr = json.loads(txt)
                    if isinstance(arr, list) and arr:
                        print(f"[radar_v2] Gemini synthesized {len(arr)} v4 ideas via {kid}/{model}", flush=True)
                        return arr
            except Exception:
                continue
    return []


def _validate_and_store_ideas(raw_items: list[dict[str, Any]], catalog: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    cat_map = {a["id"]: a for a in catalog}
    name_to_id = {a["name"].lower(): a["id"] for a in catalog}
    vocal_ids = [a["id"] for a in catalog if a["id"] in VOCAL_STARS or a.get("has_real_sound")]
    all_ids = [a["id"] for a in catalog]

    existing_pool: list[dict[str, Any]] = []
    if IDEAS_POOL_JSON.exists():
        try:
            existing_pool = json.loads(IDEAS_POOL_JSON.read_text(encoding="utf-8-sig"))
        except Exception:
            existing_pool = []

    used_keys = load_used_episode_keys()
    existing_keys = {str(it.get("episode_key", "")) for it in existing_pool} | used_keys
    existing_titles = {str(it.get("polished_title") or it.get("draft_title") or "").lower().strip() for it in existing_pool}

    added: list[dict[str, Any]] = []
    skipped = 0
    fancy_ban = ("mimic", "odyssey", "symphony", "trivia", "sonic", "enigma", "chronicle")
    now_iso = datetime.now(timezone.utc).isoformat()

    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        pillar = str(raw.get("pillar", "animal_beats")).strip().lower()
        if pillar not in VALID_PILLARS:
            pillar = "animal_beats"
        fmt = "long" if pillar == "mega_mix" else "short"
        req_n = 10 if fmt == "long" else (2 if pillar == "showdown" else (1 if pillar == "animal_beats" else 3))

        # Resolve catalog animal IDs strictly
        aids: list[str] = []
        for cand_id in (raw.get("animal_ids") or []):
            s = str(cand_id).strip().lower()
            if s in cat_map and s not in aids:
                aids.append(s)
            elif s in name_to_id and name_to_id[s] not in aids:
                aids.append(name_to_id[s])

        if len(aids) < req_n:
            if pillar == "animal_beats" and not aids:
                skipped += 1
                continue
            if pillar == "showdown" and len(aids) < 2:
                skipped += 1
                continue
            pad_pool = vocal_ids if pillar in ("sound_quiz", "mega_mix") else all_ids
            for pid in pad_pool:
                if len(aids) >= req_n:
                    break
                if pid not in aids:
                    aids.append(pid)
        aids = aids[:req_n]

        title = _strip_ai_cliches(sanitize_coppa_safe(str(raw.get("title", "")))).strip()
        premise = _strip_ai_cliches(sanitize_coppa_safe(str(raw.get("story_premise", "")))).strip()
        hook = _strip_ai_cliches(sanitize_coppa_safe(str(raw.get("shock_hook", "99% MISS THIS!")))).strip().upper()
        sub_bait = _strip_ai_cliches(sanitize_coppa_safe(str(raw.get("cover_sub_bait", "")))).strip().upper()
        fscore = int(raw.get("filter_score") or 4)

        blob = f"{title} {premise} {hook} {sub_bait}".lower()
        if not title or len(title) < 18 or fscore < 4:
            skipped += 1
            continue
        if any(bad in blob for bad in COPPA_BANNED_TERMS):
            skipped += 1
            continue
        if fmt == "short" and "#shorts" not in title.lower():
            title = f"{title[:60].strip()} #Shorts"
        elif fmt == "long":
            title = re.sub(r"#shorts\b", "", title, flags=re.IGNORECASE).strip()

        if title.lower() in existing_titles:
            skipped += 1
            continue

        if len(hook) < 4 or len(hook) > 18 or any(fw in hook.lower() for fw in fancy_ban):
            hook = "99% MISS THIS!" if pillar == "animal_beats" else ("REAL FIGHT!!" if pillar == "showdown" else "99% FAIL!")
        if not (6 <= len(sub_bait) <= 28) or any(fw in sub_bait.lower() for fw in fancy_ban):
            sub_bait = f"{cat_map[aids[0]]['name'].split()[-1].upper()}'S SECRET!" if pillar == "animal_beats" else "WAIT FOR THE TWIST!"

        slug = re.sub(r"[^a-z0-9]+", "_", title.lower())[:28].strip("_")
        ek = make_episode_key(fmt, pillar, aids if pillar != "showdown" else sorted(aids), variant=slug)
        if ek in existing_keys:
            skipped += 1
            continue

        rec = {
            "version": 4,
            "source": "weekly_outlier_radar_v2",
            "episode_key": ek,
            "format": fmt,
            "pillar": pillar,
            "animal_ids": aids,
            "animal_names": [cat_map[x]["name"] for x in aids],
            "draft_title": title,
            "polished_title": title,
            "shock_hook": hook,
            "cover_sub_bait": sub_bait,
            "story_premise": premise,
            "inspired_by": str(raw.get("inspired_by", "radar_v2")).strip()[:80],
            "remix_axis": str(raw.get("remix_axis", "adjacent_animal")).strip()[:40],
            "filter_score": fscore,
            "created_utc": now_iso,
        }
        added.append(rec)
        existing_keys.add(ek)
        existing_titles.add(title.lower())

    if added:
        merged = added + existing_pool
        IDEAS_POOL_JSON.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return added, skipped


def _send_telegram_summary(msg: str) -> None:
    bot = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not bot or not chat:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot}/sendMessage",
            json={"chat_id": chat, "text": msg[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def run_harvest(
    *,
    count: int = 18,
    max_age_days: int = 45,
    evaluate: bool = True,
    notify: bool = False,
) -> dict[str, Any]:
    catalog = json.loads(ANIMAL_CATALOG_JSON.read_text(encoding="utf-8"))

    wl_outliers, wl_meta = scan_watchlist_outliers(max_age_days=max_age_days)
    print(f"[radar_v2] Tier 1A Watchlist: {len(wl_meta.get('channels') or [])} ch -> {len(wl_outliers)} outliers (0 API units)", flush=True)

    disc_outliers, promoted = discover_new_breakout_channels(wl_meta, num_queries=6, max_promote=5, max_age_days=max_age_days)
    print(
        f"[radar_v2] Tier 1B Global Discovery: {len(disc_outliers)} breakouts | +{len(promoted)} new ch -> watchlist {len(wl_meta.get('channels') or [])}",
        flush=True,
    )

    pre_leads = harvest_pre_youtube_leads()
    print(f"[radar_v2] Tier 2 Pre-YouTube Feeds: {len(pre_leads)} fresh stories harvested (0 API units)", flush=True)

    raw_ideas = synthesize_wildlife_ideas(wl_outliers, disc_outliers, pre_leads, wl_meta, catalog, count=count) if count > 0 else []
    added_ideas, skipped_dups = _validate_and_store_ideas(raw_ideas, catalog)
    print(f"[radar_v2] Stored +{len(added_ideas)} validated v4 ideas into {IDEAS_POOL_JSON.name} (skipped={skipped_dups})", flush=True)

    eval_top: list[dict[str, Any]] = []
    if evaluate and added_ideas:
        from scripts.evaluate_ideas import evaluate_all_ideas
        evaluated = evaluate_all_ideas(polish_top=8)
        eval_top = evaluated[:10]

    report = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "watchlist_size": len(wl_meta.get("channels") or []),
        "watchlist_outliers_detected": len(wl_outliers),
        "global_unknown_breakouts": len(disc_outliers),
        "newly_promoted_channels": promoted,
        "pre_youtube_leads_harvested": len(pre_leads),
        "top_live_outliers": (disc_outliers[:6] + wl_outliers[:10]),
        "sample_pre_youtube_leads": pre_leads[:12],
        "v4_ideas_inserted": len(added_ideas),
        "skipped_duplicates": skipped_dups,
        "new_v4_ideas": added_ideas,
        "top_evaluated_count": len(eval_top),
    }
    WEEKLY_OUTLIERS_REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if notify:
        new_ch_txt = ", ".join(c["name"] for c in promoted) if promoted else "none this week"
        top_lines = "\n".join(
            f"• [{o['outlier_ratio']}x | {o['views']:,}v] {o['channel_name']}: {o['title']}"
            for o in (disc_outliers[:3] + wl_outliers[:3])[:5]
        )
        sample_ideas = "\n".join(f"• ({it['pillar']}) {it['polished_title']}" for it in added_ideas[:4])
        msg = (
            f"🐾 ZooBeat Weekly Outlier Radar v2 (0 API units)\n"
            f"Watchlist: {report['watchlist_size']} ch (+{len(promoted)} new: {new_ch_txt})\n"
            f"Signals: {len(wl_outliers)} watchlist + {len(disc_outliers)} global + {len(pre_leads)} pre-YT feeds\n"
            f"Added: +{len(added_ideas)} original v4 ideas\n\n"
            f"🔥 Top Breakouts:\n{top_lines}\n\n"
            f"💡 Top Fresh Ideas:\n{sample_ideas}"
        )
        _send_telegram_summary(msg)

    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="ZooBeat Studio Weekly Zero-Quota Outlier Radar v2")
    ap.add_argument("--count", type=int, default=18, help="Target count of original v4 ideas to synthesize")
    ap.add_argument("--max-age-days", type=int, default=45, help="Max video age in days for RSS outlier detection")
    ap.add_argument("--no-eval", action="store_true", help="Skip immediate evaluate_ideas run")
    ap.add_argument("--notify", action="store_true", help="Send weekly radar summary to Telegram")
    args = ap.parse_args()
    res = run_harvest(
        count=args.count,
        max_age_days=args.max_age_days,
        evaluate=not args.no_eval,
        notify=args.notify,
    )
    print(json.dumps(
        {
            "stage": "harvest_weekly_outliers_v2",
            "watchlist_size": res["watchlist_size"],
            "watchlist_outliers_detected": res["watchlist_outliers_detected"],
            "global_unknown_breakouts": res["global_unknown_breakouts"],
            "newly_promoted_channels": [c["name"] for c in res["newly_promoted_channels"]],
            "pre_youtube_leads_harvested": res["pre_youtube_leads_harvested"],
            "v4_ideas_inserted": res["v4_ideas_inserted"],
            "skipped_duplicates": res["skipped_duplicates"],
        },
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
