"""SQLite + Git-committed JSON registry ensuring zero duplicate episodes and full upload/analytics tracking."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from config.settings import DB_PATH, REGISTRY_ITEMS_JSON, REGISTRY_VIDEOS_JSON


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS episodes (
            episode_key TEXT PRIMARY KEY,
            format TEXT NOT NULL,
            pillar TEXT NOT NULL,
            title TEXT NOT NULL,
            animals_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS videos (
            job_id TEXT PRIMARY KEY,
            episode_key TEXT NOT NULL,
            format TEXT NOT NULL,
            pillar TEXT NOT NULL,
            title TEXT NOT NULL,
            youtube_video_id TEXT DEFAULT '',
            youtube_url TEXT DEFAULT '',
            visibility TEXT DEFAULT '',
            scheduled_for TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'rendered',
            duration_sec REAL DEFAULT 0,
            views INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    conn.commit()
    _hydrate_db_from_json(conn)
    return conn


def _hydrate_db_from_json(conn: sqlite3.Connection) -> None:
    """Hydrate fresh SQLite tables from Git-committed JSON registries so DB never wipes history."""
    ep_count = conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
    if ep_count == 0 and REGISTRY_ITEMS_JSON.exists():
        try:
            items = json.loads(REGISTRY_ITEMS_JSON.read_text(encoding="utf-8-sig"))
            if items:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO episodes
                        (episode_key, format, pillar, title, animals_json, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            str(it.get("episode_key", "")),
                            str(it.get("format", "short")),
                            str(it.get("pillar", "sound_quiz")),
                            str(it.get("title", "")),
                            str(it.get("animals_json", "[]")),
                            str(it.get("status", "planned")),
                            str(it.get("created_at", _utc_now())),
                            str(it.get("updated_at", _utc_now())),
                        )
                        for it in items
                        if it.get("episode_key")
                    ],
                )
                conn.commit()
        except Exception:
            pass

    vid_count = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
    if vid_count == 0 and REGISTRY_VIDEOS_JSON.exists():
        try:
            vids = json.loads(REGISTRY_VIDEOS_JSON.read_text(encoding="utf-8-sig"))
            if vids:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO videos (
                        job_id, episode_key, format, pillar, title, youtube_video_id, youtube_url,
                        visibility, scheduled_for, status, duration_sec, views, likes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            str(v.get("job_id", "")),
                            str(v.get("episode_key", "")),
                            str(v.get("format", "short")),
                            str(v.get("pillar", "sound_quiz")),
                            str(v.get("title", "")),
                            str(v.get("youtube_video_id", "")),
                            str(v.get("youtube_url", "")),
                            str(v.get("visibility", "")),
                            str(v.get("scheduled_for", "")),
                            str(v.get("status", "rendered")),
                            float(v.get("duration_sec") or 0.0),
                            int(v.get("views") or 0),
                            int(v.get("likes") or 0),
                            str(v.get("created_at", _utc_now())),
                            str(v.get("updated_at", _utc_now())),
                        )
                        for v in vids
                        if v.get("job_id")
                    ],
                )
                conn.commit()
        except Exception:
            pass


def make_episode_key(fmt: str, pillar: str, animal_ids: list[str], variant: str = "") -> str:
    sig = f"{fmt}|{pillar}|{','.join(animal_ids)}|{variant}".lower()
    return hashlib.sha1(sig.encode("utf-8")).hexdigest()[:16]


def load_used_episode_keys() -> set[str]:
    used: set[str] = set()
    if REGISTRY_ITEMS_JSON.exists():
        try:
            for it in json.loads(REGISTRY_ITEMS_JSON.read_text(encoding="utf-8")):
                if it.get("episode_key"):
                    used.add(str(it["episode_key"]))
        except Exception:
            pass
    conn = init_db()
    try:
        for row in conn.execute("SELECT episode_key FROM episodes"):
            used.add(str(row["episode_key"]))
    finally:
        conn.close()
    return used


def record_episode(episode_key: str, fmt: str, pillar: str, title: str, animals: list[str], status: str = "planned") -> None:
    now = _utc_now()
    conn = init_db()
    try:
        conn.execute(
            """
            INSERT INTO episodes (episode_key, format, pillar, title, animals_json, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(episode_key) DO UPDATE SET
                title=excluded.title,
                status=excluded.status,
                updated_at=excluded.updated_at
            """,
            (episode_key, fmt, pillar, title, json.dumps(animals), status, now, now),
        )
        conn.commit()
    finally:
        conn.close()
    export_registries()


def upsert_video_record(
    job_id: str,
    episode_key: str,
    fmt: str,
    pillar: str,
    title: str,
    status: str = "rendered",
    youtube_video_id: str = "",
    youtube_url: str = "",
    visibility: str = "",
    scheduled_for: str = "",
    duration_sec: float = 0.0,
) -> None:
    now = _utc_now()
    conn = init_db()
    try:
        conn.execute(
            """
            INSERT INTO videos (
                job_id, episode_key, format, pillar, title, youtube_video_id, youtube_url,
                visibility, scheduled_for, status, duration_sec, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                title=excluded.title,
                youtube_video_id=CASE WHEN excluded.youtube_video_id != '' THEN excluded.youtube_video_id ELSE videos.youtube_video_id END,
                youtube_url=CASE WHEN excluded.youtube_url != '' THEN excluded.youtube_url ELSE videos.youtube_url END,
                visibility=CASE WHEN excluded.visibility != '' THEN excluded.visibility ELSE videos.visibility END,
                scheduled_for=CASE WHEN excluded.scheduled_for != '' THEN excluded.scheduled_for ELSE videos.scheduled_for END,
                status=excluded.status,
                duration_sec=CASE WHEN excluded.duration_sec > 0 THEN excluded.duration_sec ELSE videos.duration_sec END,
                updated_at=excluded.updated_at
            """,
            (
                job_id, episode_key, fmt, pillar, title, youtube_video_id, youtube_url,
                visibility, scheduled_for, status, duration_sec, now, now,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    export_registries()


def export_registries() -> None:
    conn = init_db()
    try:
        items = [dict(r) for r in conn.execute("SELECT * FROM episodes ORDER BY updated_at DESC").fetchall()]
        videos = [dict(r) for r in conn.execute("SELECT * FROM videos ORDER BY updated_at DESC").fetchall()]
    finally:
        conn.close()
    REGISTRY_ITEMS_JSON.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    REGISTRY_VIDEOS_JSON.write_text(json.dumps(videos, ensure_ascii=False, indent=2), encoding="utf-8")


def get_recent_uploaded_long_url() -> tuple[str, str]:
    """Return latest uploaded Long-form (title, url) so Shorts can funnel traffic to it."""
    if not REGISTRY_VIDEOS_JSON.exists():
        return "", ""
    try:
        vids = json.loads(REGISTRY_VIDEOS_JSON.read_text(encoding="utf-8"))
        for v in vids:
            if v.get("format") == "long" and v.get("youtube_url"):
                return str(v.get("title", "")), str(v.get("youtube_url", ""))
    except Exception:
        pass
    return "", ""


def load_recent_animal_ids(fmt: str | None = None, last_n: int = 8) -> set[str]:
    """Return animal IDs used in the most recent `last_n` episodes for recency cooldown."""
    recent: set[str] = set()
    if not REGISTRY_ITEMS_JSON.exists():
        return recent
    try:
        items = json.loads(REGISTRY_ITEMS_JSON.read_text(encoding="utf-8"))
        items.sort(key=lambda x: str(x.get("updated_at") or x.get("created_at") or ""), reverse=True)
        matched = 0
        for it in items:
            if fmt and it.get("format") != fmt:
                continue
            raw_a = it.get("animals_json", "[]")
            aids = json.loads(raw_a) if isinstance(raw_a, str) else list(raw_a or [])
            for aid in aids:
                if aid:
                    recent.add(str(aid))
            matched += 1
            if matched >= last_n:
                break
    except Exception:
        pass
    return recent
