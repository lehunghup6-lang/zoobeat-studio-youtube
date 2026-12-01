"""Unified 1-Command Production Pipeline for ZooBeat Studio (4 Shorts + 1 Long/Day + Warm-up Guardrails).

Examples:
    python -m scripts.run_pipeline --slot 1 --format short --backend dry-run
    python -m scripts.run_pipeline --slot 5 --format long --backend api --mode public
    python -m scripts.run_pipeline --daily-full --warmup-stage full --backend api --mode scheduled
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from config.settings import DAILY_SHORT_SLOTS, REGISTRY_VIDEOS_JSON, WARMUP_PROFILES, resolve_warmup_stage
from scripts.plan_episode import plan_episode
from scripts.produce_media import produce_job
from scripts.qc_gate import audit_job
from scripts.publish_youtube import publish_job


def _already_uploaded_today(fmt: str, slot: int) -> str | None:
    """Return existing uploaded YouTube URL if this slot already succeeded today (prevents duplicate cron uploads)."""
    if slot <= 0 or not REGISTRY_VIDEOS_JSON.exists():
        return None
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slot_tag = f"_s{slot}_"
    try:
        vids = json.loads(REGISTRY_VIDEOS_JSON.read_text(encoding="utf-8-sig"))
        for v in vids:
            if (
                v.get("status") == "uploaded"
                and v.get("format") == fmt
                and slot_tag in str(v.get("job_id", ""))
                and str(v.get("created_at") or "").startswith(today_utc)
                and v.get("youtube_url")
            ):
                return str(v["youtube_url"])
    except Exception:
        pass
    return None


def run_single(
    fmt: str,
    pillar: str,
    slot: int,
    backend: str,
    mode: str,
    upload_captions: bool = False,
) -> dict:
    if backend == "api":
        dup_url = _already_uploaded_today(fmt, slot)
        if dup_url:
            print(f"[pipeline] Slot {slot} ({fmt}) already uploaded today ({dup_url}); skipping duplicate run.", flush=True)
            return {"status": "skipped_duplicate", "url": dup_url}

    last_err: Exception | None = None
    for attempt in range(1, 3):
        try:
            job_dir = plan_episode(fmt=fmt, pillar=pillar, slot=slot)
            produce_job(job_dir)
            qc = audit_job(job_dir)
            if not qc["passed"]:
                raise RuntimeError(f"QC Gate BLOCKED publishing for {job_dir.name}: {qc['issues']}")
            res = publish_job(job_dir, backend=backend, mode=mode, upload_captions=upload_captions)
            return {"job_dir": str(job_dir), "qc": qc, "publish": res}
        except Exception as exc:
            last_err = exc
            if attempt == 1:
                print(f"[pipeline] Attempt 1 failed ({exc}); retrying with fresh episode...", flush=True)
                continue
            raise
    raise RuntimeError(f"Pipeline failed: {last_err}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", type=int, default=1, help="1..4 = Short slots | 5 = Long slot | 0 = daily-full")
    ap.add_argument("--format", choices=["auto", "short", "long", "daily_full"], default="auto")
    ap.add_argument("--pillar", choices=["auto", "sound_quiz", "animal_beats", "showdown", "hidden_spot", "mega_mix"], default="auto")
    ap.add_argument("--daily-full", action="store_true")
    ap.add_argument("--warmup-stage", choices=["auto", "warmup1", "warmup2", "full"], default="auto")
    ap.add_argument("--backend", choices=["api", "dry-run"], default="dry-run")
    ap.add_argument("--mode", choices=["public", "scheduled", "unlisted", "private"], default="public")
    ap.add_argument("--upload-captions", action="store_true")
    args = ap.parse_args()

    effective_warmup = resolve_warmup_stage(args.warmup_stage)
    print(f"[pipeline] Warm-up stage: {args.warmup_stage} -> {effective_warmup}", flush=True)
    wp = WARMUP_PROFILES[effective_warmup]
    day_of_year = datetime.now(timezone.utc).timetuple().tm_yday

    if args.daily_full or args.slot == 0 or args.format == "daily_full":
        for sl in wp["short_slots"]:
            scfg = next(s for s in DAILY_SHORT_SLOTS if s["slot"] == sl)
            run_single("short", scfg["pillar"], sl, args.backend, args.mode)
        if not wp["allow_long_even_days_only"] or (day_of_year % 2 == 0):
            run_single("long", "mega_mix", 5, args.backend, args.mode, upload_captions=args.upload_captions)
        return

    # Single slot execution (with warmup guard when triggered by cron!)
    fmt = args.format
    if fmt == "auto":
        fmt = "long" if args.slot == 5 else "short"

    if fmt == "short":
        if args.slot not in wp["short_slots"] and effective_warmup != "full":
            print(f"[pipeline] Warm-up stage '{effective_warmup}' skips Short slot {args.slot} today.", flush=True)
            return
        scfg = next((s for s in DAILY_SHORT_SLOTS if s["slot"] == args.slot), DAILY_SHORT_SLOTS[0])
        pillar = scfg["pillar"] if args.pillar == "auto" else args.pillar
        run_single("short", pillar, args.slot, args.backend, args.mode)
    else:
        if wp["allow_long_even_days_only"] and (day_of_year % 2 != 0):
            print(f"[pipeline] Warm-up stage '{effective_warmup}' schedules Long every 2 days (skipping today).", flush=True)
            return
        run_single("long", "mega_mix", 5, args.backend, args.mode, upload_captions=args.upload_captions)


if __name__ == "__main__":
    main()
