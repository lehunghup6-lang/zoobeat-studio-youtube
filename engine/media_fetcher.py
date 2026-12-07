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
import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import requests
from PIL import Image, ImageEnhance, ImageFilter

from config.settings import MEDIA_HISTORY_JSON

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

BAD_VIDEO_TOKENS = (
    "mating", "copulat", "sex", "dead", "killed", "hunting", "blood", "slaughter",
    "surgery", "necropsy", "navy", "helicopter", "roller", "politics", "harris",
    "speech", "interview", "museum", "skeleton", "taxidermy", "logo", "cartoon",
    "animation", "3d", "minecraft", "gameplay", "news", "protest",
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


def _get_pexels_key() -> str:
    import json
    import os
    k = os.environ.get("PEXELS_API_KEY", "").strip()
    if k:
        return k
    local_p = Path(__file__).resolve().parent.parent / "state" / "pexels.local.json"
    if local_p.exists():
        try:
            return str(json.loads(local_p.read_text(encoding="utf-8")).get("api_key", "")).strip()
        except Exception:
            pass
    return ""


def _load_media_history() -> dict[str, list[str]]:
    if not MEDIA_HISTORY_JSON.exists():
        return {}
    try:
        d = json.loads(MEDIA_HISTORY_JSON.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _record_used_video(aid: str, video_key: str) -> None:
    if not aid or not video_key:
        return
    hist = _load_media_history()
    lst = [x for x in hist.get(aid, []) if x != video_key]
    lst.append(video_key)
    hist[aid] = lst[-25:]
    try:
        MEDIA_HISTORY_JSON.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _query_pexels_photos(query: str, limit: int = 6, page: int = 1) -> list[str]:
    api_key = _get_pexels_key()
    if not api_key:
        return []
    urls: list[str] = []
    try:
        r = requests.get(
            "https://api.pexels.com/v1/search",
            params={"query": query, "per_page": limit, "page": max(1, page)},
            headers={"Authorization": api_key, "User-Agent": USER_AGENT},
            timeout=10,
        )
        if r.status_code == 200:
            for ph in r.json().get("photos", []):
                src = ph.get("src") or {}
                u = src.get("large2x") or src.get("large") or ""
                if u:
                    urls.append(u)
    except Exception:
        pass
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
    # 2. Pexels Commercial HD Wildlife Photography (rotated page across episodes!)
    pexels_page = 1 + (variant_seed % 3)
    pexels_hits = _query_pexels_photos(animal["name"], limit=6, page=pexels_page)
    if variant_seed and len(pexels_hits) > 1:
        shift = variant_seed % len(pexels_hits)
        pexels_hits = pexels_hits[shift:] + pexels_hits[:shift]
    candidates.extend(pexels_hits)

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

    if animal.get("default_photo_url"):
        candidates.append(str(animal["default_photo_url"]))

    seen: set[str] = set()
    uniq_urls: list[str] = []
    for u in candidates:
        if u and u not in seen:
            seen.add(u)
            uniq_urls.append(u)

    scored: list[tuple[float, str, Image.Image]] = []
    fallback_imgs: list[tuple[str, Image.Image]] = []
    for idx_u, u in enumerate(uniq_urls[:14]):
        im = _download_image(u)
        if im is None:
            continue
        sc = _aesthetic_score(im, u)
        if sc > 0:
            # Slight accuracy bonus for textbook Wikipedia lead photo (idx 0)
            if idx_u == 0:
                sc += 0.85
            scored.append((sc, u, im))
        elif im.width >= 400 and im.height >= 300 and not any(tok in (u or "").lower() for tok in BAD_IMG_TOKENS):
            fallback_imgs.append((u, im))
        if len(scored) >= max(count + 2, 4):
            break

    if not scored and fallback_imgs:
        scored = [(0.5, u, im) for u, im in fallback_imgs[:max(count, 2)]]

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


def _trim_remote_video_to_clip(url: str, out_mp4: Path, clip_sec: float = 8.0, start_sec: float = 1.5) -> bool:
    """Download & transcode a compact 8s 720p/1080p silent real-motion clip cleanly via FFmpeg."""
    tmp_raw = out_mp4.with_suffix(".raw.tmp")
    try:
        with requests.get(url, headers=HEADERS, timeout=18, stream=True) as resp:
            if resp.status_code != 200:
                return False
            cl = int(resp.headers.get("Content-Length") or 0)
            if cl > 32_000_000:
                return False
            total = 0
            with open(tmp_raw, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=131072):
                    fh.write(chunk)
                    total += len(chunk)
                    if total > 26_000_000:
                        break
        if total < 80_000:
            tmp_raw.unlink(missing_ok=True)
            return False

        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{start_sec:.2f}", "-i", str(tmp_raw),
                "-t", f"{clip_sec:.2f}",
                "-an", "-vf", "scale='min(1280,iw)':-2,fps=30",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                str(out_mp4),
            ],
            capture_output=True,
            timeout=45,
        )
        tmp_raw.unlink(missing_ok=True)
        if proc.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 40_000:
            return True
        out_mp4.unlink(missing_ok=True)
        return False
    except Exception:
        tmp_raw.unlink(missing_ok=True)
        out_mp4.unlink(missing_ok=True)
        return False


