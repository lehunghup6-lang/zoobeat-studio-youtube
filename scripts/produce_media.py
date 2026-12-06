"""Script 02 — Real Media Fetcher, Audio Master Clock (TTS + Real Animal Calls + Original BGM),
SRT Subtitles (SEO/AEO), Cover/Thumbnail & 30fps Video Production.

Audio is the Master Clock:
  1. Fetch 100% REAL HD animal photography (iNaturalist -> Openverse -> Wikimedia) & authentic animal sounds.
  2. Synthesize upbeat short English narration via edge-tts (rotated natural voices with WordBoundary timing).
  3. Build exact scene timelines around voice + real animal sound windows + SFX + original beat BGM with smooth ducking.
  4. Generate accurate YouTube Chapters (for Long) & clean `captions_en.srt` (for YouTube/Google AEO indexing).
  5. Render high-CTR Cover/Thumbnail + 30fps broadcast MP4.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np

from config.settings import VOICE_POOL
from engine.media_fetcher import fetch_animal_photos, fetch_animal_videos, fetch_real_animal_sound
from engine.music_engine import (
    FPS,
    SR,
    _place_add,
    decode_audio_file,
    extract_visual_audio_features,
    load_or_synthesize_bgm,
    make_sfx,
    trim_tts_cleanly,
    write_master_wav,
)
from engine.thumbnail_maker import generate_landscape_thumbnail, generate_vertical_cover
from engine.video_renderer import render_episode_video
from scripts.plan_episode import build_seo_aeo_description, load_catalog
from storage.store import upsert_video_record


async def _synth_tts_with_words(text: str, voice_cfg: dict[str, str], out_mp3: Path) -> list[dict[str, Any]]:
    clean = re.sub(r"[\x00-\x1f\x7f]+", " ", (text or "")).strip()
    if not clean:
        return []
    fallbacks = [
        (voice_cfg["voice"], voice_cfg["rate"], voice_cfg["pitch"]),
        ("en-US-JennyNeural", "+10%", "+0Hz"),
        ("en-US-GuyNeural", "+10%", "+0Hz"),
        ("en-US-AriaNeural", "+9%", "+0Hz"),
    ]
    last_err: Exception | None = None
    for v, r, p in fallbacks:
        try:
            comm = edge_tts.Communicate(text=clean, voice=v, rate=r, pitch=p, boundary="WordBoundary")
            words: list[dict[str, Any]] = []
            size = 0
            with open(out_mp3, "wb") as fh:
                async for chunk in comm.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        data = chunk["data"]
                        fh.write(data)
                        size += len(data)
                    elif ctype == "WordBoundary":
                        st = chunk["offset"] / 10_000_000.0
                        du = chunk["duration"] / 10_000_000.0
                        words.append({"word": chunk["text"], "start": st, "end": st + du})
            if size > 600:
                return words
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.8)

    # Resilient gTTS fallback if Microsoft Edge TTS changes API endpoints
    try:
        from gtts import gTTS  # type: ignore

        gTTS(text=clean, lang="en", tld="com").save(str(out_mp3))
        if out_mp3.exists() and out_mp3.stat().st_size > 600:
            raw_wav = decode_audio_file(out_mp3, sr=SR)
            dur = max(0.5, len(raw_wav) / SR)
            toks = clean.split()
            weights = [max(1, len(re.sub(r"\W", "", w))) for w in toks]
            total_w = max(1, sum(weights))
            t_cur = 0.06
            usable = max(0.3, dur - 0.12)
            out_words: list[dict[str, Any]] = []
            for tok, wt in zip(toks, weights):
                w_dur = usable * (wt / total_w)
                out_words.append({"word": tok, "start": t_cur, "end": t_cur + w_dur})
                t_cur += w_dur
            print(f"[02_media] Using resilient gTTS fallback ({dur:.2f}s)", flush=True)
            return out_words
    except Exception as g_exc:
        last_err = g_exc
    raise RuntimeError(f"TTS failed after edge-tts + gTTS fallbacks: {last_err}")


def _time_stretch_wav(samples: np.ndarray, speed: float, sr: int = SR) -> np.ndarray:
    """Pitch-preserving audio speed-up via FFmpeg `atempo` (safe 1.04..1.35)."""
    if len(samples) < int(sr * 0.25) or speed <= 1.02:
        return samples
    spd = max(1.04, min(1.35, float(speed)))
    raw = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
                "-filter:a", f"atempo={spd:.4f}",
                "-f", "f32le", "-ar", str(sr), "-ac", "1", "pipe:1",
            ],
            input=raw.tobytes(),
            capture_output=True,
            timeout=25,
            check=True,
        )
        out = np.frombuffer(proc.stdout, dtype=np.float32).copy()
        if len(out) > int(sr * 0.2):
            return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)
    except Exception:
        pass
    return raw


def _fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    hh = ms // 3_600_000
    mm = (ms % 3_600_000) // 60_000
    ss = (ms % 60_000) // 1000
    rem = ms % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{rem:03d}"


def _fmt_chapter_time(sec: float) -> str:
    s = int(max(0, round(sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def produce_job(job_dir: Path) -> Path:
    plan_path = job_dir / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    fmt = plan["format"]
    pillar = plan["pillar"]
    theme = plan["theme"]
    animals_by_id = {a["id"]: a for a in plan["animals"]}
    seed_int = int(hashlib.md5(plan["job_id"].encode()).hexdigest()[:8], 16)

    media_dir = job_dir / "media"
    audio_dir = job_dir / "audio"
    media_dir.mkdir(exist_ok=True)
    audio_dir.mkdir(exist_ok=True)

    # 1. Fetch 100% REAL HD Animal Videos (multi-clip for Shorts fast cuts), Photography & Authentic Field Audio
    animal_photos: dict[str, list[Path]] = {}
    animal_videos: dict[str, list[Path]] = {}
    animal_sounds: dict[str, Path | None] = {}
    catalog_by_id = {a["id"]: a for a in load_catalog()}
    clip_cnt = 4 if (fmt == "short" and pillar == "animal_beats") else (2 if fmt == "short" else 1)

    for idx, an in enumerate(plan["animals"]):
        aid = an["id"]
        photos = fetch_animal_photos(an, count=2, variant_seed=seed_int + idx)
        if not photos:
            raise RuntimeError(f"Could not fetch real CC0/CC-BY photo for {an['name']} ({an['scientific_name']})")
        animal_photos[aid] = photos
        vids = fetch_animal_videos(an, count=clip_cnt, clip_sec=4.5, variant_seed=seed_int + idx)
        animal_videos[aid] = vids
        snd = fetch_real_animal_sound(an, target_sec=2.9)
        animal_sounds[aid] = snd
        print(
            f"[02_media] {an['name']}: {len(photos)} real HD photo(s) | "
            f"real clips={len(vids)} | real audio={'YES' if snd else 'BGM-only'}",
            flush=True,
        )

    # Also fetch 1 real photo for every distractor choice inside A/B/C Game Show scenes
    for sc in plan["scenes"]:
        for ch in sc.get("choices", []) or []:
            cid = ch.get("animal_id", "")
            if cid and cid not in animal_photos and cid in catalog_by_id:
                c_photos = fetch_animal_photos(catalog_by_id[cid], count=1, variant_seed=seed_int)
                if c_photos:
                    animal_photos[cid] = c_photos
            if cid in animal_photos and animal_photos[cid]:
                ch["photo_path"] = str(animal_photos[cid][0])

    # 2. Audio Master Clock: TTS + Real Animal Audio + SFX timeline per scene
    voice_cfg = VOICE_POOL[seed_int % len(VOICE_POOL)]
    scenes = plan["scenes"]
    scene_audio_events: list[dict[str, Any]] = []
    srt_entries: list[tuple[float, float, str]] = []
    chapters: list[tuple[str, str]] = []

    cursor_sec = 0.0
    for idx, sc in enumerate(scenes):
        aid = sc.get("animal_id", plan["animals"][0]["id"])
        photos = animal_photos.get(aid, [])
        sc["photo_path"] = str(photos[0]) if photos else ""
        if len(photos) > 1:
            sc["photo_path_2"] = str(photos[1])
        vlist = animal_videos.get(aid) or []
        if vlist:
            shift = idx % len(vlist)
            rot_v = vlist[shift:] + vlist[:shift]
            sc["video_clips"] = [str(p) for p in rot_v]
            sc["video_path"] = str(rot_v[0])
        else:
            sc["video_clips"] = []
            sc["video_path"] = ""
        if sc.get("animal_b_id"):
            pb = animal_photos.get(sc["animal_b_id"], [])
            sc["photo_a"] = str(photos[0]) if photos else ""
            sc["photo_b"] = str(pb[0]) if pb else ""
            sc["video_a_clips"] = sc["video_clips"]
            sc["video_a"] = sc["video_path"]
            vblist = animal_videos.get(sc["animal_b_id"]) or []
            if vblist:
                shift_b = idx % len(vblist)
                rot_vb = vblist[shift_b:] + vblist[:shift_b]
                sc["video_b_clips"] = [str(p) for p in rot_vb]
                sc["video_b"] = str(rot_vb[0])
            else:
                sc["video_b_clips"] = []
                sc["video_b"] = ""

        if sc.get("chapter_title"):
            chapters.append((_fmt_chapter_time(cursor_sec), sc["chapter_title"]))

        # Synthesize narration if present
        narr = (sc.get("narration") or "").strip()
        tts_wav = np.zeros(0, dtype=np.float32)
        words: list[dict[str, Any]] = []
        if narr:
            mp3_p = audio_dir / f"scene_{idx:02d}_tts.mp3"
            raw_words = asyncio.run(_synth_tts_with_words(narr, voice_cfg, mp3_p))
            raw_wav = decode_audio_file(mp3_p, sr=SR)
            tts_wav, trim_off = trim_tts_cleanly(raw_wav, sr=SR)
            for wd in raw_words:
                st = max(0.0, wd["start"] - trim_off) + 0.08
                en = max(st + 0.04, wd["end"] - trim_off + 0.08)
                words.append({"word": wd["word"], "start": st, "end": en})

        # Load real animal sound if requested on this scene
        call_wav = np.zeros(0, dtype=np.float32)
        if sc.get("play_animal_sound") and animal_sounds.get(aid):
            try:
                call_wav = decode_audio_file(animal_sounds[aid], sr=SR)
            except Exception:
                call_wav = np.zeros(0, dtype=np.float32)

        # Compute exact scene duration (Audio is the Clock!)
        tts_dur = len(tts_wav) / SR
        call_dur = len(call_wav) / SR
        mode = sc.get("visual_mode", "animal_beats")

        if mode == "quiz_guess":
            call_offset = (tts_dur + 0.12) if tts_dur > 0 else 0.14
            countdown_target = float(sc.get("countdown_sec", 2.8))
            dur_sec = max(countdown_target, call_offset + max(call_dur, 2.0) + 0.18)
        elif mode == "spot_guess":
            call_offset = 0.16
            dur_sec = max(float(sc.get("countdown_sec", 3.2)), tts_dur + 0.85)
        else:
            call_offset = (tts_dur + 0.10) if (call_dur > 0 and sc.get("play_animal_sound")) else 0.0
            dur_sec = max(2.4, tts_dur + (min(call_dur, 1.8) if call_offset > 0 else 0.0) + 0.28)

        sc["duration_sec"] = round(dur_sec, 3)
        sc["words"] = words

        scene_audio_events.append({
            "start_sec": 0.0,  # Finalized cleanly after Auto-Duration Guard below!
            "dur_sec": dur_sec,
            "tts_dur": tts_dur,
            "mode": mode,
            "tts_wav": tts_wav,
            "call_wav": call_wav,
            "call_offset": call_offset,
            "sfx": sc.get("sfx", ""),
            "narr": narr,
            "caption_text": sc.get("caption_text", ""),
            "chapter_title": sc.get("chapter_title", ""),
        })

    # --- AUTO-DURATION GUARD (Prevents Shorts > 58s error & guarantees Short 31-55s / Long 4-5m!) ---
    raw_total = sum(ev["dur_sec"] for ev in scene_audio_events)
    if fmt == "short":
        if raw_total > 55.0:
            # Trim excess tail padding gracefully across scenes so Short NEVER crosses 60s!
            over = raw_total - 54.0
            for ev in scene_audio_events:
                spare = max(0.0, ev["dur_sec"] - max(ev["tts_dur"] + 0.22, 2.4))
                take = min(spare, over / max(1, len(scene_audio_events)) * 1.6)
                ev["dur_sec"] -= take
                over -= take
                if over <= 0.05:
                    break
        elif raw_total < 31.5:
            # Add joyful musical beat-groove cushion evenly so Short hits the 32s-54s sweet spot!
            shortfall = 32.5 - raw_total
            add_each = shortfall / max(1, len(scene_audio_events))
            for ev in scene_audio_events:
                ev["dur_sec"] += add_each

        # Auto-tempo safety guard: guarantee Shorts NEVER exceed 58.5s even with gTTS or wordy Gemini hooks
        after_trim = sum(ev["dur_sec"] for ev in scene_audio_events)
        if after_trim > 55.2:
            spd = min(1.30, max(1.06, after_trim / 53.2))
            for idx_e, ev in enumerate(scene_audio_events):
                if len(ev["tts_wav"]) > 0:
                    ev["tts_wav"] = _time_stretch_wav(ev["tts_wav"], spd, sr=SR)
                    ev["tts_dur"] = len(ev["tts_wav"]) / SR
                    for wd in scenes[idx_e].get("words", []) or []:
                        wd["start"] = max(0.0, (wd["start"] - 0.08) / spd) + 0.08
                        wd["end"] = max(wd["start"] + 0.03, (wd["end"] - 0.08) / spd + 0.08)
                if ev["call_offset"] > 0 and ev["tts_dur"] > 0:
                    ev["call_offset"] = (ev["tts_dur"] + 0.10) if ev["mode"] != "spot_guess" else 0.16
                call_d = len(ev["call_wav"]) / SR if len(ev["call_wav"]) > 0 else 0.0
                floor_d = max(2.2, ev["tts_dur"] + (min(call_d, 1.8) if ev["call_offset"] > 0 else 0.0) + 0.22)
                ev["dur_sec"] = max(floor_d, ev["dur_sec"] / spd)
            new_tot = sum(ev["dur_sec"] for ev in scene_audio_events)
            print(f"[02_media] Auto-tempo guard applied ({spd:.2f}x) -> {new_tot:.2f}s", flush=True)
    elif fmt == "long":
        if raw_total < 242.0:
            # Ensure crisp 4m05s+ watch-time floor with extra musical groove & guess time
            add_each = (246.0 - raw_total) / max(1, len(scene_audio_events))
            for ev in scene_audio_events:
                ev["dur_sec"] += add_each
        elif raw_total > 312.0:
            over = raw_total - 305.0
            for ev in scene_audio_events:
                spare = max(0.0, ev["dur_sec"] - max(ev["tts_dur"] + 0.35, 3.2))
                take = min(spare, over / max(1, len(scene_audio_events)) * 1.5)
                ev["dur_sec"] -= take
                over -= take
                if over <= 0.1:
                    break

    # Finalize exact synchronized timeline, chapters & SRT timestamps
    cursor_sec = 0.0
    chapters = []
    srt_entries = []
    for idx, ev in enumerate(scene_audio_events):
        ev["start_sec"] = cursor_sec
        scenes[idx]["duration_sec"] = round(ev["dur_sec"], 3)
        if ev["chapter_title"]:
            chapters.append((_fmt_chapter_time(cursor_sec), ev["chapter_title"]))
        srt_txt = (ev["narr"] or ev["caption_text"] or "").strip()
        if srt_txt:
            srt_entries.append((cursor_sec + 0.10, cursor_sec + ev["dur_sec"] - 0.10, srt_txt))
        cursor_sec += ev["dur_sec"]

    total_sec = cursor_sec
    total_samples = int(round(total_sec * SR)) + SR // 4
    total_frames = max(1, int(round(total_sec * FPS)))

    # 3. Load mood-matched CC0 BGM (`assets/bgm/`) or synthesize fallback procedural BGM
    bgm = load_or_synthesize_bgm(
        duration_sec=total_sec + 0.3,
        style=theme.get("music_style", "funky_marimba"),
        bpm=int(theme.get("bpm", 122)),
        seed=seed_int,
        pillar=pillar,
    )
    bgm = bgm[:total_samples] if len(bgm) >= total_samples else np.pad(bgm, (0, total_samples - len(bgm)))

    # Build smooth BGM ducking envelope (drop BGM cleanly during voice & especially during real animal sound!)
    duck_env = np.ones(total_samples, dtype=np.float32) * 0.42
    voice_bus = np.zeros(total_samples, dtype=np.float32)
    animal_bus = np.zeros(total_samples, dtype=np.float32)
    sfx_bus = np.zeros(total_samples, dtype=np.float32)

    for ev in scene_audio_events:
        s_idx = int(round(ev["start_sec"] * SR))
        # Scene entrance SFX
        if ev["sfx"]:
            if ev["sfx"] == "tick":
                # Place rhythmic countdown ticks on final 3 seconds
                dur_s = ev["dur_sec"]
                tick_sig = make_sfx("tick")
                for k in (1, 2, 3):
                    t_pos = ev["start_sec"] + max(0.2, dur_s - k * 0.92)
                    _place_add(sfx_bus, tick_sig, int(round(t_pos * SR)), 0.42)
            else:
                _place_add(sfx_bus, make_sfx(ev["sfx"]), s_idx, 0.58)

        # Narration placement + smooth ducking
        if len(ev["tts_wav"]) > 0:
            v_pos = s_idx + int(0.08 * SR)
            _place_add(voice_bus, ev["tts_wav"], v_pos, 1.05)
            d0 = max(0, v_pos - int(0.08 * SR))
            d1 = min(total_samples, v_pos + len(ev["tts_wav"]) + int(0.12 * SR))
            duck_env[d0:d1] = np.minimum(duck_env[d0:d1], 0.16)

        # Authentic Animal Sound placement + extra deep ducking so viewers hear the real animal crystal-clear!
        if len(ev["call_wav"]) > 0:
            c_pos = s_idx + int(round(ev["call_offset"] * SR))
            # Clip overly long call to fit neatly inside scene
            max_c = int(round(max(0.8, ev["dur_sec"] - ev["call_offset"] - 0.12) * SR))
            cw = ev["call_wav"][:max_c].copy()
            if len(cw) > 400:
                fade = min(int(0.04 * SR), len(cw) // 5)
                cw[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
                _place_add(animal_bus, cw, c_pos, 0.98)
                d0 = max(0, c_pos - int(0.08 * SR))
                d1 = min(total_samples, c_pos + len(cw) + int(0.10 * SR))
                duck_env[d0:d1] = np.minimum(duck_env[d0:d1], 0.09 if ev["mode"] == "quiz_guess" else 0.15)

    # Smooth duck envelope with 120ms moving average so volume glides smoothly (no abrupt pumping)
    k_win = int(0.12 * SR)
    duck_smooth = np.convolve(duck_env, np.ones(k_win, dtype=np.float32) / k_win, mode="same")

    master = bgm * duck_smooth + voice_bus + animal_bus + sfx_bus
    master_wav = audio_dir / "master_audio.wav"
    write_master_wav(master, master_wav, sr=SR)

    # Extract 30fps live FFT equalizer & beat energy from final mixed audio (driven by real animal sound + beat!)
    energies, bands_24 = extract_visual_audio_features(master, total_frames=total_frames, fps=FPS, sr=SR)

    # 4. Write clean English SRT subtitles (great for YouTube SEO/AEO!) & Refresh Long Chapters Description
    srt_lines: list[str] = []
    for i, (st, en, txt) in enumerate(srt_entries, start=1):
        srt_lines.extend([str(i), f"{_fmt_srt_time(st)} --> {_fmt_srt_time(en)}", txt, ""])
    (job_dir / "captions_en.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    if fmt == "long" and chapters:
        # Ensure YouTube Chapter 00:00 requirement
        if chapters[0][0] != "00:00":
            chapters[0] = ("00:00", chapters[0][1])
        desc, tags, pinned = build_seo_aeo_description(plan["title"], fmt, pillar, plan["animals"], chapters=chapters)
        plan["description"] = desc
        plan["tags"] = tags
        plan["chapters"] = chapters

    # 5. Generate High-CTR Cover (9:16) & Landscape Thumbnail (16:9)
    hero_animals = list(plan["animals"])
    if plan.get("subformat") in ("scale_compare", "ranking_top5") and len(hero_animals) >= 2:
        hero_pair = [hero_animals[-1], hero_animals[0]]
    else:
        hero_pair = hero_animals[:2]
    hero_photos = [animal_photos[a["id"]][0] for a in hero_pair if animal_photos.get(a["id"])]
    all_thumb_photos = [animal_photos[a["id"]][0] for a in plan["animals"] if animal_photos.get(a["id"])]
    all_thumb_names = [a["name"] for a in plan["animals"] if animal_photos.get(a["id"])]
    scale_vals = [
        str(sc.get("scale_value_label", ""))
        for sc in scenes
        if sc.get("visual_mode") == "scale_compare" and sc.get("id") not in ("intro", "outro") and sc.get("scale_value_label")
    ]
    cover_p = job_dir / "cover_1080x1920.png"
    thumb_p = job_dir / "thumbnail_1280x720.jpg"
    generate_vertical_cover(hero_photos, pillar, plan["cover_headline"], plan["cover_badge"], cover_p)
    generate_landscape_thumbnail(
        all_thumb_photos or hero_photos,
        pillar,
        plan["cover_headline"],
        plan["cover_badge"],
        thumb_p,
        subformat=str(plan.get("subformat", "")),
        animal_names=all_thumb_names,
        scale_values=scale_vals,
        seed=seed_int,
        generate_ab_variants=(fmt == "long"),
    )

    # 6. Render 30fps Broadcast MP4
    out_mp4 = job_dir / "final_video.mp4"
    render_episode_video(
        scenes=scenes,
        master_wav=master_wav,
        energies=energies,
        bands_24=bands_24,
        pillar=pillar,
        fmt=fmt,
        out_mp4=out_mp4,
        cover_path=cover_p if fmt == "short" else None,
    )

    # Save enriched plan + ready-to-copy caption file
    plan["duration_sec"] = round(total_sec, 2)
    plan["voice_used"] = voice_cfg["voice"]
    plan["video_path"] = str(out_mp4)
    plan["cover_path"] = str(cover_p)
    plan["thumbnail_path"] = str(thumb_p)
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (job_dir / "caption.txt").write_text(
        f"TITLE:\n{plan['title']}\n\nDESCRIPTION:\n{plan['description']}\n\nPINNED COMMENT:\n{plan['pinned_comment']}\n",
        encoding="utf-8",
    )

    upsert_video_record(
        job_id=plan["job_id"],
        episode_key=plan["episode_key"],
        fmt=fmt,
        pillar=pillar,
        title=plan["title"],
        status="rendered",
        duration_sec=plan["duration_sec"],
    )
    print(f"[02_render] DONE: {out_mp4} ({plan['duration_sec']}s | {out_mp4.stat().st_size / (1024*1024):.2f} MB)", flush=True)
    return out_mp4


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--job-dir", required=True)
    args = ap.parse_args()
    produce_job(Path(args.job_dir))
