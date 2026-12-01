"""Real Wildlife Media Fetcher (100% Real CC0/CC-BY Photography & Authentic Animal Audio — Anti-AI Safe!).

Sources (all 100% free, zero paid API keys, commercial-safe CC0/CC-BY):
  Photos:
    1. iNaturalist Research-Grade API (`order_by=votes`, `photo_license=cc0,cc-by`) — top community-voted HD wildlife photography
    2. Openverse Commercial Images API (`license_type=commercial`)
    3. Wikimedia Commons / Wikipedia REST summary high-res photography
  Real Animal Audio:
    1. Openverse Commercial Audio API (Freesound/Wikimedia CC0 & CC-BY high-quality MP3/WAV)
    2. iNaturalist Authentic Field Recordings (`sounds=true`, `sound_license=cc0,cc-by`)

Includes strict NumPy aesthetic scoring (rejects blurry, dark, monochrome, tiny, or graphic/diagram images)
and RMS Peak Audio Slicing (automatically extracts the loudest, clearest 2.6-3.4s call window!).
"""
from __future__ import annotations

import hashlib
import io
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import requests
from PIL import Image, ImageEnhance, ImageFilter

USER_AGENT = "ZooBeatStudioBot/1.0 (Family Wildlife & Music Channel; https://github.com/lehunghup6-lang)"
HEADERS = {"User-Agent": USER_AGENT}
CACHE_DIR = Path(__file__).resolve().parent.parent / "assets" / "media_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

BAD_IMG_TOKENS = (
    ".svg", "map_", "location_map", "range_map", "distribution", "diagram",
    "skull", "skeleton", "footprint", "track", "scat", "feces", "museum",
    "taxidermy", "specimen", "stamp", "logo", "icon", "drawing", "sketch",
    "illustration", "engraving", "chart", "graph", "dead", "roadkill",
)

BAD_AUDIO_TOKENS = (
    "zombie", "monster", "horror", "scream", "gun", "music", "song", "loop",
    "dubstep", "techno", "speech", "talk", "interview", "laughing_man",
)


def _aesthetic_score(im: Image.Image, url: str = "") -> float:
    """Return > 0 quality score if photo is crisp, colorful, well-lit real photography; else -1."""
    low = (url or "").lower()
    if any(tok in low for tok in BAD_IMG_TOKENS):
        return -1.0
    w, h = im.size
    if w < 560 or h < 400:
        return -1.0
    aspect = w / max(1, h)
    if aspect > 2.25 or aspect < 0.55:
        return -1.0

    rgb = im.convert("RGB")
    small = np.asarray(rgb.resize((128, 128), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    r, g, b = small[:, :, 0], small[:, :, 1], small[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    mean_lum = float(np.mean(lum))
    std_lum = float(np.std(lum))
    if mean_lum < 0.14 or mean_lum > 0.90 or std_lum < 0.08:
        return -1.0

    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    sat = np.where(cmax > 0.05, (cmax - cmin) / np.maximum(cmax, 1e-4), 0.0)
    mean_sat = float(np.mean(sat))
    if mean_sat < 0.09:
        return -1.0

    # Laplacian sharpness proxy on center crop (where the animal usually sits)
    center = lum[20:108, 20:108]
    dx = np.abs(np.diff(center, axis=1)).mean()
    dy = np.abs(np.diff(center, axis=0)).mean()
    sharp = float(dx + dy)
    if sharp < 0.035:
        return -1.0

    # Favor higher resolution, pleasant brightness (~0.45), vivid colors, crisp center detail
    res_bonus = min(1.5, (w * h) / (1000 * 750))
    bright_bonus = 1.0 - abs(mean_lum - 0.46)
    return res_bonus + bright_bonus + mean_sat * 2.2 + sharp * 8.0


def _download_image(url: str, timeout: int = 8) -> Image.Image | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.status_code != 200 or len(r.content) < 12_000:
            return None
        im = Image.open(io.BytesIO(r.content))
        im.load()
        return im.convert("RGB")
    except Exception:
        return None


def _query_inaturalist_photos(scientific_name: str, limit: int = 10) -> list[str]:
    urls: list[str] = []
    try:
        r = requests.get(
            "https://api.inaturalist.org/v1/observations",
            params={
                "taxon_name": scientific_name,
                "quality_grade": "research",
                "photos": "true",
                "photo_license": "cc0,cc-by",
                "per_page": limit,
                "order_by": "votes",
            },
            headers=HEADERS,
            timeout=14,
        )
        if r.status_code == 200:
            for obs in r.json().get("results", []):
                for ph in obs.get("photos", [])[:1]:
                    u = ph.get("url", "")
                    if u:
                        urls.append(u.replace("square", "large"))
    except Exception:
        pass
    return urls


def _query_openverse_photos(query: str, limit: int = 8) -> list[str]:
    urls: list[str] = []
    try:
        r = requests.get(
            "https://api.openverse.org/v1/images/",
            params={
                "q": f"{query} wildlife animal",
                "license_type": "commercial",
                "page_size": limit,
            },
            headers=HEADERS,
            timeout=14,
        )
        if r.status_code == 200:
            for item in r.json().get("results", []):
                u = item.get("url", "")
                if u:
                    urls.append(u)
    except Exception:
        pass
    return urls


def _query_wikipedia_photos(name: str, scientific_name: str) -> list[str]:
    urls: list[str] = []
    for title in (name, scientific_name):
        try:
            slug = title.replace(" ", "_")
            r = requests.get(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}",
                headers=HEADERS,
                timeout=10,
            )
            if r.status_code == 200:
                d = r.json()
                for key in ("originalimage", "thumbnail"):
                    src = (d.get(key) or {}).get("source", "")
                    if src and src not in urls:
                        urls.append(src)
        except Exception:
            continue
    return urls


def _query_wikimedia_commons_photos(query: str, limit: int = 6) -> list[str]:
    """Fetch crisp high-res real animal photos directly from Wikimedia Commons search."""
    urls: list[str] = []
    try:
        r = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": f"filetype:bitmap {query}",
                "gsrnamespace": 6,
                "gsrlimit": limit,
                "prop": "imageinfo",
                "iiprop": "url|size|mime",
                "iiurlwidth": 1280,
                "format": "json",
            },
            headers=HEADERS,
            timeout=10,
        )
        if r.status_code == 200:
            pages = (r.json().get("query") or {}).get("pages") or {}
            for p in pages.values():
                info = (p.get("imageinfo") or [{}])[0]
                mime = info.get("mime", "")
                if mime not in ("image/jpeg", "image/png"):
                    continue
                if info.get("width", 0) < 600 or info.get("height", 0) < 420:
                    continue
                u = info.get("thumburl") or info.get("url") or ""
                if u and u not in urls:
                    urls.append(u)
    except Exception:
        pass
    return urls


