"""Automated Rate-Limit-Safe YouTube Thumbnail Refresher & Stale Long Rescue Worker.

Processes queued custom 1280x720 thumbnails in `state/thumb_refresh_queue.json`,
uploads at most `--max-per-run` per execution to respect YouTube's rolling
`uploadRateLimitExceeded` window, cleans up uploaded temporary JPEGs from
`assets/pending_thumbs/` by default, and safely exits 0 on rate-limit/quota
deferrals so GitHub Actions retries cleanly on the next scheduled cycle.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from config.settings import CHANNEL_ID, ROOT_DIR, STATE_DIR
from scripts.publish_youtube import (
    _assert_expected_channel,
    _execute_with_retry,
    get_youtube_client,
    send_telegram_alert,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

QUEUE_PATH = STATE_DIR / "thumb_refresh_queue.json"
PENDING_DIR = ROOT_DIR / "assets" / "pending_thumbs"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso(ts: str) -> datetime | None:
    clean = (ts or "").strip()
    if not clean:
        return None
    try:
        return datetime.fromisoformat(clean.replace("Z", "+00:00"))
    except Exception:
        return None


def _load_queue() -> list[dict[str, Any]]:
    if not QUEUE_PATH.exists():
        return []
    try:
        data = json.loads(QUEUE_PATH.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_queue(items: list[dict[str, Any]]) -> None:
    QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
    QUEUE_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _parse_iso_duration_sec(iso_dur: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_dur or "")
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def _is_rate_or_quota_error(exc: Exception) -> tuple[bool, str]:
    status = getattr(getattr(exc, "resp", None), "status", None)
    raw_c = getattr(exc, "content", b"")
    try:
        content = raw_c.decode("utf-8", errors="ignore") if isinstance(raw_c, bytes) else str(raw_c or "")
    except Exception:
        content = str(exc)
    low = content.lower()
    if status == 429 or "uploadratelimitexceeded" in low:
        return True, f"HTTP 429 uploadRateLimitExceeded"
    if status == 403 and ("quotaexceeded" in low or "dailylimitexceeded" in low):
        return True, f"HTTP 403 quotaExceeded"
    return False, f"HTTP {status}: {content[:180]}" if status else str(exc)[:180]


def _enqueue_stale_longs(yt: Any, queue: list[dict[str, Any]], max_add: int = 2) -> int:
    """Optionally inspect public Long videos (>48h old, <50 views) and render fresh Editorial v7.2 thumbs."""
    from engine.media_fetcher import fetch_animal_photos
    from engine.thumbnail_maker import generate_landscape_thumbnail
    from scripts.plan_episode import load_catalog

    ch = _execute_with_retry(
        lambda: yt.channels().list(part="contentDetails", id=CHANNEL_ID).execute(),
        "channels.list",
        max_retries=3,
    )
    items = ch.get("items") or []
    if not items:
        return 0
    uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = _execute_with_retry(
        lambda: yt.playlistItems().list(part="contentDetails", playlistId=uploads_id, maxResults=50).execute(),
        "playlistItems.list",
        max_retries=3,
    )
    vids = [it["contentDetails"]["videoId"] for it in (pl.get("items") or [])]
    if not vids:
        return 0

    details = _execute_with_retry(
        lambda: yt.videos().list(part="snippet,contentDetails,status,statistics", id=",".join(vids)).execute(),
        "videos.list",
        max_retries=3,
    )

    now = datetime.now(timezone.utc)
    cutoff_old = now - timedelta(hours=48)
    cutoff_recent_refresh = now - timedelta(days=14)

    skip_ids: set[str] = set()
    for row in queue:
        vid = str(row.get("video_id") or "")
        if not vid:
            continue
        if row.get("status") == "pending":
            skip_ids.add(vid)
        elif row.get("status") == "done":
            dt = _parse_iso(str(row.get("uploaded_at") or ""))
            if dt and dt >= cutoff_recent_refresh:
                skip_ids.add(vid)

    catalog = load_catalog()
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    added = 0

    for v in (details.get("items") or []):
        if added >= max_add:
            break
        vid = v["id"]
        if vid in skip_ids:
            continue
        if (v.get("status") or {}).get("privacyStatus") != "public":
            continue
        if _parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration", "")) < 90:
            continue
        pub_dt = _parse_iso((v.get("snippet") or {}).get("publishedAt", ""))
        if not pub_dt or pub_dt > cutoff_old:
            continue
        views = int((v.get("statistics") or {}).get("viewCount") or 0)
        if views >= 50:
            continue

        title = str((v.get("snippet") or {}).get("title") or "")
        desc = str((v.get("snippet") or {}).get("description") or "")
        blob = f"{title} {desc}".lower()

        matched = [a for a in catalog if a["name"].lower() in blob]
        if not matched:
            idx = int(hashlib.md5(vid.encode("utf-8")).hexdigest()[:8], 16) % len(catalog)
            matched = [catalog[idx]]

        photos: list[Path] = []
        seed_val = int(hashlib.md5(f"{vid}:{now:%Y%m%d}".encode("utf-8")).hexdigest()[:8], 16)
        for offset, an in enumerate(matched[:2]):
            try:
                photos.extend(fetch_animal_photos(an, count=2, variant_seed=seed_val + offset + 1))
            except Exception:
                continue
        if not photos:
            continue

        low_t = title.lower()
        if "tier list" in low_t:
            subfmt, hook, eye, subh = "tier_list", "WHO MAKES S-TIER?!", "ANIMAL POWER TIER LIST", "D-TIER TO S-TIER RANKED"
        elif "heaviest" in low_t or "compared" in low_t or "scale" in low_t:
            subfmt, hook, eye, subh = "scale_compare", "HUMAN TO APEX GIANT!", "EXTREME ANIMAL SCALE", "WAIT UNTIL #1"
        else:
            subfmt, hook, eye, subh = "sound_quiz", "99% FAIL ACT 3!", "REAL ANIMAL SOUNDS QUIZ", "EASY • TRICKY • IMPOSSIBLE"

        rel_p = Path("assets") / "pending_thumbs" / f"{vid}.jpg"
        abs_p = ROOT_DIR / rel_p
        generate_landscape_thumbnail(
            photos,
            "mega_mix",
            hook,
            eye,
            abs_p,
            subformat=subfmt,
            seed=seed_val,
            eyebrow_override=eye,
            sub_hook_override=subh,
        )
        queue.append(
            {
                "video_id": vid,
                "title": title,
                "thumb_path": rel_p.as_posix(),
                "status": "pending",
                "attempts": 0,
                "queued_at": _utc_iso(),
                "uploaded_at": "",
                "last_error": "",
            }
        )
        added += 1
        print(f"[thumb_refresh] Auto-queued stale Long {vid} (views={views}): {title}", flush=True)

    return added


def run_refresh(
    max_per_run: int = 2,
    keep_files: bool = False,
    dry_run: bool = False,
    auto_rescue_stale_longs: bool = False,
) -> int:
    queue = _load_queue()
    pending = [r for r in queue if str(r.get("status") or "").lower() == "pending"]

    if not pending and not auto_rescue_stale_longs:
        print("[thumb_refresh] No pending thumbnails in queue. Clean fast exit (0 API calls).", flush=True)
        return 0

    if dry_run:
        print(f"[thumb_refresh] DRY-RUN | total={len(queue)} | pending={len(pending)}", flush=True)
        for row in pending:
            p = ROOT_DIR / str(row.get("thumb_path") or "")
            exists = p.exists()
            sz = f"{p.stat().st_size / 1024.0:.1f} KB" if exists else "MISSING"
            print(f"  - {row.get('video_id')} | {row.get('thumb_path')} ({sz}) | {row.get('title', '')}", flush=True)
            if not exists:
                return 1
        return 0

    yt = get_youtube_client()
    ch_name = _assert_expected_channel(yt)
    print(f"[thumb_refresh] Authorized channel: {ch_name}", flush=True)

    if auto_rescue_stale_longs:
        added = _enqueue_stale_longs(yt, queue, max_add=max_per_run)
        if added > 0:
            _save_queue(queue)
            pending = [r for r in queue if str(r.get("status") or "").lower() == "pending"]

    if not pending:
        print("[thumb_refresh] Queue clear after rescue scan. Exiting 0.", flush=True)
        return 0

    from googleapiclient.http import MediaFileUpload

    uploaded_msgs: list[str] = []
    processed = 0
    dirty = False

    for row in queue:
        if processed >= max(1, max_per_run):
            break
        if str(row.get("status") or "").lower() != "pending":
            continue

        vid = str(row.get("video_id") or "").strip()
        rel_path = str(row.get("thumb_path") or "").strip()
        img_path = ROOT_DIR / rel_path
        if not vid or not img_path.exists():
            row["status"] = "missing_file"
            row["last_error"] = f"Thumbnail file not found: {rel_path}"
            dirty = True
            print(f"[thumb_refresh] Skip {vid}: missing {rel_path}", flush=True)
            continue

        if processed > 0:
            time.sleep(5)

        try:
            media = MediaFileUpload(str(img_path), mimetype="image/jpeg", resumable=False)
            resp = _execute_with_retry(
                lambda v=vid, m=media: yt.thumbnails().set(videoId=v, media_body=m).execute(),
                f"thumbnails.set({vid})",
                max_retries=2,
            )
            items = resp.get("items") or []
            url = ((items[0].get("high") or items[0].get("default") or {}).get("url", "")) if items else ""
            row["status"] = "done"
            row["attempts"] = int(row.get("attempts") or 0) + 1
            row["uploaded_at"] = _utc_iso()
            row["last_error"] = ""
            dirty = True
            processed += 1

            if not keep_files and img_path.exists():
                try:
                    if img_path.resolve().parent == PENDING_DIR.resolve():
                        img_path.unlink()
                        print(f"[thumb_refresh] Cleaned up staged file: {rel_path}", flush=True)
                except Exception as exc:
                    print(f"[thumb_refresh] Warn cleanup {rel_path}: {exc}", flush=True)

            line = f"{vid} ({row.get('title', '')[:48]}) -> {url or 'uploaded'}"
            uploaded_msgs.append(line)
            print(f"[thumb_refresh] UPLOADED {line}", flush=True)

        except Exception as exc:
            is_defer, msg = _is_rate_or_quota_error(exc)
            row["attempts"] = int(row.get("attempts") or 0) + 1
            row["last_error"] = f"{_utc_iso()} {msg}"
            dirty = True
            if is_defer:
                print(
                    f"[thumb_refresh] Deferred on {vid} due to {msg}. "
                    "Will retry automatically on next scheduled GitHub run (exiting 0).",
                    flush=True,
                )
                break
            print(f"[thumb_refresh] Error uploading {vid}: {msg}", flush=True)

    if dirty:
        _save_queue(queue)

    if uploaded_msgs:
        rem = sum(1 for r in queue if str(r.get("status") or "").lower() == "pending")
        summary = (
            f"🖼️ ZooBeat Studio auto-refreshed {len(uploaded_msgs)} YouTube thumbnail(s):\n"
            + "\n".join(f"• {m}" for m in uploaded_msgs)
            + f"\nRemaining queued: {rem}"
        )
        send_telegram_alert(summary)

    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Automated rate-limit-safe YouTube thumbnail refresher")
    ap.add_argument("--max-per-run", type=int, default=2, help="Max thumbnails to upload per run (default: 2)")
    ap.add_argument("--keep-files", action="store_true", help="Do not delete uploaded JPEGs under assets/pending_thumbs/")
    ap.add_argument("--dry-run", action="store_true", help="Validate queue without calling YouTube API")
    ap.add_argument(
        "--auto-rescue-stale-longs",
        action="store_true",
        help="Scan live public Long videos (>=48h, <50 views) and queue fresh Editorial v7.2 thumbnails",
    )
    args = ap.parse_args()
    return run_refresh(
        max_per_run=args.max_per_run,
        keep_files=args.keep_files,
        dry_run=args.dry_run,
        auto_rescue_stale_longs=args.auto_rescue_stale_longs,
    )


if __name__ == "__main__":
    raise SystemExit(main())