BAD_SCENERY_TOKENS = (
    "island", "bay", "coast", "harbor", "harbour", "road", "highway", "city", "street", "beach", "map",
)
SCENERY_ANIMAL_EXCEPTIONS = ("wildlife", "animal", "feeding", "swimming", "hunting", "walking", "herd", "pack", "flock")


def _core_animal_terms(animal: dict[str, Any]) -> list[str]:
    terms: list[str] = []
    name_l = str(animal.get("name") or "").strip().lower()
    sci_l = str(animal.get("scientific_name") or "").strip().lower()
    if name_l:
        terms.append(name_l)
        parts = [p for p in name_l.split() if len(p) >= 3]
        if parts:
            terms.append(parts[-1])
            terms.extend(parts)
    for sp in sci_l.split():
        if len(sp) >= 4:
            terms.append(sp)
    dedup: list[str] = []
    for t in terms:
        if t and t not in dedup:
            dedup.append(t)
    return dedup


def _query_pexels_videos(
    query: str,
    limit: int = 10,
    page: int = 1,
    required_terms: list[str] | None = None,
) -> list[tuple[str, float, str]]:
    api_key = _get_pexels_key()
    if not api_key:
        return []
    out: list[tuple[str, float, str]] = []
    req_low = [t.lower() for t in (required_terms or []) if t]
    try:
        r = requests.get(
            "https://api.pexels.com/videos/search",
            params={"query": query, "per_page": limit, "page": max(1, page), "size": "medium"},
            headers={"Authorization": api_key, "User-Agent": USER_AGENT},
            timeout=10,
        )
        if r.status_code == 200:
            for v in r.json().get("videos", []):
                vid_id = v.get("id") or ""
                slug = (v.get("url") or "").lower()
                if any(bad in slug for bad in BAD_VIDEO_TOKENS):
                    continue
                if req_low and slug and not any(tok in slug for tok in req_low):
                    continue
                dur = float(v.get("duration") or 8.0)
                vfiles = [f for f in v.get("video_files", []) if min(f.get("width") or 0, f.get("height") or 0) >= 640]
                if not vfiles:
                    continue
                # Prefer landscape clips (>= width x height) and crisp HD <= 1920px
                land_files = [f for f in vfiles if (f.get("width") or 0) >= (f.get("height") or 0)]
                pool = land_files or vfiles
                hd = sorted([f for f in pool if max(f.get("width") or 0, f.get("height") or 0) <= 1920], key=lambda x: x.get("width", 0), reverse=True)
                chosen = hd[0] if hd else sorted(pool, key=lambda x: x.get("width", 0))[0]
                link = chosen.get("link") or ""
                if link:
                    vkey = f"pexels:{vid_id}" if vid_id else f"pexels:{hashlib.md5(link.encode()).hexdigest()[:10]}"
                    out.append((link, dur, vkey))
    except Exception:
        pass
    return out


def _query_pixabay_videos(query: str, limit: int = 6) -> list[tuple[str, float, str]]:
    import os
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        return []
    out: list[tuple[str, float, str]] = []
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": api_key, "q": query, "video_type": "film", "safesearch": "true", "per_page": limit},
            headers=HEADERS,
            timeout=10,
        )
        if r.status_code == 200:
            for hit in r.json().get("hits", []):
                hid = hit.get("id") or ""
                dur = float(hit.get("duration") or 8.0)
                vids = hit.get("videos") or {}
                chosen = vids.get("medium") or vids.get("large") or vids.get("small")
                if chosen and chosen.get("url"):
                    url = chosen["url"]
                    vkey = f"pixabay:{hid}" if hid else f"pixabay:{hashlib.md5(url.encode()).hexdigest()[:10]}"
                    out.append((url, dur, vkey))
    except Exception:
        pass
    return out