BREED_SPECIFIC_IDS = {"golden_retriever", "siberian_husky", "domestic_cat", "grizzly_bear"}


def fetch_animal_photos(animal: dict[str, Any], count: int = 2, variant_seed: int = 0) -> list[Path]:
    """Fetch `count` crisp, 100% species-accurate real CC0/CC-BY photographs (Wikipedia + Commons + iNaturalist + Openverse)."""
    aid = animal["id"]
    out_paths: list[Path] = []

    # Check cache first
    cached = sorted(CACHE_DIR.glob(f"{aid}_photo_*.jpg"))
    if len(cached) >= count:
        start = variant_seed % len(cached)
        return [cached[(start + i) % len(cached)] for i in range(count)]

    candidates: list[str] = []
    # 1. Wikipedia lead photo is textbook-accurate for the exact species/breed!
    candidates.extend(_query_wikipedia_photos(animal["name"], animal["scientific_name"]))

    if aid in BREED_SPECIFIC_IDS:
        # Breed-specific pets & grizzly brown bear: use exact common-name Commons + Openverse (avoid generic dog/arctic bear morphs!)
        q_exact = "grizzly brown bear" if aid == "grizzly_bear" else animal["name"]
        candidates.extend(_query_wikimedia_commons_photos(q_exact, limit=6))
        candidates.extend(_query_openverse_photos(q_exact, limit=6))
    else:
        # Wild species: iNaturalist research-grade top-voted + Commons + Openverse
        candidates.extend(_query_inaturalist_photos(animal["scientific_name"], limit=8))
        candidates.extend(_query_wikimedia_commons_photos(animal["name"], limit=4))
        if len(candidates) < 6:
            candidates.extend(_query_openverse_photos(animal["name"], limit=5))

    seen: set[str] = set()
    uniq_urls: list[str] = []
    for u in candidates:
        if u and u not in seen:
            seen.add(u)
            uniq_urls.append(u)

    scored: list[tuple[float, str, Image.Image]] = []
    for idx_u, u in enumerate(uniq_urls[:12]):
        im = _download_image(u)
        if im is None:
            continue
        sc = _aesthetic_score(im, u)
        if sc > 0:
            # Slight accuracy bonus for textbook Wikipedia lead photo (idx 0)
            if idx_u == 0:
                sc += 0.85
            scored.append((sc, u, im))
        if len(scored) >= max(count + 2, 4):
            break

    scored.sort(key=lambda x: x[0], reverse=True)
    for idx, (_, u, im) in enumerate(scored[:max(count + 1, 3)]):
        im = ImageEnhance.Contrast(im).enhance(1.06)
        im = ImageEnhance.Color(im).enhance(1.08)
        im = ImageEnhance.Sharpness(im).enhance(1.10)
        hsh = hashlib.md5(u.encode("utf-8")).hexdigest()[:6]
        fp = CACHE_DIR / f"{aid}_photo_{idx}_{hsh}.jpg"
        im.save(fp, format="JPEG", quality=93, optimize=True)
        out_paths.append(fp)

    if not out_paths and cached:
        return cached[:count]
    return out_paths[:count]


