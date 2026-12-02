"""Original Royalty-Free Multi-Instrument Beat Synthesizer, SFX Engine & Broadcast Mixer (-14 LUFS).

Generates 100% original procedural music grooves (zero Content ID risk!) with micro-humanization
(subtle velocity/timing nuance), authentic SFX, smooth ducking around real animal calls & voiceover,
subtle analog room tone (anti-digital-silence), and 30fps spectrum/beat arrays for reactive visuals.
"""
from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path
from typing import Any

import numpy as np

SR = 44100
FPS = 30


def _midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _place_add(buf: np.ndarray, sig: np.ndarray, start_idx: int, gain: float = 1.0) -> None:
    if start_idx >= len(buf) or start_idx + len(sig) <= 0:
        return
    src_s = max(0, -start_idx)
    dst_s = max(0, start_idx)
    n = min(len(sig) - src_s, len(buf) - dst_s)
    if n > 0:
        buf[dst_s : dst_s + n] += sig[src_s : src_s + n] * gain


def _synth_kick(sr: int = SR) -> np.ndarray:
    n = int(0.18 * sr)
    t = np.linspace(0, 0.18, n, dtype=np.float32)
    freq = 44.0 + 115.0 * np.exp(-t * 34.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / sr
    body = np.sin(phase) * np.exp(-t * 16.0)
    click = np.sin(2.0 * np.pi * 1400.0 * t) * np.exp(-t * 180.0) * 0.25
    return np.tanh((body + click) * 1.35).astype(np.float32)


def _synth_snare(rng: np.random.Generator, sr: int = SR) -> np.ndarray:
    n = int(0.14 * sr)
    t = np.linspace(0, 0.14, n, dtype=np.float32)
    noise = rng.standard_normal(n).astype(np.float32)
    # Crisp snare snap via simple high-pass diff + woody 195Hz body
    hp = np.diff(noise, prepend=0.0) * 0.65
    body = np.sin(2.0 * np.pi * (195.0 - 45.0 * t) * t) * np.exp(-t * 28.0) * 0.45
    return ((hp * np.exp(-t * 24.0) * 0.6) + body).astype(np.float32)


def _synth_hihat(rng: np.random.Generator, open_hat: bool = False, sr: int = SR) -> np.ndarray:
    dur = 0.12 if open_hat else 0.045
    n = int(dur * sr)
    t = np.linspace(0, dur, n, dtype=np.float32)
    noise = rng.standard_normal(n).astype(np.float32)
    hp = np.diff(np.diff(noise, prepend=0.0), prepend=0.0) * 0.28
    decay = 22.0 if open_hat else 78.0
    return (hp * np.exp(-t * decay)).astype(np.float32)


def _synth_marimba_note(midi: float, dur: float = 0.28, style: str = "marimba", sr: int = SR) -> np.ndarray:
    n = int(dur * sr)
    t = np.linspace(0, dur, n, dtype=np.float32)
    f = _midi_to_hz(midi)
    if style == "kalimba":
        sig = (
            0.78 * np.sin(2 * np.pi * f * t) * np.exp(-t * 9.5)
            + 0.22 * np.sin(2 * np.pi * (f * 2.95) * t) * np.exp(-t * 24.0)
            + 0.09 * np.sin(2 * np.pi * (f * 5.8) * t) * np.exp(-t * 48.0)
        )
    elif style == "tropical":
        sig = (
            0.68 * np.sin(2 * np.pi * f * t) * np.exp(-t * 8.0)
            + 0.25 * np.sin(2 * np.pi * (f * 2.0) * t) * np.exp(-t * 14.0)
            + 0.12 * np.sin(2 * np.pi * (f * 3.0) * t) * np.exp(-t * 22.0)
        )
    elif style == "arcade":
        # Warm soft-clipped square-triangle hybrid (bright family game-show feel)
        tri = 2.0 * np.abs(2.0 * ((f * t) % 1.0) - 1.0) - 1.0
        sig = (0.72 * tri + 0.28 * np.sin(2 * np.pi * f * 2.0 * t)) * np.exp(-t * 9.0)
    elif style == "ukulele":
        # Sunny acoustic pluck with warm 2nd & 3rd overtones
        sig = (
            0.74 * np.sin(2 * np.pi * f * t) * np.exp(-t * 11.0)
            + 0.22 * np.sin(2 * np.pi * (f * 2.0) * t) * np.exp(-t * 18.0)
            + 0.08 * np.sin(2 * np.pi * (f * 3.0) * t) * np.exp(-t * 28.0)
        )
    else:
        # Classic woody marimba (fundamental + 4th harmonic resonance)
        sig = (
            0.80 * np.sin(2 * np.pi * f * t) * np.exp(-t * 10.5)
            + 0.24 * np.sin(2 * np.pi * (f * 4.0) * t) * np.exp(-t * 32.0)
        )
    att = min(int(0.004 * sr), n // 4)
    if att > 1:
        sig[:att] *= np.linspace(0.0, 1.0, att, dtype=np.float32)
    return sig.astype(np.float32)


def _synth_bass_note(midi: float, dur: float = 0.24, sr: int = SR) -> np.ndarray:
    n = int(dur * sr)
    t = np.linspace(0, dur, n, dtype=np.float32)
    f = _midi_to_hz(midi)
    sig = (0.78 * np.sin(2 * np.pi * f * t) + 0.26 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 8.0))
    env = np.minimum(1.0, t / 0.008) * np.exp(-t * 5.8)
    return np.tanh(sig * env * 1.25).astype(np.float32)


def synthesize_bgm(duration_sec: float, style: str = "funky_marimba", bpm: int = 122, seed: int = 2026) -> np.ndarray:
    """Compose a joyful, catchy multi-instrument original beat track (100% royalty-free)."""
    rng = np.random.default_rng(seed)
    n_samples = int(math.ceil(duration_sec * SR))
    buf = np.zeros(n_samples, dtype=np.float32)

    step_sec = (60.0 / bpm) / 4.0  # 16th-note grid
    total_steps = int(duration_sec / step_sec) + 2

    kick = _synth_kick()
    snare = _synth_snare(rng)
    hat_c = _synth_hihat(rng, open_hat=False)
    hat_o = _synth_hihat(rng, open_hat=True)

    # Style-specific joyful major-key chord progressions (4-bar cycles, 16 steps/bar)
    presets = {
        "funky_marimba": {
            "inst": "marimba",
            "roots": [48, 53, 55, 50],  # C - F - G - D
            "mel_a": [72, 0, 76, 79, 0, 76, 74, 0, 72, 74, 76, 0, 79, 0, 81, 79],
            "mel_b": [79, 0, 81, 84, 0, 79, 76, 0, 74, 76, 79, 0, 76, 74, 72, 0],
        },
        "tropical_bounce": {
            "inst": "tropical",
            "roots": [50, 55, 57, 52],  # D - G - A - E
            "mel_a": [74, 78, 0, 81, 78, 0, 74, 76, 78, 0, 81, 83, 0, 81, 78, 0],
            "mel_b": [86, 0, 83, 81, 0, 78, 81, 0, 78, 76, 74, 0, 78, 81, 74, 0],
        },
        "arcade_groove": {
            "inst": "arcade",
            "roots": [45, 50, 52, 48],  # A - D - E - C
            "mel_a": [69, 0, 72, 76, 79, 0, 76, 0, 74, 76, 72, 0, 69, 72, 76, 0],
            "mel_b": [81, 79, 76, 0, 79, 76, 74, 0, 76, 74, 72, 0, 76, 79, 81, 0],
        },
        "safari_kalimba": {
            "inst": "kalimba",
            "roots": [43, 48, 50, 48],  # G - C - D - C
            "mel_a": [67, 71, 74, 0, 79, 0, 76, 74, 71, 0, 74, 76, 74, 71, 67, 0],
            "mel_b": [74, 76, 79, 0, 83, 0, 79, 76, 74, 71, 67, 0, 71, 74, 79, 0],
        },
        "festival_pop": {
            "inst": "tropical",
            "roots": [48, 55, 57, 53],  # C - G - Am - F (classic joyful pop!)
            "mel_a": [72, 0, 76, 79, 0, 84, 79, 0, 76, 0, 74, 72, 74, 76, 79, 0],
            "mel_b": [84, 0, 81, 79, 0, 76, 79, 81, 79, 0, 76, 74, 72, 76, 72, 0],
        },
        "jungle_bossa": {
            "inst": "ukulele",
            "roots": [46, 51, 53, 48],  # Bb - Eb - F - C
            "mel_a": [70, 74, 0, 77, 0, 74, 75, 0, 74, 72, 70, 0, 74, 77, 79, 0],
            "mel_b": [82, 0, 79, 77, 0, 74, 77, 0, 74, 72, 70, 72, 74, 77, 70, 0],
        },
        "electro_whistle": {
            "inst": "arcade",
            "roots": [48, 53, 50, 55],  # C - F - D - G
            "mel_a": [72, 76, 79, 0, 84, 0, 79, 76, 74, 0, 76, 79, 0, 81, 79, 0],
            "mel_b": [84, 83, 81, 0, 79, 76, 74, 0, 76, 79, 81, 0, 84, 79, 72, 0],
        },
        "sunny_ukulele": {
            "inst": "ukulele",
            "roots": [45, 53, 48, 55],  # Am - F - C - G
            "mel_a": [76, 0, 79, 81, 79, 0, 76, 72, 74, 0, 76, 79, 0, 74, 72, 0],
            "mel_b": [81, 79, 76, 0, 74, 76, 79, 0, 84, 81, 79, 0, 76, 74, 72, 0],
        },
    }
    p = presets.get(style, presets["funky_marimba"])
    inst = p["inst"]
    # Seeded key transposition, tempo variation & rhythmic nuance so every episode feels fresh
    semitone_shift = int(rng.choice([-3, -2, 0, 2, 3, 5]))
    actual_bpm = max(106, min(136, int(bpm) + int(rng.choice([-6, -3, 0, 3, 6]))))
    step_sec = (60.0 / actual_bpm) / 4.0
    total_steps = int(duration_sec / step_sec) + 2
    roots = [r + semitone_shift for r in p["roots"]]
    hat_mod = 2 if int(rng.integers(0, 2)) == 0 else 1

    for step in range(total_steps):
        bar = (step // 16) % 4
        s_in_bar = step % 16
        section = (step // 64) % 2  # Alternate A/B sections every 4 bars
        # Subtle human swing on offbeat 16ths (anti-robotic feel)
        swing = (0.011 * step_sec) if (step % 2 == 1) else 0.0
        jitter = float(rng.uniform(-0.0025, 0.0025))
        pos = max(0, int((step * step_sec + swing + jitter) * SR))
        if pos >= n_samples:
            break

        vel = float(rng.uniform(0.92, 1.06))
        root = roots[bar]

        # Drums: Kick on 0, 6, 8, 14 (+ 4-bar turnaround fill on step 15) | Snare on 4, 12
        if s_in_bar in (0, 8) or (s_in_bar == 14 and bar % 2 == 1) or (s_in_bar == 6 and section == 1) or (bar == 3 and s_in_bar == 15):
            _place_add(buf, kick, pos, 0.44 * vel)
        if s_in_bar in (4, 12):
            _place_add(buf, snare, pos, 0.28 * vel)
        if s_in_bar % 2 == 0 or (hat_mod == 1 and section == 1 and s_in_bar % 4 == 3):
            _place_add(buf, hat_o if s_in_bar == 10 else hat_c, pos, 0.14 * vel)

        # Funky bassline
        if s_in_bar in (0, 3, 6, 8, 11, 14):
            b_midi = root + (7 if s_in_bar in (6, 14) else (12 if s_in_bar == 11 else 0))
            _place_add(buf, _synth_bass_note(b_midi, dur=step_sec * 1.9), pos, 0.30 * vel)

        # Joyful melody + occasional harmony third + sparkle bell / grace note on beat drops!
        mel_pat = p["mel_b"] if (section == 1 or bar == 3) else p["mel_a"]
        note = mel_pat[s_in_bar]
        if note > 0:
            transpose = 2 if bar == 1 else (0 if bar in (0, 2) else -2)
            m_note = note + transpose + semitone_shift
            _place_add(buf, _synth_marimba_note(m_note, dur=step_sec * 2.1, style=inst), pos, 0.25 * vel)
            if s_in_bar in (0, 8) and section == 1:
                _place_add(buf, _synth_marimba_note(m_note + 4, dur=step_sec * 1.8, style=inst), pos, 0.13 * vel)
            if s_in_bar in (0, 4, 12) and bar == 3:
                _place_add(buf, _synth_marimba_note(m_note + 12, dur=step_sec * 1.4, style="kalimba"), pos, 0.11 * vel)
            if section == 1 and s_in_bar == 6:
                grace_pos = min(n_samples - 1, pos + int(step_sec * 0.48 * SR))
                _place_add(buf, _synth_marimba_note(m_note + 7, dur=step_sec * 1.2, style=inst), grace_pos, 0.11 * vel)

    # Gentle fade in/out
    fi = min(int(0.18 * SR), n_samples // 4)
    fo = min(int(0.35 * SR), n_samples // 4)
    buf[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    buf[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    peak = float(np.max(np.abs(buf)))
    if peak > 0:
        buf = buf * (0.65 / peak)
    return buf


def _loop_with_crossfade(raw: np.ndarray, n_samples: int, xfade_sec: float = 0.8, sr: int = SR) -> np.ndarray:
    """Loop a music track cleanly to `n_samples` with smooth linear crossfades so seams never click."""
    if len(raw) >= n_samples:
        return raw[:n_samples].astype(np.float32).copy()
    xf = min(int(xfade_sec * sr), max(1, len(raw) // 5))
    step = max(1, len(raw) - xf)
    out = np.zeros(n_samples + xf, dtype=np.float32)
    pos = 0
    while pos < n_samples:
        seg = raw.astype(np.float32).copy()
        if pos > 0 and xf > 4:
            seg[:xf] *= np.linspace(0.0, 1.0, xf, dtype=np.float32)
        seg_end = pos + len(seg)
        if seg_end < n_samples and xf > 4:
            seg[-xf:] *= np.linspace(1.0, 0.0, xf, dtype=np.float32)
        take = min(len(seg), len(out) - pos)
        out[pos : pos + take] += seg[:take]
        pos += step
    return out[:n_samples].astype(np.float32)


def load_or_synthesize_bgm(
    duration_sec: float,
    style: str = "funky_marimba",
    bpm: int = 122,
    seed: int = 2026,
    pillar: str = "",
) -> np.ndarray:
    """Load mood-matched CC0/royalty-free music from `assets/bgm/` if present, else synthesize procedural BGM."""
    bgm_dir = Path(__file__).resolve().parent.parent / "assets" / "bgm"
    if bgm_dir.exists():
        tracks = sorted(
            [p for p in bgm_dir.iterdir() if p.is_file() and p.suffix.lower() in {".mp3", ".wav", ".ogg", ".m4a"}]
        )
        if tracks:
            prefix_map = {
                "sound_quiz": ("quiz_", "story_"),
                "mega_mix": ("quiz_", "story_"),
                "animal_beats": ("story_", "quiz_"),
                "showdown": ("vs_", "spot_"),
                "hidden_spot": ("spot_", "vs_"),
            }
            prefs = prefix_map.get(pillar, ())
            pool = [p for p in tracks if any(p.name.lower().startswith(pre) for pre in prefs)] if prefs else []
            if not pool:
                pool = tracks
            chosen = pool[seed % len(pool)]
            try:
                raw = decode_audio_file(chosen, sr=SR)
                if len(raw) > SR * 2:
                    n_samples = int(math.ceil(duration_sec * SR))
                    tiled = _loop_with_crossfade(raw, n_samples, xfade_sec=0.8, sr=SR)
                    fi = min(int(0.25 * SR), len(tiled) // 6)
                    fo = min(int(0.45 * SR), len(tiled) // 6)
                    tiled[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
                    tiled[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
                    pk = float(np.max(np.abs(tiled)))
                    if pk > 0:
                        tiled = tiled * (0.64 / pk)
                    print(f"[02_audio] Loaded CC0 studio BGM: {chosen.name}", flush=True)
                    return tiled
            except Exception:
                pass
    all_styles = (
        "funky_marimba", "tropical_bounce", "arcade_groove", "safari_kalimba",
        "festival_pop", "jungle_bossa", "electro_whistle", "sunny_ukulele",
    )
    chosen_style = all_styles[seed % len(all_styles)] if (seed % 3 == 0) else style
    return synthesize_bgm(duration_sec=duration_sec, style=chosen_style, bpm=bpm, seed=seed)


def make_sfx(kind: str, sr: int = SR) -> np.ndarray:
    """Crisp broadcast-grade cartoon/game-show SFX synthesized cleanly."""
    rng = np.random.default_rng(abs(hash(kind)) % 100000)
    if kind == "tick":
        n = int(0.09 * sr)
        t = np.linspace(0, 0.09, n, dtype=np.float32)
        return (np.sin(2 * np.pi * 1150 * t) * np.exp(-t * 55.0) * 0.7).astype(np.float32)
    if kind == "reveal_ding":
        n = int(0.55 * sr)
        t = np.linspace(0, 0.55, n, dtype=np.float32)
        # Bright major triad sparkle C6-E6-G6-C7
        sig = np.zeros(n, dtype=np.float32)
        for idx, hz in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):
            off = int(idx * 0.045 * sr)
            sub_t = np.linspace(0, 0.55 - idx * 0.045, n - off, dtype=np.float32)
            sig[off:] += np.sin(2 * np.pi * hz * sub_t) * np.exp(-sub_t * 6.5) * 0.34
        return sig
    if kind == "whoosh":
        n = int(0.26 * sr)
        t = np.linspace(0, 0.26, n, dtype=np.float32)
        noise = rng.standard_normal(n).astype(np.float32)
        # Smooth bell envelope swept filtered noise
        env = np.sin(np.pi * t / 0.26) ** 2
        smooth = np.convolve(noise, np.ones(18, dtype=np.float32) / 18.0, mode="same")
        tone = np.sin(2 * np.pi * (220 + 560 * t / 0.26) * t) * 0.22
        return ((smooth * 0.75 + tone) * env * 0.65).astype(np.float32)
    if kind == "pop":
        n = int(0.09 * sr)
        t = np.linspace(0, 0.09, n, dtype=np.float32)
        freq = 320.0 + 540.0 * (t / 0.09)
        return (np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 36.0) * 0.65).astype(np.float32)
    if kind == "vs_clash":
        n = int(0.38 * sr)
        t = np.linspace(0, 0.38, n, dtype=np.float32)
        boom = np.sin(2 * np.pi * (140 * np.exp(-t * 8.0)) * t) * np.exp(-t * 9.0) * 0.8
        clang = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 16.0) * 0.35
        return np.tanh(boom + clang).astype(np.float32)
    if kind == "radar_ping":
        n = int(0.28 * sr)
        t = np.linspace(0, 0.28, n, dtype=np.float32)
        return (np.sin(2 * np.pi * 1680 * t) * np.exp(-t * 11.0) * 0.55).astype(np.float32)
    if kind == "fanfare":
        n = int(0.85 * sr)
        sig = np.zeros(n, dtype=np.float32)
        for idx, midi in enumerate((72, 76, 79, 84)):
            off = int(idx * 0.11 * sr)
            note = _synth_marimba_note(midi, dur=0.45, style="tropical", sr=sr)
            _place_add(sig, note, off, 0.55)
        return sig
    if kind == "boing":
        # Playful bouncy cartoon spring!
        n = int(0.36 * sr)
        t = np.linspace(0, 0.36, n, dtype=np.float32)
        freq = 180.0 + 260.0 * (1.0 - np.exp(-t * 9.0)) + 75.0 * np.sin(2 * np.pi * 24.0 * t) * np.exp(-t * 4.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        return (np.sin(phase) * np.exp(-t * 5.2) * 0.68).astype(np.float32)
    if kind == "slide_whistle_up":
        n = int(0.32 * sr)
        t = np.linspace(0, 0.32, n, dtype=np.float32)
        freq = 480.0 * (2.6 ** (t / 0.32))
        env = np.maximum(0.0, np.sin(np.pi * t / 0.32)) ** 0.6
        return (np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * env * 0.52).astype(np.float32)
    if kind == "sparkle_harp":
        n = int(0.65 * sr)
        sig = np.zeros(n, dtype=np.float32)
        for idx, midi in enumerate((72, 76, 79, 83, 84, 88, 91)):
            off = int(idx * 0.055 * sr)
            note = _synth_marimba_note(midi, dur=0.35, style="kalimba", sr=sr)
            _place_add(sig, note, off, 0.36)
        return sig
    if kind == "pop_combo":
        n = int(0.36 * sr)
        sig = np.zeros(n, dtype=np.float32)
        for idx, f0 in enumerate((320.0, 440.0, 620.0)):
            off = int(idx * 0.09 * sr)
            pn = int(0.08 * sr)
            pt = np.linspace(0, 0.08, pn, dtype=np.float32)
            fr = f0 + 480.0 * (pt / 0.08)
            _place_add(sig, (np.sin(2 * np.pi * np.cumsum(fr) / sr) * np.exp(-pt * 36.0)).astype(np.float32), off, 0.6)
        return sig
    if kind == "drum_roll":
        n = int(0.75 * sr)
        sig = np.zeros(n, dtype=np.float32)
        sn = _synth_snare(rng, sr=sr)
        hits = 12
        for i in range(hits):
            off = int((i / hits) * 0.62 * sr)
            gain = 0.20 + 0.45 * (i / hits)
            _place_add(sig, sn, off, gain)
        return sig
    if kind == "cheer_applause":
        # Warm upbeat celebratory shimmer + applause burst
        n = int(0.95 * sr)
        t = np.linspace(0, 0.95, n, dtype=np.float32)
        noise = rng.standard_normal(n).astype(np.float32)
        # Band-limit applause warmth via simple moving diff + smooth
        clap_env = (0.65 + 0.35 * np.sin(2 * np.pi * 14.0 * t)) * (np.maximum(0.0, np.sin(np.pi * t / 0.95)) ** 0.7)
        applause = np.convolve(noise, np.ones(12, dtype=np.float32) / 12.0, mode="same") * clap_env * 0.34
        chime = make_sfx("sparkle_harp", sr=sr)
        _place_add(applause, chime, 0, 0.85)
        return applause.astype(np.float32)
    if kind == "laser_zap":
        n = int(0.24 * sr)
        t = np.linspace(0, 0.24, n, dtype=np.float32)
        freq = 1900.0 * np.exp(-t * 14.0) + 140.0
        return (np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 9.0) * 0.58).astype(np.float32)
    if kind == "boom_impact":
        n = int(0.45 * sr)
        t = np.linspace(0, 0.45, n, dtype=np.float32)
        freq = 34.0 + 61.0 * np.exp(-t * 12.0)
        sub = np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 6.5) * 0.88
        snap = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 48.0) * 0.38
        return np.tanh((sub + snap) * 1.25).astype(np.float32)
    if kind == "riser":
        n = int(0.65 * sr)
        t = np.linspace(0, 0.65, n, dtype=np.float32)
        noise = rng.standard_normal(n).astype(np.float32)
        smooth = np.convolve(noise, np.ones(12, dtype=np.float32) / 12.0, mode="same")
        freq = 180.0 + 920.0 * ((t / 0.65) ** 2.1)
        tone = np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * 0.34
        env = ((t / 0.65) ** 1.6) * (1.0 - np.exp(-(0.65 - t) * 40.0))
        return ((smooth * 0.45 + tone) * env * 0.72).astype(np.float32)
    # Default soft chime
    n = int(0.22 * sr)
    t = np.linspace(0, 0.22, n, dtype=np.float32)
    return (np.sin(2 * np.pi * 880 * t) * np.exp(-t * 14.0) * 0.5).astype(np.float32)


def decode_audio_file(path: Path, sr: int = SR) -> np.ndarray:
    proc = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def trim_tts_cleanly(wav: np.ndarray, sr: int = SR) -> tuple[np.ndarray, float]:
    """NumPy -52 dB silence trim with 30ms head / 80ms tail cushion & anti-click micro-fades."""
    if len(wav) == 0:
        return wav, 0.0
    idx = np.where(np.abs(wav) > 0.0026)[0]
    if len(idx) == 0:
        return wav, 0.0
    s = max(0, int(idx[0]) - int(0.03 * sr))
    e = min(len(wav), int(idx[-1]) + int(0.08 * sr))
    out = wav[s:e].copy()
    fi = min(int(0.02 * sr), len(out) // 6)
    fo = min(int(0.04 * sr), len(out) // 6)
    if fi > 4:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 4:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out, s / sr


def write_master_wav(samples: np.ndarray, out_wav: Path, sr: int = SR) -> None:
    """Normalize cleanly to broadcast loudness (~-14 LUFS equivalent RMS) and write 16-bit WAV."""
    clean = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    rng = np.random.default_rng(7712)
    room = rng.standard_normal(len(clean)).astype(np.float32) * 0.0018
    mix = clean + room
    rms = float(np.sqrt(np.mean(mix * mix)) + 1e-6)
    target_rms = 0.175
    gain = min(3.2, target_rms / rms)
    mix = np.tanh(mix * gain * 0.92) * 0.94
    mix = np.nan_to_num(mix, nan=0.0, posinf=0.0, neginf=0.0)
    pcm = (np.clip(mix, -0.99, 0.99) * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def extract_visual_audio_features(samples: np.ndarray, total_frames: int, fps: int = FPS, sr: int = SR) -> tuple[np.ndarray, np.ndarray]:
    """Compute per-frame (30fps) beat energy [0..1] and 24-band live FFT equalizer bars [0..1] for video visuals."""
    samples = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)
    spf = sr // fps
    energies = np.zeros(total_frames, dtype=np.float32)
    bands = np.zeros((total_frames, 24), dtype=np.float32)
    # Log-spaced bin edges across 60Hz .. 7500Hz
    fft_size = 1024
    freqs = np.fft.rfftfreq(fft_size, 1.0 / sr)
    edges = np.geomspace(65.0, 7200.0, 25)
    win = np.hanning(fft_size).astype(np.float32)

    for f in range(total_frames):
        s = f * spf
        chunk = samples[s : s + fft_size]
        if len(chunk) < fft_size:
            chunk = np.pad(chunk, (0, fft_size - len(chunk)))
        energies[f] = float(np.sqrt(np.mean(chunk * chunk)))
        spec = np.abs(np.fft.rfft(chunk * win))
        for b in range(24):
            mask = (freqs >= edges[b]) & (freqs < edges[b + 1])
            if np.any(mask):
                bands[f, b] = float(np.mean(spec[mask]))

    # Smooth & normalize nicely to 0..1
    e_hi = float(np.percentile(energies, 97)) + 1e-5
    energies = np.clip(energies / e_hi, 0.0, 1.0)
    b_hi = float(np.percentile(bands, 97)) + 1e-5
    bands = np.clip(np.power(bands / b_hi, 0.72), 0.06, 1.0)

    # Temporal smoothing for buttery 30fps equalizer motion
    for f in range(1, total_frames):
        energies[f] = 0.62 * energies[f] + 0.38 * energies[f - 1]
        bands[f] = 0.55 * bands[f] + 0.45 * bands[f - 1]
    return energies, bands
