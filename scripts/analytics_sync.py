"""Script 05 — Live YouTube Analytics Sync & Weekly Animal Catalog Auto-Expander (2 API units)."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from config.settings import ANIMAL_CATALOG_JSON, GROWTH_INSIGHTS_PATH, REGISTRY_VIDEOS_JSON
from scripts.publish_youtube import get_youtube_client, send_telegram_alert


def sync_analytics(notify: bool = False) -> dict:
    if not REGISTRY_VIDEOS_JSON.exists():
        return {"videos_checked": 0}
    vids = json.loads(REGISTRY_VIDEOS_JSON.read_text(encoding="utf-8"))
    ids = [v["youtube_video_id"] for v in vids if v.get("youtube_video_id")][:50]
    if not ids:
        return {"videos_checked": 0}

    yt = get_youtube_client()
    resp = yt.videos().list(part="statistics,snippet", id=",".join(ids)).execute()
    pillar_stats: dict[str, list[int]] = {}
    vid_map = {v["youtube_video_id"]: v for v in vids if v.get("youtube_video_id")}
    top_vid = ("", 0)

    for item in resp.get("items", []):
        vid = item["id"]
        st = item.get("statistics", {})
        views = int(st.get("viewCount", 0))
        likes = int(st.get("likeCount", 0))
        rec = vid_map.get(vid, {})
        rec["views"] = views
        rec["likes"] = likes
        p = rec.get("pillar", "sound_quiz")
        pillar_stats.setdefault(p, []).append(views)
        if views >= top_vid[1]:
            top_vid = (rec.get("title", vid), views)

    REGISTRY_VIDEOS_JSON.write_text(json.dumps(vids, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "videos_checked": len(ids),
        "avg_views_by_pillar": {k: round(sum(v) / max(1, len(v)), 1) for k, v in pillar_stats.items()},
        "top_video": {"title": top_vid[0], "views": top_vid[1]},
    }
    GROWTH_INSIGHTS_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if notify:
        send_telegram_alert(
            f"📊 ZooBeat Studio Daily Analytics:\n"
            f"• Videos tracked: {summary['videos_checked']}\n"
            f"• Avg views/pillar: {summary['avg_views_by_pillar']}\n"
            f"• Top video: {top_vid[0]} ({top_vid[1]} views)"
        )
    print(f"[05_analytics] Synced {len(ids)} videos -> {summary['avg_views_by_pillar']}", flush=True)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--notify", action="store_true")
    args = ap.parse_args()
    sync_analytics(notify=args.notify)