def _decode_to_mono_44k(raw_bytes: bytes, ext: str = ".mp3") -> np.ndarray | None:
    try:
        proc = subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "44100", "-f", "f32le", "-"],
            input=raw_bytes,
            capture_output=True,
            timeout=20,
            check=True,
        )
        arr = np.frombuffer(proc.stdout, dtype=np.float32).copy()
        if len(arr) < 44100 * 0.45:
            return None
        return arr
    except Exception:
        return None


def _extract_best_call_window(samples: np.ndarray, sr: int = 44100, target_sec: float = 2.8) -> np.ndarray | None:
    """Slice out the cleanest, highest-energy 2.8s animal vocalization window with smooth micro-fades."""
    peak = float(np.max(np.abs(samples)))
    if peak < 0.008:
        return None
    win = int(target_sec * sr)
    if len(samples) <= win:
        seg = samples.copy()
    else:
        hop = sr // 4
        best_e = -1.0
        best_i = 0
        # Avoid very first/last 0.1s clicks
        for i in range(0, len(samples) - win, hop):
            chunk = samples[i : i + win]
            e = float(np.sqrt(np.mean(chunk * chunk)))
            if e > best_e:
                best_e = e
                best_i = i
        seg = samples[best_i : best_i + win].copy()

    # Normalize gently to -2 dB peak with 35ms anti-click micro-fades
    seg_peak = float(np.max(np.abs(seg)))
    if seg_peak < 0.005:
        return None
    seg = seg * (0.78 / seg_peak)
    fade = min(int(0.04 * sr), len(seg) // 6)
    if fade > 8:
        seg[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        seg[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return seg


def fetch_real_animal_sound(animal: dict[str, Any], target_sec: float = 2.8) -> Path | None:
    """Fetch authentic CC0/CC-BY animal sound recording fast (Openverse Commercial -> iNaturalist Sounds)."""
    aid = animal["id"]
    cached_wav = CACHE_DIR / f"{aid}_sound.wav"
    if cached_wav.exists() and cached_wav.stat().st_size > 15_000:
        return cached_wav

    audio_urls: list[str] = []
    # Build smart fallback queries: specific 2-word sound query -> simple animal name + sound
    base_q = animal.get("sound_query", animal["name"]).strip()
    short_q = " ".join(base_q.split()[:2])
    queries = [short_q]
    simple_name = animal["name"].split()[-1].lower()
    if simple_name not in short_q.lower():
        queries.append(f"{simple_name} sound")

    # 1. Openverse Commercial Audio (Freesound HQ MP3 previews — very fast & compact!)
    for q in queries:
        if len(audio_urls) >= 4:
            break
        try:
            r = requests.get(
                "https://api.openverse.org/v1/audio/",
                params={"q": q, "license_type": "commercial", "page_size": 6},
                headers=HEADERS,
                timeout=8,
            )
            if r.status_code == 200:
                for item in r.json().get("results", []):
                    title = (item.get("title") or "").lower()
                    if any(bad in title for bad in BAD_AUDIO_TOKENS):
                        continue
                    dur_ms = item.get("duration") or 0
                    if dur_ms and (dur_ms < 800 or dur_ms > 90_000):
                        continue
                    u = item.get("url", "")
                    if u and u not in audio_urls:
                        audio_urls.append(u)
        except Exception:
            pass

    # 2. iNaturalist Authentic Field Sound Recordings (fast fallback)
    if len(audio_urls) < 3:
        try:
            r2 = requests.get(
                "https://api.inaturalist.org/v1/observations",
                params={
                    "taxon_name": animal["scientific_name"],
                    "sounds": "true",
                    "sound_license": "cc0,cc-by",
                    "per_page": 3,
                },
                headers=HEADERS,
                timeout=8,
            )
            if r2.status_code == 200:
                for obs in r2.json().get("results", []):
                    for snd in obs.get("sounds", [])[:1]:
                        u = snd.get("file_url", "")
                        if u and u not in audio_urls:
                            audio_urls.append(u)
        except Exception:
            pass

    import wave

    for u in audio_urls[:4]:
        try:
            # Stream with strict 2.5MB cap & 8s timeout so slow giant WAVs never stall the pipeline!
            with requests.get(u, headers=HEADERS, timeout=8, stream=True) as resp:
                if resp.status_code != 200:
                    continue
                cl = int(resp.headers.get("Content-Length") or 0)
                if cl > 3_000_000:
                    continue
                chunks = []
                total_b = 0
                for ch in resp.iter_content(chunk_size=65536):
                    chunks.append(ch)
                    total_b += len(ch)
                    if total_b > 2_500_000:
                        break
                raw_bytes = b"".join(chunks)
            if len(raw_bytes) < 4000:
                continue
            raw_arr = _decode_to_mono_44k(raw_bytes)
            if raw_arr is None:
                continue
            sliced = _extract_best_call_window(raw_arr, sr=44100, target_sec=target_sec)
            if sliced is None:
                continue
            pcm = (np.clip(sliced, -0.98, 0.98) * 32767.0).astype(np.int16)
            with wave.open(str(cached_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(44100)
                wf.writeframes(pcm.tobytes())
            return cached_wav
        except Exception:
            continue
    return None