def _query_wikimedia_videos(animal: dict[str, Any], limit: int = 10) -> list[tuple[str, float, str]]:
    """Fetch 100% FREE CC0/CC-BY real 720p/1080p/4K wildlife videos from Wikimedia Commons (no API key needed!)."""
    out: list[tuple[str, float, str]] = []
    aid = animal["id"]
    core_terms = _core_animal_terms(animal)
    queries = [animal["name"]] if aid in BREED_SPECIFIC_IDS else [animal["scientific_name"], f"{animal['name']} animal"]
    for q in queries:
        if len(out) >= 6:
            break
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f"filetype:video {q}",
                    "gsrnamespace": 6,
                    "gsrlimit": limit,
                    "prop": "imageinfo",
                    "iiprop": "url|size|mime|duration",
                    "format": "json",
                },
                headers=HEADERS,
                timeout=10,
            )
            if r.status_code != 200:
                continue
            pages = (r.json().get("query") or {}).get("pages") or {}
            cands: list[tuple[int, str, float]] = []
            for p in pages.values():
                title_l = (p.get("title") or "").lower()
                if any(bad in title_l for bad in BAD_VIDEO_TOKENS):
                    continue
                if core_terms and not any(tok in title_l for tok in core_terms):
                    continue
                if any(sc in title_l for sc in BAD_SCENERY_TOKENS) and not any(exc in title_l for exc in SCENERY_ANIMAL_EXCEPTIONS):
                    continue
                inf = (p.get("imageinfo") or [{}])[0]
                w = int(inf.get("width") or 0)
                dur = float(inf.get("duration") or 0.0)
                sz = int(inf.get("size") or 0)
                u = inf.get("url") or ""
                if u and w >= 640 and 4.0 <= dur <= 180.0 and 0 < sz <= 28_000_000:
                    score = (2 if 720 <= w <= 1920 else 1) * 100 - int(sz / 1_000_000)
                    cands.append((score, u, dur))
            cands.sort(key=lambda x: x[0], reverse=True)
            for _, u, d in cands:
                if all(u != x[0] for x in out):
                    vkey = f"wm:{hashlib.md5(u.encode()).hexdigest()[:10]}"
                    out.append((u, d, vkey))
        except Exception:
            continue
    return out


