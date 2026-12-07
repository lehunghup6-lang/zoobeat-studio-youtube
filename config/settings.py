"""Cross-platform configuration, 4 Shorts + 1 Long Global Schedule, COPPA-safe Family-Friendly guardrails,
and asset/key loader for ZooBeat Studio.

Runs identically on Windows (local dev) and Ubuntu Linux (GitHub Actions).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
SCRIPTS_DIR = ROOT_DIR / "scripts"
ENGINE_DIR = ROOT_DIR / "engine"
STATE_DIR = ROOT_DIR / "state"
DATA_DIR = ROOT_DIR / "data"
JOBS_DIR = ROOT_DIR / "jobs"
ASSETS_DIR = ROOT_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
DOCS_DIR = ROOT_DIR / "docs"

for _d in (CONFIG_DIR, STATE_DIR, DATA_DIR, JOBS_DIR, ASSETS_DIR, FONTS_DIR, DOCS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = STATE_DIR / "content_hub.db"
REGISTRY_ITEMS_JSON = STATE_DIR / "registry_items.json"
REGISTRY_VIDEOS_JSON = STATE_DIR / "registry_videos.json"
IDEAS_POOL_JSON = STATE_DIR / "ideas_pool.json"
IDEA_EVAL_JSON = STATE_DIR / "idea_evaluations.json"
PLAYLIST_CACHE_JSON = STATE_DIR / "playlist_cache.json"
GROWTH_INSIGHTS_PATH = STATE_DIR / "growth_insights.json"
REPLIED_COMMENTS_JSON = STATE_DIR / "replied_comments.json"
SCRAPER_CURSOR_JSON = STATE_DIR / "scraper_cursor.json"
MEDIA_HISTORY_JSON = STATE_DIR / "media_history.json"
OUTLIER_WATCHLIST_JSON = CONFIG_DIR / "outlier_watchlist.json"
WEEKLY_OUTLIERS_REPORT_JSON = STATE_DIR / "weekly_outliers_report.json"
ANIMAL_CATALOG_JSON = DATA_DIR / "animal_catalog.json"

# Channel Identity (Global English / Universal Visual-Music Family-Friendly Channel)
CHANNEL_NAME = os.environ.get("YT_CHANNEL_NAME", "ZooBeat Studio")
CHANNEL_HANDLE = os.environ.get("YT_CHANNEL_HANDLE", "@ZooBeatStudio")
CHANNEL_ID = os.environ.get("YT_CHANNEL_ID", "UClngFMCvLQPuiIOjZ5HGO8A")
STUDIO_CHANNEL_URL = f"https://studio.youtube.com/channel/{CHANNEL_ID}"
YT_CATEGORY_ID = "15"  # Pets & Animals (ideal global discovery + high General Audience engagement)

# Strictly General Audience / Family-Friendly (NEVER Made for Kids — COPPA-compliant design!)
MADE_FOR_KIDS = False

# Terms strictly banned from titles/descriptions/tags/scripts so content remains genuinely
# General Audience / Family-Friendly and never triggers preschool/nursery Made-for-Kids classification.
COPPA_BANNED_TERMS = (
    "for kids",
    "kids song",
    "nursery rhyme",
    "nursery rhymes",
    "toddler",
    "toddlers",
    "preschool",
    "baby shark",
    "cocomelon",
    "kids tv",
    "children's song",
    "abc song",
    "kindergarten",
    "lullaby for babies",
    "cho bé",
    "thiếu nhi",
    "các bé ơi",
)

# 5 Content Pillars -> Exact YouTube Playlists
PILLAR_PLAYLISTS = {
    "sound_quiz": "Guess The Animal Sound & Shadow Quiz",
    "animal_beats": "Animal Beat & Rhythm Remix",
    "showdown": "Funny & Cute Animal Showdowns",
    "hidden_spot": "Spot The Hidden Animal Challenges",
    "mega_mix": "Mega Animal Mixes & Wildlife Journeys (Full Episodes)",
}

PILLAR_BADGES = {
    "sound_quiz": "SOUND TWIST",
    "animal_beats": "WILD SECRET",
    "showdown": "REAL FIGHT",
    "hidden_spot": "SPOT IT!",
    "mega_mix": "3-ACT QUIZ",
}

# 4 Daily Shorts Slots + 1 Daily Long Slot = 5 uploads/day
# Quota cost on 1 free YouTube Data API v3 Project (10,000 units/day):
#   4 Shorts x 1,650 (videos.insert 1,600 + playlistItems.insert 50; cover baked in Frame 0..10) = 6,600 units
#   1 Long   x 1,700 (videos.insert 1,600 + thumbnails.set 50 + playlistItems.insert 50)         = 1,700 units
#   TOTAL = 8,300 / 10,000 units/day (1,700 units headroom for analytics & comment engagement!)
DAILY_SHORT_SLOTS = [
    {
        "slot": 1,
        "time_utc": "13:00",
        "label_est": "08:00 EST",
        "label_vn": "20:00 GMT+7",
        "pillar": "sound_quiz",
        "audience_wave": "US East Morning + UK/EU Lunch + Asia Prime Evening",
    },
    {
        "slot": 2,
        "time_utc": "16:30",
        "label_est": "11:30 EST",
        "label_vn": "23:30 GMT+7",
        "pillar": "animal_beats",
        "audience_wave": "US East Lunch + UK/EU Afternoon",
    },
    {
        "slot": 3,
        "time_utc": "20:30",
        "label_est": "15:30 EST",
        "label_vn": "03:30 GMT+7",
        "pillar": "showdown",
        "audience_wave": "US East Afternoon + US West Lunch + EU Prime",
    },
    {
        "slot": 4,
        "time_utc": "00:30",
        "label_est": "19:30 EST",
        "label_vn": "07:30 GMT+7",
        "pillar": "hidden_spot",
        "audience_wave": "US East Evening Prime + US West After-Work + AU Morning",
    },
]

DAILY_LONG_SLOT = {
    "slot": 5,
    "time_utc": "18:30",
    "label_est": "13:30 EST",
    "label_vn": "01:30 GMT+7",
    "pillar": "mega_mix",
    "audience_wave": "UK/EU Evening Living-Room TV + US Midday Break (16:9 Landscape)",
}

# Warm-up Guardrails (set ZOOBEAT_WARMUP_STAGE=warmup1|warmup2|full in GitHub Actions / env)
#   warmup1 (Days 1-7):  2 Shorts/day + 1 Long every 2 days (safe new-channel trust building)
#   warmup2 (Days 8-14): 3 Shorts/day + 1 Long/day
#   full    (Day 15+):   4 Shorts/day + 1 Long/day
WARMUP_PROFILES = {
    "warmup1": {"short_slots": [1, 3], "allow_long_even_days_only": True},
    "warmup2": {"short_slots": [1, 2, 4], "allow_long_even_days_only": False},
    "full": {"short_slots": [1, 2, 3, 4], "allow_long_even_days_only": False},
}
CHANNEL_LAUNCH_DATE_UTC = os.environ.get("ZOOBEAT_LAUNCH_DATE", "2026-12-01")


def resolve_warmup_stage(raw_stage: str, launch_date_str: str | None = None) -> str:
    """Resolve explicit warmup stage or auto-advance warmup1 -> warmup2 -> full by channel age."""
    stage = (raw_stage or "auto").strip().lower()
    if stage in WARMUP_PROFILES:
        return stage

    base_str = (launch_date_str or CHANNEL_LAUNCH_DATE_UTC or "2026-12-01").strip()[:10]
    try:
        start_date = datetime.strptime(base_str, "%Y-%m-%d").date()
    except Exception:
        start_date = datetime.now(timezone.utc).date()

    if REGISTRY_VIDEOS_JSON.exists():
        try:
            vids = json.loads(REGISTRY_VIDEOS_JSON.read_text(encoding="utf-8-sig"))
            dates = []
            for v in vids:
                ca = str(v.get("created_at") or "").strip()[:10]
                if len(ca) == 10:
                    try:
                        dates.append(datetime.strptime(ca, "%Y-%m-%d").date())
                    except Exception:
                        pass
            if dates:
                earliest = min(dates)
                if earliest < start_date:
                    start_date = earliest
        except Exception:
            pass

    days_elapsed = max(0, (datetime.now(timezone.utc).date() - start_date).days)
    if days_elapsed < 7:
        return "warmup1"
    if days_elapsed < 14:
        return "warmup2"
    return "full"

FORMAT_SPECS = {
    "short": {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "min_sec": 29.0,           # Hard floor ~30s
        "target_min_sec": 32.0,    # Target 32s - 54s (strictly 30s - 1 min Shorts sweet spot!)
        "target_max_sec": 54.0,
        "hard_max_sec": 58.0,      # Hard guard: NEVER cross 60s YouTube Shorts limit!
    },
    "long": {
        "width": 1920,
        "height": 1080,
        "fps": 30,
        "min_sec": 225.0,          # Hard floor ~3m45s
        "target_min_sec": 240.0,   # Target 4m00s - 5m15s (exact 4-5 minute retention sweet spot!)
        "target_max_sec": 315.0,
        "hard_max_sec": 340.0,
    },
}

# Energetic, crisp General-Audience English voices (punchy viral Shorts pacing, NOT baby-talk)
VOICE_POOL = [
    {"voice": "en-US-JennyNeural", "rate": "+14%", "pitch": "+2Hz", "style": "bright_host"},
    {"voice": "en-US-GuyNeural", "rate": "+15%", "pitch": "+1Hz", "style": "game_show"},
    {"voice": "en-US-AriaNeural", "rate": "+13%", "pitch": "+2Hz", "style": "friendly_guide"},
    {"voice": "en-US-AndrewNeural", "rate": "+14%", "pitch": "+1Hz", "style": "warm_narrator"},
    {"voice": "en-GB-SoniaNeural", "rate": "+13%", "pitch": "+1Hz", "style": "playful_uk"},
]

# Vivid High-Contrast Studio Palettes (Bright, Joyful, OLED-Pop — zero dark horror look)
VISUAL_THEMES = {
    "sound_quiz": {
        "name": "Electric Berry Stage",
        "bg_top": (28, 22, 78),
        "bg_bot": (14, 15, 48),
        "glow": (118, 52, 214),
        "accent": (255, 214, 38),     # Sunny gold
        "accent2": (38, 232, 224),    # Neon aqua
        "pop": (255, 92, 152),        # Hot coral pink
        "card_bg": (38, 32, 98),
        "ink": (255, 255, 255),
        "music_style": "funky_marimba",
        "bpm": 122,
    },
    "animal_beats": {
        "name": "Neon Tropic Disco",
        "bg_top": (18, 42, 76),
        "bg_bot": (10, 22, 46),
        "glow": (26, 158, 178),
        "accent": (56, 242, 198),     # Mint neon
        "accent2": (255, 198, 41),    # Electric yellow
        "pop": (255, 102, 82),        # Sunset orange
        "card_bg": (24, 54, 92),
        "ink": (255, 255, 255),
        "music_style": "tropical_bounce",
        "bpm": 126,
    },
    "showdown": {
        "name": "Arena Clash Gold",
        "bg_top": (48, 18, 56),
        "bg_bot": (20, 11, 34),
        "glow": (186, 54, 92),
        "accent": (255, 208, 44),     # Trophy gold
        "accent2": (68, 204, 255),    # VS Blue
        "pop": (255, 82, 102),        # VS Red
        "card_bg": (62, 26, 72),
        "ink": (255, 255, 255),
        "music_style": "arcade_groove",
        "bpm": 128,
    },
    "hidden_spot": {
        "name": "Emerald Safari Glow",
        "bg_top": (14, 52, 44),
        "bg_bot": (9, 28, 26),
        "glow": (28, 138, 96),
        "accent": (190, 250, 72),     # Lime spark
        "accent2": (255, 214, 58),    # Compass gold
        "pop": (255, 118, 66),        # Target orange
        "card_bg": (20, 68, 58),
        "ink": (255, 255, 255),
        "music_style": "safari_kalimba",
        "bpm": 116,
    },
    "mega_mix": {
        "name": "Grand ZooBeat Festival",
        "bg_top": (22, 26, 74),
        "bg_bot": (12, 18, 44),
        "glow": (62, 118, 218),
        "accent": (255, 218, 52),     # Festival gold
        "accent2": (52, 232, 212),    # Aqua spark
        "pop": (255, 104, 146),       # Coral neon
        "card_bg": (32, 40, 96),
        "ink": (255, 255, 255),
        "music_style": "festival_pop",
        "bpm": 120,
    },
}

# Gemini Free Tier Models & Dedicated Key Pool (strictly avoiding key_11 & key_13, separated from StickMind/AppLab primary keys)
GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-flash-latest",
]
LOCAL_GEMINI_KEYS_DIR = str(Path.home() / ".gemini" / "config" / "skills" / "gemini-api-keys" / "scripts")
LOCAL_GEMINI_KEY_IDS = ["key_07", "key_01", "key_02", "key_04", "key_03"]


def resolve_font(role: str = "display") -> str:
    bundled = {
        "display": FONTS_DIR / "Fredoka-Bold.ttf",
        "title": FONTS_DIR / "Fredoka-Bold.ttf",
        "bangers": FONTS_DIR / "Bangers-Regular.ttf",
        "bold": FONTS_DIR / "Nunito-ExtraBold.ttf",
        "semi": FONTS_DIR / "Fredoka-SemiBold.ttf",
        "caption": FONTS_DIR / "Fredoka-Bold.ttf",
        "ui": FONTS_DIR / "BeVietnamPro-ExtraBold.ttf",
        "ui_bold": FONTS_DIR / "BeVietnamPro-Bold.ttf",
        "mono": FONTS_DIR / "JetBrainsMono-Bold.ttf",
        "anton": FONTS_DIR / "Anton-Regular.ttf",
        "barlow": FONTS_DIR / "BarlowCondensed-ExtraBold.ttf",
        "bebas": FONTS_DIR / "BebasNeue-Regular.ttf",
    }
    p = bundled.get(role, bundled["display"])
    if p.exists() and p.stat().st_size > 10_000:
        return str(p)
    for fb in (FONTS_DIR / "BeVietnamPro-ExtraBold.ttf", FONTS_DIR / "Nunito-ExtraBold.ttf"):
        if fb.exists():
            return str(fb)
    if sys.platform == "win32":
        return r"C:\Windows\Fonts\segoeuib.ttf"
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def sanitize_coppa_safe(text: str) -> str:
    """Strip any banned preschool/Made-for-Kids buzzwords to enforce General Audience compliance."""
    out = text or ""
    low = out.lower()
    for term in COPPA_BANNED_TERMS:
        if term in low:
            import re
            out = re.sub(re.escape(term), "everyone", out, flags=re.IGNORECASE)
            low = out.lower()
    return out


def load_gemini_keys() -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    raw_pool = os.environ.get("GEMINI_API_KEYS", "").strip()
    if raw_pool:
        for i, k in enumerate([x.strip() for x in raw_pool.split(",") if x.strip()], start=1):
            pairs.append((f"env_pool_{i}", k))
    single = os.environ.get("GEMINI_API_KEY", "").strip()
    if single and all(k != single for _, k in pairs):
        pairs.append(("env_single", single))

    if not pairs and Path(LOCAL_GEMINI_KEYS_DIR).exists():
        if LOCAL_GEMINI_KEYS_DIR not in sys.path:
            sys.path.insert(0, LOCAL_GEMINI_KEYS_DIR)
        try:
            from gemini_keys import get_key  # type: ignore

            for kid in LOCAL_GEMINI_KEY_IDS:
                try:
                    val = get_key(kid)
                    if val:
                        pairs.append((kid, val))
                except Exception:
                    continue
        except Exception:
            pass
    return pairs
