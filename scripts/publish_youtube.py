"""Script 04 — YouTube Data API v3 Publisher, Brand Uploader & Telegram Notifier.

Quota Budget on 1 Free GCP Project (10,000 units/day):
  - 4 Shorts x (1,600 videos.insert + 50 playlistItems.insert; cover baked in Frame 0..9) = 6,600 units
  - 1 Long   x (1,600 videos.insert + 50 thumbnails.set + 50 playlistItems.insert)        = 1,700 units
  - Optional SRT caption upload for Long (`--upload-captions`)                            =   400 units
  - TOTAL DAILY = 8,300 - 8,700 / 10,000 units (1,300+ units safety margin!)

Compliance flags strictly enforced on every upload:
  - `selfDeclaredMadeForKids: False` (General Audience / Family-Friendly)
  - `containsSyntheticMedia: False` (100% real wildlife CC0/CC-BY photos + authentic animal calls + original BGM)
  - `categoryId: "15"` (Pets & Animals)
  - `defaultLanguage: "en-US"`, `defaultAudioLanguage: "en-US"`
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

from config.settings import (
    ASSETS_DIR,
    CHANNEL_ID,
    CHANNEL_NAME,
    DAILY_LONG_SLOT,
    DAILY_SHORT_SLOTS,
    MADE_FOR_KIDS,
    PLAYLIST_CACHE_JSON,
    STATE_DIR,
    YT_CATEGORY_ID,
)
from storage.store import upsert_video_record

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/youtube",
]

LOCAL_TELEGRAM_SCRIPT = Path.home() / ".gemini" / "config" / "telegram" / "send_telegram.py"


def send_telegram_alert(message: str, files: list[Path] | None = None) -> bool:
    bot_tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if bot_tok and chat_id:
        try:
            requests.post(
                f"https://api.telegram.org/bot{bot_tok}/sendMessage",
                json={"chat_id": chat_id, "text": message},
                timeout=20,
            )
            for f in files or []:
                if not f.exists() or f.stat().st_size > 46 * 1024 * 1024:
                    continue
                ep = "sendPhoto" if f.suffix.lower() in {".png", ".jpg", ".jpeg"} else "sendDocument"
                fld = "photo" if ep == "sendPhoto" else "document"
                with open(f, "rb") as fh:
                    requests.post(f"https://api.telegram.org/bot{bot_tok}/{ep}", data={"chat_id": chat_id}, files={fld: fh}, timeout=60)
            return True
        except Exception as exc:
            print(f"[04_publish] Telegram warn: {exc}", flush=True)
            return False
    if LOCAL_TELEGRAM_SCRIPT.exists():
        cmd = ["python", str(LOCAL_TELEGRAM_SCRIPT), "--message", message]
        valid = [str(f) for f in (files or []) if f.exists()]
        if valid:
            cmd.extend(["--files", *valid])
        return subprocess.run(cmd, capture_output=True, text=True, timeout=120).returncode == 0
    return False


def _materialize_token(env_var: str, local_path: Path) -> Path | None:
    raw = os.environ.get(env_var, "").strip()
    if raw:
        tmp = Path(tempfile.gettempdir()) / f"zbs_{env_var.lower()}.json"
        tmp.write_bytes(base64.b64decode(raw))
        return tmp
    return local_path if local_path.exists() else None


def _sanitize_yt_text(text: str) -> str:
    """Remove characters rejected by YouTube Data API v3 (`<`, `>`) and normalize horizontal spacing."""
    out = re.sub(r"[<>]+", "", text or "")
    out = re.sub(r"[ \t]{2,}", " ", out)
    return out.strip()


def _is_transient_http_error(exc: Exception) -> tuple[bool, int | None, bool]:
    """Return (is_transient, http_status, is_quota_exceeded)."""
    status = getattr(getattr(exc, "resp", None), "status", None)
    content = ""
    try:
        raw_c = getattr(exc, "content", b"")
        content = raw_c.decode("utf-8", errors="ignore") if isinstance(raw_c, bytes) else str(raw_c or "")
    except Exception:
        content = str(exc)
    low = content.lower()
    if status == 403 and ("quotaexceeded" in low or "dailylimitexceeded" in low):
        return False, status, True
    if status in (429, 500, 502, 503, 504):
        return True, status, False
    return isinstance(exc, (TimeoutError, ConnectionError, OSError, BrokenPipeError)), status, False


def _execute_with_retry(fn: Any, label: str, max_retries: int = 5) -> Any:
    """Execute a YouTube API call with exponential backoff + jitter on transient network/5xx/429 errors."""
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            transient, status, is_quota = _is_transient_http_error(exc)
            if is_quota:
                print(f"[04_publish] QUOTA_EXCEEDED during {label}: {exc}", flush=True)
                raise
            if not transient or attempt >= max_retries - 1:
                raise
            wait_s = min(45.0, (2.0 ** attempt) + random.uniform(0.3, 1.4))
            print(f"[04_publish] Retry {attempt + 1}/{max_retries - 1} for {label} (status={status}): {exc} -> wait {wait_s:.1f}s", flush=True)
            time.sleep(wait_s)
    raise RuntimeError(f"{label} failed: {last_exc}")


def get_youtube_client() -> Any:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    tok_path = _materialize_token("YT_OAUTH_TOKEN_B64", STATE_DIR / "yt_oauth_token.json")
    if not tok_path:
        raise RuntimeError(
            "Missing YouTube OAuth token (`state/yt_oauth_token.json` or `YT_OAUTH_TOKEN_B64`). "
            "Run `python -m scripts.publish_youtube --auth-api` after placing `state/client_secrets.json`."
        )
    creds = Credentials.from_authorized_user_file(str(tok_path), SCOPES)
    if creds.expired and creds.refresh_token:
        _execute_with_retry(lambda: creds.refresh(Request()), "oauth_refresh", max_retries=3)
        # Persist refreshed token locally if running on local disk
        if tok_path == STATE_DIR / "yt_oauth_token.json":
            tok_path.write_text(creds.to_json(), encoding="utf-8")
            (STATE_DIR / "yt_oauth_token.b64").write_text(
                base64.b64encode(creds.to_json().encode("utf-8")).decode("ascii"),
                encoding="utf-8",
            )
    return build("youtube", "v3", credentials=creds)


def _assert_expected_channel(yt: Any) -> str:
    """Abort immediately if OAuth credentials point to any channel other than CHANNEL_ID."""
    ch_resp = _execute_with_retry(lambda: yt.channels().list(part="snippet", mine=True).execute(), "channel_verify", max_retries=3)
    items = ch_resp.get("items", [])
    if not items:
        raise RuntimeError("No YouTube channel found on authorized OAuth credentials.")
    ch = items[0]
    cid = ch.get("id", "")
    sn = ch.get("snippet", {})
    title = sn.get("title", "")
    handle = sn.get("customUrl", "")
    if cid != CHANNEL_ID:
        raise RuntimeError(
            f"WRONG YOUTUBE CHANNEL AUTHORIZED! Got '{title}' ({handle}, id={cid}), "
            f"expected '{CHANNEL_NAME}' (id={CHANNEL_ID}). Aborting cleanly without saving/uploading."
        )
    return title


def run_oauth_auth() -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    secrets = STATE_DIR / "client_secrets.json"
    if not secrets.exists():
        raise FileNotFoundError(f"Place Google Desktop OAuth JSON at {secrets} first.")
    flow = InstalledAppFlow.from_client_secrets_file(str(secrets), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    yt = build("youtube", "v3", credentials=creds)
    ch_title = _assert_expected_channel(yt)
    tok_json = creds.to_json()
    (STATE_DIR / "yt_oauth_token.json").write_text(tok_json, encoding="utf-8")
    b64 = base64.b64encode(tok_json.encode("utf-8")).decode("ascii")
    (STATE_DIR / "yt_oauth_token.b64").write_text(b64, encoding="utf-8")
    print(f"[04_publish] OAuth SUCCESS for verified channel '{ch_title}' ({CHANNEL_ID})! Saved token & base64 to {STATE_DIR}", flush=True)


def upload_brand_assets_via_api() -> None:
    """Upload Banner (2560x1440) and Video Watermark (150x150) directly via official YouTube Data API v3."""
    from googleapiclient.http import MediaFileUpload

    yt = get_youtube_client()
    _assert_expected_channel(yt)
    # Verify connected channel matches ZooBeat Studio
    ch_resp = yt.channels().list(part="snippet,brandingSettings", mine=True).execute()
    items = ch_resp.get("items", [])
    if not items:
        raise RuntimeError("No YouTube channel found on authorized OAuth token.")
    ch = items[0]
    cid = ch["id"]
    print(f"[04_brand] Connected to channel: {ch['snippet']['title']} ({cid})", flush=True)

    # 1. Banner upload
    banner_p = ASSETS_DIR / "banner_2560x1440.png"
    if banner_p.exists():
        b_res = yt.channelBanners().insert(
            media_body=MediaFileUpload(str(banner_p), mimetype="image/png")
        ).execute()
        banner_url = b_res.get("url", "")
        if banner_url:
            branding = ch.get("brandingSettings", {})
            branding.setdefault("image", {})["bannerExternalUrl"] = banner_url
            yt.channels().update(
                part="brandingSettings",
                body={"id": cid, "brandingSettings": branding},
            ).execute()
            print(f"[04_brand] Uploaded & applied Banner: {banner_url}", flush=True)

    # 2. Watermark upload (entire video)
    wm_p = ASSETS_DIR / "watermark_150x150.png"
    if wm_p.exists():
        yt.watermarks().set(
            channelId=cid,
            body={
                "timing": {"type": "offsetFromStart", "offsetMs": "0"},
                "position": {"type": "corner", "cornerPosition": "bottomRight"},
            },
            media_body=MediaFileUpload(str(wm_p), mimetype="image/png"),
        ).execute()
        print("[04_brand] Uploaded & applied Video Watermark (entire video)!", flush=True)


def _resolve_or_create_playlist(yt: Any, title: str) -> str:
    cache: dict[str, str] = {}
    if PLAYLIST_CACHE_JSON.exists():
        try:
            cache = json.loads(PLAYLIST_CACHE_JSON.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    if title in cache:
        return cache[title]
    resp = yt.playlists().list(part="snippet", mine=True, maxResults=50).execute()
    for it in resp.get("items", []):
        t = (it.get("snippet", {}).get("title") or "").strip()
        if t:
            cache[t] = it["id"]
    if title not in cache:
        created = yt.playlists().insert(
            part="snippet,status",
            body={
                "snippet": {"title": title, "description": f"{title} — Official playlist on {CHANNEL_NAME}."},
                "status": {"privacyStatus": "public"},
            },
        ).execute()
        cache[title] = created["id"]
    PLAYLIST_CACHE_JSON.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    return cache.get(title, "")


def compute_schedule_utc(preferred_slot: int, fmt: str) -> tuple[datetime, str]:
    now_utc = datetime.now(timezone.utc)
    booked: set[str] = set()
    reg_path = STATE_DIR / "registry_videos.json"
    if reg_path.exists():
        try:
            for v in json.loads(reg_path.read_text(encoding="utf-8")):
                if v.get("status") == "uploaded" and v.get("scheduled_for") and v.get("format") == fmt:
                    booked.add(v["scheduled_for"].replace(" UTC", "").strip())
        except Exception:
            pass

    if fmt == "long":
        slots_t = [DAILY_LONG_SLOT["time_utc"]]
    else:
        pref = next((s for s in DAILY_SHORT_SLOTS if s["slot"] == preferred_slot), DAILY_SHORT_SLOTS[0])
        slots_t = [pref["time_utc"]] + [s["time_utc"] for s in DAILY_SHORT_SLOTS if s["time_utc"] != pref["time_utc"]]

    for d_off in range(0, 45):
        day = now_utc + timedelta(days=d_off)
        for st_str in slots_t:
            hh, mm = map(int, st_str.split(":"))
            cand = day.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if cand <= now_utc + timedelta(minutes=25):
                continue
            if cand.strftime("%Y-%m-%d %H:%M") not in booked:
                return cand, cand.strftime("%Y-%m-%dT%H:%M:%SZ")
    fb = (now_utc + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    return fb, fb.strftime("%Y-%m-%dT%H:%M:%SZ")


def publish_job(job_dir: Path, backend: str = "api", mode: str = "public", upload_captions: bool = False) -> dict[str, Any]:
    plan = json.loads((job_dir / "plan.json").read_text(encoding="utf-8"))
    mp4 = Path(plan["video_path"])
    fmt = plan["format"]
    pillar = plan["pillar"]

    if backend == "dry-run":
        print(f"[04_publish] DRY-RUN ready: {plan['title']} ({mp4})", flush=True)
        return {"status": "dry-run", "job_id": plan["job_id"]}

    from googleapiclient.http import MediaFileUpload

    yt = get_youtube_client()
    _assert_expected_channel(yt)
    status_body: dict[str, Any] = {
        "selfDeclaredMadeForKids": MADE_FOR_KIDS,
        "containsSyntheticMedia": False,
        "embeddable": True,
        "publicStatsViewable": True,
    }
    sched_str = ""
    if mode == "scheduled":
        dt_obj, iso_utc = compute_schedule_utc(int(plan.get("slot", 1)), fmt)
        status_body["privacyStatus"] = "private"
        status_body["publishAt"] = iso_utc
        sched_str = dt_obj.strftime("%Y-%m-%d %H:%M UTC")
    else:
        status_body["privacyStatus"] = mode if mode in ("public", "unlisted", "private") else "unlisted"

    clean_tags = [_sanitize_yt_text(str(t))[:60] for t in plan.get("tags", []) if _sanitize_yt_text(str(t))][:25]
    body = {
        "snippet": {
            "title": _sanitize_yt_text(plan["title"])[:100],
            "description": _sanitize_yt_text(plan["description"])[:4950],
            "tags": clean_tags,
            "categoryId": YT_CATEGORY_ID,
            "defaultLanguage": "en-US",
            "defaultAudioLanguage": "en-US",
        },
        "status": status_body,
    }

    req = yt.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(mp4), mimetype="video/mp4", resumable=True, chunksize=4 * 1024 * 1024),
    )
    resp = None
    chunk_err_count = 0
    while resp is None:
        try:
            _, resp = req.next_chunk()
            chunk_err_count = 0
        except Exception as exc:
            transient, status, is_quota = _is_transient_http_error(exc)
            if is_quota:
                print(f"[04_publish] QUOTA_EXCEEDED during video upload: {exc}", flush=True)
                raise
            chunk_err_count += 1
            if not transient or chunk_err_count > 6:
                raise
            wait_s = min(60.0, (2.0 ** (chunk_err_count - 1)) + random.uniform(0.3, 1.5))
            print(f"[04_publish] Upload chunk retry {chunk_err_count}/6 (status={status}): {exc} -> wait {wait_s:.1f}s", flush=True)
            time.sleep(wait_s)

    vid = resp["id"]
    url = f"https://www.youtube.com/shorts/{vid}" if fmt == "short" else f"https://www.youtube.com/watch?v={vid}"
    print(f"[04_publish] UPLOADED: {url} (mode={mode})", flush=True)

    # Thumbnail for Long (Shorts already bake cover into Frame 0..9, saving 50 API units/Short!)
    if fmt == "long":
        thumb = Path(plan.get("thumbnail_path", ""))
        if thumb.exists():
            try:
                _execute_with_retry(
                    lambda: yt.thumbnails().set(
                        videoId=vid,
                        media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg"),
                    ).execute(),
                    "thumbnails.set",
                )
            except Exception as exc:
                print(f"[04_publish] Thumbnail warn: {exc}", flush=True)

    # Add to Pillar Playlist (50 units)
    pl_title = plan.get("playlist_title", "")
    if pl_title:
        try:
            pl_id = _resolve_or_create_playlist(yt, pl_title)
            if pl_id:
                _execute_with_retry(
                    lambda: yt.playlistItems().insert(
                        part="snippet",
                        body={"snippet": {"playlistId": pl_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}},
                    ).execute(),
                    "playlistItems.insert",
                )
        except Exception as exc:
            print(f"[04_publish] Playlist warn: {exc}", flush=True)

    # Optional SRT English Captions Upload for Long-Form SEO/AEO (400 units)
    if upload_captions and fmt == "long":
        srt_p = job_dir / "captions_en.srt"
        if srt_p.exists():
            try:
                _execute_with_retry(
                    lambda: yt.captions().insert(
                        part="snippet",
                        body={"snippet": {"videoId": vid, "language": "en", "name": "English", "isDraft": False}},
                        media_body=MediaFileUpload(str(srt_p), mimetype="application/octet-stream"),
                    ).execute(),
                    "captions.insert",
                )
            except Exception as exc:
                print(f"[04_publish] Captions warn: {exc}", flush=True)

    upsert_video_record(
        job_id=plan["job_id"],
        episode_key=plan["episode_key"],
        fmt=fmt,
        pillar=pillar,
        title=plan["title"],
        status="uploaded",
        youtube_video_id=vid,
        youtube_url=url,
        visibility=mode,
        scheduled_for=sched_str,
        duration_sec=float(plan.get("duration_sec", 0.0)),
    )

    msg = (
        f"🎧 {CHANNEL_NAME} — Uploaded {fmt.upper()}!\n"
        f"• Title: {plan['title']}\n"
        f"• Pillar: {pillar} | Duration: {plan.get('duration_sec', 0)}s\n"
        f"• Mode: {mode} {('(' + sched_str + ')') if sched_str else ''}\n"
        f"• URL: {url}\n"
        f"• Pinned Comment: {plan.get('pinned_comment', '')}"
    )
    img_preview = Path(plan["cover_path"] if fmt == "short" else plan["thumbnail_path"])
    send_telegram_alert(msg, [img_preview] if img_preview.exists() else [])
    return {"status": "uploaded", "video_id": vid, "url": url, "mode": mode}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth-api", action="store_true")
    ap.add_argument("--upload-brand", action="store_true")
    ap.add_argument("--job-dir")
    ap.add_argument("--backend", choices=["api", "dry-run"], default="api")
    ap.add_argument("--mode", choices=["public", "scheduled", "unlisted", "private"], default="public")
    ap.add_argument("--upload-captions", action="store_true")
    args = ap.parse_args()
    if args.auth_api:
        run_oauth_auth()
    elif args.upload_brand:
        upload_brand_assets_via_api()
    elif args.job_dir:
        publish_job(Path(args.job_dir), backend=args.backend, mode=args.mode, upload_captions=args.upload_captions)
    else:
        ap.error("Specify --auth-api, --upload-brand, or --job-dir")