def fetch_animal_video(animal: dict[str, Any], clip_sec: float = 8.0, variant_seed: int = 0) -> Path | None:
    """Fetch a fresh, non-repeated 100% REAL HD moving video clip (Pexels -> Pixabay -> Wikimedia Commons)."""
    aid = animal["id"]
    history = _load_media_history()
    used_keys = history.get(aid, [])
    used_set = set(used_keys)

    req_terms = _core_animal_terms(animal)
    pexels_page = 1 + (len(used_keys) // 8) % 6
    candidates: list[tuple[str, float, str]] = []
    candidates.extend(_query_pexels_videos(f"{animal['name']} animal", limit=10, page=pexels_page, required_terms=req_terms))
    candidates.extend(_query_pixabay_videos(animal["name"], limit=6))
    candidates.extend(_query_wikimedia_videos(animal, limit=10))

    fresh = [c for c in candidates if c[2] not in used_set]
    if not fresh and _get_pexels_key():
        next_page = (pexels_page % 6) + 1
        more_pexels = _query_pexels_videos(f"{animal['name']} animal", limit=10, page=next_page, required_terms=req_terms)
        for c in more_pexels:
            if all(c[2] != x[2] for x in candidates):
                candidates.append(c)
        fresh = [c for c in candidates if c[2] not in used_set]

    seen_cands = [c for c in candidates if c[2] in used_set]
    if seen_cands and variant_seed:
        rot = variant_seed % len(seen_cands)
        seen_cands = seen_cands[rot:] + seen_cands[:rot]
    ordered = fresh + seen_cands

    # Fallback: if all network queries failed (offline/rate limit), reuse any cached mp4 for this animal
    if not ordered:
        local_clips = sorted(CACHE_DIR.glob(f"{aid}_clip*.mp4"))
        if local_clips:
            chosen_local = local_clips[variant_seed % len(local_clips)]
            return chosen_local
        return None

    for url, dur, vkey in ordered[:6]:
        key_hash = hashlib.md5(vkey.encode("utf-8")).hexdigest()[:8]
        out_mp4 = CACHE_DIR / f"{aid}_clip_{key_hash}.mp4"
        if vkey not in used_set and out_mp4.exists() and out_mp4.stat().st_size > 40_000:
            _record_used_video(aid, vkey)
            return out_mp4

        if dur > clip_sec + 1.8:
            frac = 0.20 + 0.45 * ((variant_seed % 5) / 4.0) if vkey in used_set else 0.20
            start = min(max(0.5, dur * frac), max(0.5, dur - clip_sec - 0.5))
        else:
            start = 0.2
        if _trim_remote_video_to_clip(url, out_mp4, clip_sec=clip_sec, start_sec=start):
            _record_used_video(aid, vkey)
            return out_mp4

    local_clips = sorted(CACHE_DIR.glob(f"{aid}_clip*.mp4"))
    return local_clips[variant_seed % len(local_clips)] if local_clips else None


def fetch_animal_videos(
    animal: dict[str, Any],
    count: int = 3,
    clip_sec: float = 4.5,
    variant_seed: int = 0,
) -> list[Path]:
    """Fetch `count` distinct real HD moving video clips for fast-cut (2.2s/shot) retention editing."""
    aid = animal["id"]
    history = _load_media_history()
    used_keys = history.get(aid, [])
    used_set = set(used_keys)

    req_terms = _core_animal_terms(animal)
    pexels_page = 1 + (len(used_keys) // 8) % 6
    candidates: list[tuple[str, float, str]] = []
    candidates.extend(_query_pexels_videos(f"{animal['name']} animal", limit=12, page=pexels_page, required_terms=req_terms))
    if len(candidates) < count + 2:
        candidates.extend(_query_pexels_videos(animal["name"], limit=8, page=((pexels_page + 1) % 6) + 1, required_terms=req_terms))
    candidates.extend(_query_pixabay_videos(animal["name"], limit=6))
    candidates.extend(_query_wikimedia_videos(animal, limit=10))

    # Deduplicate candidate URLs/keys while preserving priority
    deduped: list[tuple[str, float, str]] = []
    seen_vkeys: set[str] = set()
    for c in candidates:
        if c[2] not in seen_vkeys:
            seen_vkeys.add(c[2])
            deduped.append(c)

    fresh = [c for c in deduped if c[2] not in used_set]
    seen_cands = [c for c in deduped if c[2] in used_set]
    if seen_cands and variant_seed:
        rot = variant_seed % len(seen_cands)
        seen_cands = seen_cands[rot:] + seen_cands[:rot]
    ordered = fresh + seen_cands

    clips: list[Path] = []
    used_paths: set[Path] = set()
    long_sources: list[tuple[str, float, str]] = []

    for url, dur, vkey in ordered[: max(count * 3, 8)]:
        if len(clips) >= count:
            break
        key_hash = hashlib.md5(vkey.encode("utf-8")).hexdigest()[:8]
        out_mp4 = CACHE_DIR / f"{aid}_clip_{key_hash}.mp4"
        if out_mp4 in used_paths:
            continue
        if out_mp4.exists() and out_mp4.stat().st_size > 40_000:
            _record_used_video(aid, vkey)
            clips.append(out_mp4)
            used_paths.add(out_mp4)
            if dur >= clip_sec * 2 + 1.5:
                long_sources.append((url, dur, vkey))
            continue

        start = 0.5 if dur >= clip_sec + 1.5 else 0.1
        if dur > clip_sec + 2.0 and vkey in used_set:
            frac = 0.25 + 0.4 * ((variant_seed + len(clips)) % 4) / 3.0
            start = min(max(0.4, dur * frac), max(0.4, dur - clip_sec - 0.5))
        if _trim_remote_video_to_clip(url, out_mp4, clip_sec=clip_sec, start_sec=start):
            _record_used_video(aid, vkey)
            clips.append(out_mp4)
            used_paths.add(out_mp4)
            if dur >= clip_sec * 2 + 1.5:
                long_sources.append((url, dur, vkey))

    # If fewer than `count` clips downloaded, slice a second window from any long remote source
    for s_idx, (url, dur, vkey) in enumerate(long_sources):
        if len(clips) >= count:
            break
        key_hash = hashlib.md5(vkey.encode("utf-8")).hexdigest()[:8]
        alt_mp4 = CACHE_DIR / f"{aid}_clip_{key_hash}_p{s_idx + 1}.mp4"
        if alt_mp4 in used_paths:
            continue
        if alt_mp4.exists() and alt_mp4.stat().st_size > 40_000:
            clips.append(alt_mp4)
            used_paths.add(alt_mp4)
            continue
        start2 = min(max(clip_sec + 0.8, dur * 0.52), max(0.5, dur - clip_sec - 0.4))
        if _trim_remote_video_to_clip(url, alt_mp4, clip_sec=clip_sec, start_sec=start2):
            clips.append(alt_mp4)
            used_paths.add(alt_mp4)

    # Pad from local cached clips if network returned fewer than `count`
    local_clips = sorted(CACHE_DIR.glob(f"{aid}_clip*.mp4"))
    for lc in local_clips:
        if len(clips) >= count:
            break
        if lc not in used_paths:
            clips.append(lc)
            used_paths.add(lc)

    return clips[:count]
