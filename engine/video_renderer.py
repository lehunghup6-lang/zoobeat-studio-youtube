"""ZooBeat Studio 30fps Motion-Graphics & Beat-Reactive Video Renderer (9:16 Shorts & 16:9 Long).

Design Doctrine:
  - 100% REAL HD Animal Photography (iNaturalist / Openverse / Wikimedia CC0-CCBY) -> ZERO synthetic/AI-video flagging!
  - Audio-Driven Live Visuals: 24-band FFT Neon Equalizer, Beat-Synced Photo Bounce, DJ Red Panda Mascot Groove!
  - 4 Distinct Interactive Formats (Sound Quiz, Animal Beats, VS Showdown, Spot It Camouflage) + Full 16:9 Mega Episodes.
  - Strict YouTube Safe Zones (Shorts captions strictly inside Y=1360..1535 X=60..930; Long static dock Y=900..1035).
  - Clean FFmpeg Broadcast Output (`-map_metadata -1`, H.264 High, 30fps CFR, yuv420p, AAC 192k, +faststart).
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from config.settings import ASSETS_DIR, PILLAR_BADGES, VISUAL_THEMES, resolve_font

FPS = 30


def _font(role: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(resolve_font(role), size)


def _ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def _ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


def _build_stage_background(w: int, h: int, theme: dict[str, Any]) -> Image.Image:
    """Pre-render crisp rich gradient studio stage ground (Opaque Canvas — zero white flashes)."""
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    top = np.array(theme["bg_top"], dtype=np.float32)
    bot = np.array(theme["bg_bot"], dtype=np.float32)
    glow = np.array(theme["glow"], dtype=np.float32)

    base = top * (1.0 - y[:, :, None]) + bot * y[:, :, None]
    # Center radial spotlight glow
    dx = (x - 0.5) * 1.35
    dy = (y - 0.42) * 1.45
    rad = np.clip(1.0 - np.sqrt(dx * dx + dy * dy), 0.0, 1.0) ** 2.1
    img_arr = np.clip(base + glow * rad[:, :, None] * 0.58, 0, 255).astype(np.uint8)
    bg = Image.fromarray(img_arr, mode="RGB").convert("RGBA")

    # Subtle bokeh circles (deterministic)
    rng = np.random.default_rng(202605)
    bokeh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh)
    for _ in range(18):
        bx = int(rng.integers(40, w - 40))
        by = int(rng.integers(40, h - 40))
        br = int(rng.integers(24, 92))
        col = theme["accent2"] if rng.random() > 0.5 else theme["accent"]
        bd.ellipse([bx - br, by - br, bx + br, by + br], fill=(*col, int(rng.integers(14, 34))))
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(radius=14))
    bg = Image.alpha_composite(bg, bokeh)
    return bg


def _prep_photo_canvas(photo_path: Path, box_w: int, box_h: int, oversize: float = 1.18) -> Image.Image:
    """Pre-scale real animal photo cleanly with generous pan/zoom headroom."""
    im = Image.open(photo_path).convert("RGB")
    tw, th = int(box_w * oversize), int(box_h * oversize)
    w, h = im.size
    sc = max(tw / w, th / h)
    nw, nh = max(tw, int(w * sc)), max(th, int(h * sc))
    return im.resize((nw, nh), Image.Resampling.LANCZOS)


def _make_mystery_photo(prepped: Image.Image, box_w: int, box_h: int) -> Image.Image:
    """Create stylish mystery dark-silhouette / frosted blur teaser frame for Sound Quiz Guess Phase."""
    cx = (prepped.width - box_w) // 2
    cy = (prepped.height - box_h) // 2
    crop = prepped.crop((cx, cy, cx + box_w, cy + box_h))
    blurred = crop.filter(ImageFilter.GaussianBlur(radius=28))
    darkened = ImageEnhance.Brightness(blurred).enhance(0.28)
    darkened = ImageEnhance.Color(darkened).enhance(1.35)
    return darkened


def _rounded_mask(w: int, h: int, radius: int = 38) -> Image.Image:
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return m


def _crop_ken_burns(
    prepped: Image.Image,
    box_w: int,
    box_h: int,
    progress: float,
    motion: str = "zoom_in",
    beat_pulse: float = 0.0,
) -> Image.Image:
    """Smooth deterministic Ken Burns camera motion + subtle beat-synced energy bounce."""
    pw, ph = prepped.size
    p = max(0.0, min(1.0, progress))
    # Zoom factor inside available oversize headroom (1.0 .. 1.14)
    if motion == "zoom_in":
        z = 1.01 + 0.11 * p + beat_pulse * 0.032
        fx, fy = 0.5, 0.48
    elif motion == "zoom_out":
        z = 1.13 - 0.10 * p + beat_pulse * 0.032
        fx, fy = 0.5, 0.48
    elif motion == "pan_right":
        z = 1.10 + beat_pulse * 0.025
        fx = 0.36 + 0.28 * p
        fy = 0.48
    elif motion == "pan_left":
        z = 1.10 + beat_pulse * 0.025
        fx = 0.64 - 0.28 * p
        fy = 0.48
    else:  # beat_bounce
        z = 1.03 + beat_pulse * 0.075
        fx = 0.5 + 0.04 * math.sin(p * math.pi * 2.0)
        fy = 0.48

    cw = min(pw, max(64, int(pw / z)))
    ch = min(ph, max(64, int(ph / z)))
    # Preserve exact box aspect ratio
    target_ar = box_w / max(1, box_h)
    if cw / ch > target_ar:
        cw = int(ch * target_ar)
    else:
        ch = int(cw / target_ar)
    cw = min(pw, cw)
    ch = min(ph, ch)

    x0 = int(max(0, min(pw - cw, (pw - cw) * fx)))
    y0 = int(max(0, min(ph - ch, (ph - ch) * fy)))
    cropped = prepped.crop((x0, y0, x0 + cw, y0 + ch))
    return cropped.resize((box_w, box_h), Image.Resampling.BILINEAR)


def _load_mascot_circle(size: int = 112) -> Image.Image | None:
    av = ASSETS_DIR / "avatar_800x800.png"
    if not av.exists():
        return None
    im = Image.open(av).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    out = Image.new("RGBA", (size + 10, size + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.ellipse([0, 0, size + 9, size + 9], fill=(16, 22, 58, 235), outline=(56, 242, 224, 255), width=4)
    out.paste(im, (5, 5), mask)
    return out


def _draw_equalizer(
    draw: ImageDraw.ImageDraw,
    bars_24: np.ndarray,
    x_left: int,
    y_bottom: int,
    total_w: int,
    max_h: int,
    theme: dict[str, Any],
) -> None:
    n = len(bars_24)
    gap = 8
    bar_w = max(8, (total_w - gap * (n - 1)) // n)
    cur_x = x_left + (total_w - (bar_w * n + gap * (n - 1))) // 2
    c1 = theme["accent2"]
    c2 = theme["accent"]
    c3 = theme["pop"]
    for i, val in enumerate(bars_24):
        bh = max(10, int(float(val) * max_h))
        t = i / max(1, n - 1)
        if t < 0.5:
            u = t * 2.0
            col = tuple(int(c1[k] * (1 - u) + c2[k] * u) for k in range(3))
        else:
            u = (t - 0.5) * 2.0
            col = tuple(int(c2[k] * (1 - u) + c3[k] * u) for k in range(3))
        draw.rounded_rectangle(
            [cur_x, y_bottom - bh, cur_x + bar_w, y_bottom],
            radius=bar_w // 2,
            fill=(*col, 245),
        )
        cur_x += bar_w + gap


def _draw_countdown_ring(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    radius: int,
    remaining_sec: float,
    total_sec: float,
    theme: dict[str, Any],
    f_num: ImageFont.FreeTypeFont,
) -> None:
    frac = max(0.0, min(1.0, remaining_sec / max(0.1, total_sec)))
    # Outer dark badge + bright arc
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=(12, 16, 48, 225), outline=(80, 96, 150, 180), width=10)
    end_ang = -90 + int(360 * frac)
    ring_col = theme["accent"] if remaining_sec > 1.2 else theme["pop"]
    draw.arc([cx - radius, cy - radius, cx + radius, cy + radius], start=-90, end=end_ang, fill=(*ring_col, 255), width=12)
    sec_num = str(max(1, int(math.ceil(remaining_sec))))
    bb = draw.textbbox((0, 0), sec_num, font=f_num)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((cx - tw // 2, cy - th // 2 - 8), sec_num, font=f_num, fill=(255, 255, 255, 255))


def _draw_confetti(draw: ImageDraw.ImageDraw, cx: int, cy: int, t_since_burst: float, seed: int, spread: int = 440) -> None:
    if t_since_burst < 0.0 or t_since_burst > 1.65:
        return
    rng = np.random.default_rng(seed)
    colors = [
        (255, 214, 42),
        (56, 242, 224),
        (255, 92, 152),
        (166, 250, 72),
        (255, 255, 255),
    ]
    alpha = int(255 * max(0.0, 1.0 - (t_since_burst / 1.65) ** 1.8))
    for i in range(42):
        ang = float(rng.uniform(0, 2 * math.pi))
        spd = float(rng.uniform(0.35, 1.15)) * spread
        px = cx + math.cos(ang) * spd * _ease_out_cubic(t_since_burst * 0.85)
        py = cy + math.sin(ang) * spd * _ease_out_cubic(t_since_burst * 0.85) + 190.0 * (t_since_burst ** 2)
        sz = int(rng.integers(9, 19))
        col = colors[i % len(colors)]
        draw.rounded_rectangle([px - sz, py - sz // 2, px + sz, py + sz // 2], radius=4, fill=(*col, alpha))


def _draw_short_karaoke_caption(
    draw: ImageDraw.ImageDraw,
    words: list[dict[str, Any]],
    fallback_text: str,
    t_in_scene: float,
    w: int,
    y_top: int,
    theme: dict[str, Any],
    f_cap: ImageFont.FreeTypeFont,
) -> None:
    """Draw <= 2 lines crisp Karaoke caption strictly inside Shorts Safe Zone (X=60..930, Y=1360..1535)."""
    max_w = 840
    cx = 495  # Slightly left-weighted inside X=60..930 to stay well clear of YouTube right-side action buttons!

    if words:
        # Group into crisp 3-5 word chunks and pick the active chunk
        chunks: list[list[dict[str, Any]]] = []
        cur: list[dict[str, Any]] = []
        for wd in words:
            cur.append(wd)
            if len(cur) >= 4 or (len(cur) >= 3 and str(wd["word"]).endswith(("!", "?", ".", ","))):
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)

        active_chunk = chunks[-1]
        for ch in chunks:
            if t_in_scene <= ch[-1]["end"] + 0.12:
                active_chunk = ch
                break

        # Render centered single/two-line karaoke pill
        tokens = [str(x["word"]) for x in active_chunk]
        full_line = " ".join(tokens)
        bb_full = draw.textbbox((0, 0), full_line, font=f_cap)
        if bb_full[2] - bb_full[0] <= max_w:
            lines = [active_chunk]
        else:
            mid = max(1, len(active_chunk) // 2)
            lines = [active_chunk[:mid], active_chunk[mid:]]

        # Draw subtle dark translucent pill behind caption for effortless mobile reading
        line_h = 64
        box_h = len(lines) * line_h + 26
        draw.rounded_rectangle([cx - max_w // 2 - 14, y_top - 10, cx + max_w // 2 + 14, y_top - 10 + box_h], radius=24, fill=(10, 14, 38, 175))

        cy = y_top + 4
        for ln in lines:
            # Compute total width of line
            sp_w = draw.textbbox((0, 0), " ", font=f_cap)[2]
            widths = [draw.textbbox((0, 0), str(x["word"]), font=f_cap)[2] for x in ln]
            tot_w = sum(widths) + sp_w * max(0, len(ln) - 1)
            lx = cx - tot_w // 2
            for wd, ww in zip(ln, widths):
                is_active = wd["start"] - 0.05 <= t_in_scene <= wd["end"] + 0.10
                col = (*theme["accent"], 255) if is_active else (255, 255, 255, 255)
                draw.text((lx, cy), str(wd["word"]), font=f_cap, fill=col, stroke_width=6, stroke_fill=(10, 14, 38, 255))
                lx += ww + sp_w
            cy += line_h
    elif fallback_text:
        # Static concise 1-2 line caption fallback
        txt = fallback_text.strip()
        words_s = txt.split()
        lines_s: list[str] = []
        cur_s = ""
        for ws in words_s:
            cand = f"{cur_s} {ws}".strip()
            if draw.textbbox((0, 0), cand, font=f_cap)[2] <= max_w or not cur_s:
                cur_s = cand
            else:
                lines_s.append(cur_s)
                cur_s = ws
        if cur_s:
            lines_s.append(cur_s)
        lines_s = lines_s[:2]
        line_h = 62
        draw.rounded_rectangle([cx - max_w // 2 - 14, y_top - 10, cx + max_w // 2 + 14, y_top + len(lines_s) * line_h + 16], radius=24, fill=(10, 14, 38, 175))
        cy = y_top + 4
        for ls in lines_s:
            lw = draw.textbbox((0, 0), ls, font=f_cap)[2]
            draw.text((cx - lw // 2, cy), ls, font=f_cap, fill=(255, 255, 255, 255), stroke_width=6, stroke_fill=(10, 14, 38, 255))
            cy += line_h


def _draw_long_static_dock(
    draw: ImageDraw.ImageDraw,
    text: str,
    w: int,
    h: int,
    theme: dict[str, Any],
    f_dock: ImageFont.FreeTypeFont,
) -> None:
    """Clean static subtitle dock for 16:9 Long-Form (Y=918..1042 — TV & Desktop friendly, NO karaoke jump)."""
    txt = (text or "").strip()
    if not txt:
        return
    dock_x1, dock_y1, dock_x2, dock_y2 = 160, h - 154, w - 160, h - 34
    draw.rounded_rectangle([dock_x1, dock_y1, dock_x2, dock_y2], radius=26, fill=(10, 14, 42, 222), outline=(*theme["accent2"], 180), width=3)

    max_w = (dock_x2 - dock_x1) - 72
    words = txt.split()
    lines: list[str] = []
    cur = ""
    for wd in words:
        cand = f"{cur} {wd}".strip()
        if draw.textbbox((0, 0), cand, font=f_dock)[2] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    lines = lines[:2]
    total_h = len(lines) * 48
    cy = dock_y1 + ((dock_y2 - dock_y1) - total_h) // 2 - 2
    for ln in lines:
        lw = draw.textbbox((0, 0), ln, font=f_dock)[2]
        draw.text(((w - lw) // 2, cy), ln, font=f_dock, fill=(255, 255, 255, 255))
        cy += 48


def render_episode_video(
    scenes: list[dict[str, Any]],
    master_wav: Path,
    energies: np.ndarray,
    bands_24: np.ndarray,
    pillar: str,
    fmt: str,
    out_mp4: Path,
    cover_path: Path | None = None,
) -> Path:
    """Render full 30fps MP4 directly through FFmpeg pipe (clean broadcast H.264 + AAC, zero metadata clutter)."""
    is_short = fmt == "short"
    W, H = (1080, 1920) if is_short else (1920, 1080)
    theme = VISUAL_THEMES.get(pillar, VISUAL_THEMES["sound_quiz"])

    stage_bg = _build_stage_background(W, H, theme)
    mascot = _load_mascot_circle(114 if is_short else 104)

    # Pre-load fonts once
    f_badge = _font("display", 34 if is_short else 30)
    f_header = _font("display", 54 if is_short else 46)
    f_animal = _font("display", 62 if is_short else 58)
    f_sub = _font("bold", 28 if is_short else 26)
    f_cap = _font("display", 46 if is_short else 36)
    f_num = _font("display", 86 if is_short else 76)
    f_stat = _font("bold", 28 if is_short else 26)

    # Geometry for main hero real-photo card
    if is_short:
        card_x, card_y, card_w, card_h = 68, 285, 944, 860
        vs_box_w, vs_box_h = 944, 412
        eq_x, eq_y, eq_w, eq_h = 84, 1300, 912, 118
    else:
        card_x, card_y, card_w, card_h = 110, 145, 1160, 730
        vs_box_w, vs_box_h = 790, 620
        eq_x, eq_y, eq_w, eq_h = 1320, 845, 490, 135

    card_mask = _rounded_mask(card_w, card_h, radius=42)
    vs_mask = _rounded_mask(vs_box_w, vs_box_h, radius=34)

    # Pre-cache prepared images for every scene so the 30fps loop flies!
    photo_cache: dict[tuple[str, int, int], Image.Image] = {}
    mystery_cache: dict[tuple[str, int, int], Image.Image] = {}

    def get_prepped(p_str: str, bw: int, bh: int) -> Image.Image:
        key = (p_str, bw, bh)
        if key not in photo_cache:
            photo_cache[key] = _prep_photo_canvas(Path(p_str), bw, bh, oversize=1.18)
        return photo_cache[key]

    def get_mystery(p_str: str, bw: int, bh: int) -> Image.Image:
        key = (p_str, bw, bh)
        if key not in mystery_cache:
            mystery_cache[key] = _make_mystery_photo(get_prepped(p_str, bw, bh), bw, bh)
        return mystery_cache[key]

    # Pre-load optional baked Shorts cover (Frame 0..9 = 0.33s for guaranteed crisp YouTube feed thumbnail!)
    cover_bytes: bytes | None = None
    cover_frames = 0
    if is_short and cover_path and cover_path.exists():
        cov_im = Image.open(cover_path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        cover_bytes = cov_im.tobytes()
        cover_frames = 10

    total_duration = sum(float(sc["duration_sec"]) for sc in scenes)
    total_frames = max(1, int(round(total_duration * FPS)))

    # FFmpeg command: clean broadcast output, -map_metadata -1 (no AI/tool tags), CFR 30fps, yuv420p, +faststart
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-i", str(master_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    # Build timeline index
    scene_spans: list[tuple[int, int, dict[str, Any]]] = []
    cur_f = 0
    for idx, sc in enumerate(scenes):
        nf = max(1, int(round(float(sc["duration_sec"]) * FPS)))
        if idx == len(scenes) - 1:
            nf = max(1, total_frames - cur_f)
        scene_spans.append((cur_f, cur_f + nf, sc))
        cur_f += nf

    try:
        for f_idx in range(total_frames):
            if cover_bytes is not None and f_idx < cover_frames:
                proc.stdin.write(cover_bytes)
                continue

            # Find active scene
            sc_start, sc_end, sc = scene_spans[-1]
            for s0, s1, candidate in scene_spans:
                if s0 <= f_idx < s1:
                    sc_start, sc_end, sc = s0, s1, candidate
                    break

            local_f = f_idx - sc_start
            sc_len = max(1, sc_end - sc_start)
            prog = local_f / sc_len
            t_in_sc = local_f / FPS
            beat = float(energies[min(f_idx, len(energies) - 1)])
            bars = bands_24[min(f_idx, len(bands_24) - 1)]

            frame = stage_bg.copy()
            draw = ImageDraw.Draw(frame)
            mode = sc.get("visual_mode", "animal_beats")

            # --- TOP HEADER BAR (Pillar Pill + Round Counter) ---
            top_y = 95 if is_short else 34
            badge_txt = str(sc.get("badge", PILLAR_BADGES.get(pillar, "ZOOBEAT"))).upper()
            bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
            bw, bh = bb[2] - bb[0], bb[3] - bb[1]
            px_l = 68 if is_short else 110
            draw.rounded_rectangle([px_l, top_y, px_l + bw + 44, top_y + bh + 20], radius=24, fill=(*theme["accent"], 255))
            draw.text((px_l + 22, top_y + 8), badge_txt, font=f_badge, fill=(14, 18, 48, 255))

            round_txt = str(sc.get("round_label", "")).strip()
            if round_txt:
                rbb = draw.textbbox((0, 0), round_txt, font=f_badge)
                rw = rbb[2] - rbb[0]
                rx = (W - 68 - rw - 38) if is_short else (W - 110 - rw - 38)
                draw.rounded_rectangle([rx, top_y, rx + rw + 38, top_y + bh + 20], radius=24, fill=(22, 28, 76, 225), outline=(*theme["accent2"], 220), width=3)
                draw.text((rx + 19, top_y + 8), round_txt, font=f_badge, fill=(255, 255, 255, 255))

            # Optional concise top headline for Shorts (Y=188..258)
            if is_short and sc.get("top_prompt"):
                tp = str(sc["top_prompt"]).upper()
                tbb = draw.textbbox((0, 0), tp, font=f_header)
                draw.text(((W - (tbb[2] - tbb[0])) // 2, 186), tp, font=f_header, fill=(255, 255, 255, 255), stroke_width=6, stroke_fill=(12, 16, 46, 255))

            # --- MAIN HERO STAGE BY MODE ---
            if mode == "showdown" and sc.get("photo_a") and sc.get("photo_b"):
                pa = _crop_ken_burns(get_prepped(sc["photo_a"], vs_box_w, vs_box_h), vs_box_w, vs_box_h, prog, "zoom_in", beat)
                pb = _crop_ken_burns(get_prepped(sc["photo_b"], vs_box_w, vs_box_h), vs_box_w, vs_box_h, prog, "zoom_out", beat)
                if is_short:
                    ax, ay = 68, 280
                    bx, by = 68, 728
                else:
                    ax, ay = 95, 145
                    bx, by = W - 95 - vs_box_w, 145

                frame.paste(pa.convert("RGBA"), (ax, ay), vs_mask)
                frame.paste(pb.convert("RGBA"), (bx, by), vs_mask)
                draw.rounded_rectangle([ax, ay, ax + vs_box_w, ay + vs_box_h], radius=34, outline=(*theme["accent2"], 255), width=6)
                draw.rounded_rectangle([bx, by, bx + vs_box_w, by + vs_box_h], radius=34, outline=(*theme["pop"], 255), width=6)

                # Name badges on both contenders
                na = str(sc.get("name_a", "A")).upper()
                nb = str(sc.get("name_b", "B")).upper()
                draw.rounded_rectangle([ax + 18, ay + 18, ax + 18 + draw.textbbox((0, 0), na, font=f_sub)[2] + 34, ay + 68], radius=18, fill=(14, 24, 62, 225))
                draw.text((ax + 35, ay + 24), na, font=f_sub, fill=(*theme["accent2"], 255))
                draw.rounded_rectangle([bx + 18, by + 18, bx + 18 + draw.textbbox((0, 0), nb, font=f_sub)[2] + 34, by + 68], radius=18, fill=(52, 16, 38, 225))
                draw.text((bx + 35, by + 24), nb, font=f_sub, fill=(*theme["pop"], 255))

                # Pulsing VS circle
                vcx = W // 2
                vcy = 710 if is_short else 455
                vr = int(68 + beat * 12)
                draw.ellipse([vcx - vr, vcy - vr, vcx + vr, vcy + vr], fill=(255, 62, 92, 255), outline=(255, 214, 42, 255), width=8)
                vbb = draw.textbbox((0, 0), "VS", font=f_header)
                draw.text((vcx - (vbb[2] - vbb[0]) // 2, vcy - (vbb[3] - vbb[1]) // 2 - 4), "VS", font=f_header, fill=(255, 255, 255, 255))

                # Animated stat comparison bars
                stats_rows = sc.get("stats_compare", [])
                if stats_rows:
                    bar_y = 1170 if is_short else 792
                    bar_scale = _ease_out_cubic(min(1.0, prog * 1.8))
                    for s_lbl, va, vb in stats_rows[:3]:
                        lx1 = 80 if is_short else 320
                        rx2 = W - 80 if is_short else W - 320
                        mid = W // 2
                        half = (rx2 - lx1) // 2 - 90
                        wa = int(half * (va / 100.0) * bar_scale)
                        wb = int(half * (vb / 100.0) * bar_scale)
                        draw.rounded_rectangle([mid - 84 - wa, bar_y, mid - 84, bar_y + 28], radius=12, fill=(*theme["accent2"], 240))
                        draw.rounded_rectangle([mid + 84, bar_y, mid + 84 + wb, bar_y + 28], radius=12, fill=(*theme["pop"], 240))
                        lbb = draw.textbbox((0, 0), s_lbl.upper(), font=f_stat)
                        draw.text((mid - (lbb[2] - lbb[0]) // 2, bar_y - 4), s_lbl.upper(), font=f_stat, fill=(255, 255, 255, 255))
                        bar_y += 42

                if sc.get("winner_name") and prog > 0.55:
                    _draw_confetti(draw, W // 2, 460 if is_short else 380, (prog - 0.55) * float(sc["duration_sec"]), seed=f_idx // 30 + 99)

            else:
                # Single Hero Real Photo Stage (Quiz Guess / Quiz Reveal / Animal Beats / Spot It / Intro)
                photo_p = sc.get("photo_path", "")
                if photo_p and Path(photo_p).exists():
                    # Alternate second photo halfway through beats scenes for rich visual variety
                    alt_p = sc.get("photo_path_2", "")
                    active_p = alt_p if (alt_p and Path(alt_p).exists() and prog > 0.52 and mode == "animal_beats") else photo_p

                    if mode == "quiz_guess":
                        hero = get_mystery(active_p, card_w, card_h)
                        frame.paste(hero.convert("RGBA"), (card_x, card_y), card_mask)
                        # Neon pulsing border
                        b_col = theme["accent2"] if (local_f // 8) % 2 == 0 else theme["accent"]
                        draw.rounded_rectangle([card_x, card_y, card_x + card_w, card_y + card_h], radius=42, outline=(*b_col, 255), width=8)
                        # Big glowing "?" + Countdown Ring right in center of mystery stage
                        q_cx, q_cy = card_x + card_w // 2, card_y + card_h // 2 - 40
                        rem = max(0.0, float(sc["duration_sec"]) - t_in_sc)
                        _draw_countdown_ring(draw, q_cx, q_cy, 118 if is_short else 108, rem, float(sc["duration_sec"]), theme, f_num)
                        # Clue pill at bottom of mystery card (clean 2-line wrap, zero edge clipping!)
                        clue_txt = str(sc.get("clue", "LISTEN CLOSELY!")).strip()
                        if clue_txt:
                            max_cw = card_w - 110
                            c_lines: list[str] = []
                            cur_cl = ""
                            for cw in clue_txt.split():
                                cand_cl = f"{cur_cl} {cw}".strip()
                                if draw.textbbox((0, 0), cand_cl, font=f_sub)[2] <= max_cw or not cur_cl:
                                    cur_cl = cand_cl
                                else:
                                    c_lines.append(cur_cl)
                                    cur_cl = cw
                            if cur_cl:
                                c_lines.append(cur_cl)
                            c_lines = c_lines[:2]
                            box_ch = 44 + len(c_lines) * 38
                            by1 = card_y + card_h - box_ch - 26
                            draw.rounded_rectangle([card_x + 34, by1, card_x + card_w - 34, card_y + card_h - 26], radius=24, fill=(10, 14, 42, 232))
                            cy_l = by1 + 20
                            for cln in c_lines:
                                cbb = draw.textbbox((0, 0), cln, font=f_sub)
                                draw.text((card_x + (card_w - (cbb[2] - cbb[0])) // 2, cy_l), cln, font=f_sub, fill=(*theme["accent"], 255))
                                cy_l += 38
                    else:
                        motion = sc.get("motion", "zoom_in")
                        hero = _crop_ken_burns(get_prepped(active_p, card_w, card_h), card_w, card_h, prog, motion, beat)
                        frame.paste(hero.convert("RGBA"), (card_x, card_y), card_mask)

                        # Glow ring thickness responds to beat energy
                        ring_w = int(6 + beat * 7)
                        ring_col = theme["accent"] if mode in ("quiz_reveal", "spot_reveal") else theme["accent2"]
                        draw.rounded_rectangle([card_x, card_y, card_x + card_w, card_y + card_h], radius=42, outline=(*ring_col, 255), width=ring_w)

                        # Spot-It Camouflage Radar Scanner during Guess Phase
                        if mode == "spot_guess":
                            rem = max(0.0, float(sc["duration_sec"]) - t_in_sc)
                            scan_x = int(card_x + card_w * (0.25 + 0.50 * (0.5 + 0.5 * math.sin(prog * math.pi * 2.5))))
                            scan_y = int(card_y + card_h * (0.35 + 0.30 * math.cos(prog * math.pi * 2.0)))
                            r_rad = 95
                            draw.ellipse([scan_x - r_rad, scan_y - r_rad, scan_x + r_rad, scan_y + r_rad], outline=(*theme["accent"], 240), width=6)
                            draw.line([(scan_x - 24, scan_y), (scan_x + 24, scan_y)], fill=(*theme["accent"], 240), width=4)
                            draw.line([(scan_x, scan_y - 24), (scan_x, scan_y + 24)], fill=(*theme["accent"], 240), width=4)
                            _draw_countdown_ring(draw, card_x + card_w - 110, card_y + 110, 74, rem, float(sc["duration_sec"]), theme, f_header)

                        # Reveal Pop Banner + Confetti (generous padding, zero bottom-edge crowding!)
                        if mode in ("quiz_reveal", "spot_reveal", "animal_beats"):
                            an_name = str(sc.get("animal_name", "")).upper()
                            sound_lbl = str(sc.get("sound_label", "")).upper()
                            if an_name:
                                pop_sc = _ease_out_back(min(1.0, t_in_sc * 3.2))
                                box_nh = 132
                                ny = int(card_y + card_h - box_nh - 26 + (1.0 - pop_sc) * 42)
                                draw.rounded_rectangle([card_x + 30, ny, card_x + card_w - 30, ny + box_nh], radius=28, fill=(10, 14, 42, 232), outline=(*theme["accent"], 245), width=4)
                                nbb = draw.textbbox((0, 0), an_name, font=f_animal)
                                draw.text((card_x + (card_w - (nbb[2] - nbb[0])) // 2, ny + 12), an_name, font=f_animal, fill=(*theme["accent"], 255))
                                if sound_lbl:
                                    sbb = draw.textbbox((0, 0), sound_lbl, font=f_sub)
                                    draw.text((card_x + (card_w - (sbb[2] - sbb[0])) // 2, ny + 86), sound_lbl, font=f_sub, fill=(*theme["accent2"], 255))
                            if mode in ("quiz_reveal", "spot_reveal") and t_in_sc < 1.55:
                                _draw_confetti(draw, card_x + card_w // 2, card_y + card_h // 2, t_in_sc, seed=sc_start + 7)
                            if mode == "spot_reveal":
                                # Highlight target circle at center of frame
                                tcx, tcy = card_x + card_w // 2, card_y + card_h // 2 - 20
                                draw.ellipse([tcx - 165, tcy - 165, tcx + 165, tcy + 165], outline=(*theme["accent"], 255), width=10)

                # Right-side Info Panel for 16:9 Long-Form (fills the remaining 530px cleanly — ZERO PPT walls of text!)
                if not is_short:
                    px1, py1, px2, py2 = 1315, 145, W - 95, 685
                    draw.rounded_rectangle([px1, py1, px2, py2], radius=34, fill=(*theme["card_bg"], 225), outline=(*theme["accent2"], 165), width=4)
                    # Mascot DJ pulsing at top of right card
                    if mascot:
                        bob_y = int(-beat * 14)
                        frame.alpha_composite(mascot, ((px1 + px2 - mascot.width) // 2, py1 + 26 + bob_y))
                    # Large status label & concise 2-3 word stat badges
                    panel_title = str(sc.get("panel_title", sc.get("animal_name", "ZOOBEAT"))).upper()
                    pt_bb = draw.textbbox((0, 0), panel_title, font=f_header)
                    draw.text(((px1 + px2 - (pt_bb[2] - pt_bb[0])) // 2, py1 + 168), panel_title, font=f_header, fill=(*theme["accent"], 255))

                    chips = sc.get("panel_chips", [])
                    cy_chip = py1 + 252
                    for ch_lbl, ch_val in chips[:3]:
                        draw.rounded_rectangle([px1 + 28, cy_chip, px2 - 28, cy_chip + 78], radius=20, fill=(14, 18, 52, 220))
                        draw.text((px1 + 50, cy_chip + 8), str(ch_lbl).upper(), font=f_stat, fill=(*theme["accent2"], 255))
                        draw.text((px1 + 50, cy_chip + 40), str(ch_val), font=f_sub, fill=(255, 255, 255, 255))
                        cy_chip += 94

            # --- LIVE 24-BAND NEON AUDIO EQUALIZER ---
            if mode != "showdown":
                _draw_equalizer(draw, bars, eq_x, eq_y, eq_w, eq_h, theme)

            # --- BOUNCING DJ RED PANDA MASCOT ON SHORTS (Brand Identity — Anti-AI Slop Signal!) ---
            if is_short and mascot:
                bob = int(-beat * 18)
                frame.alpha_composite(mascot, (72, 1565 + bob))
                draw.text((210, 1606), "ZOOBEAT", font=f_badge, fill=(*theme["accent"], 255), stroke_width=4, stroke_fill=(12, 16, 46, 255))
                draw.text((210, 1646), "@ZooBeatStudio", font=f_stat, fill=(225, 238, 255, 235))

            # --- TOPMOST CAPTION LAYER (Always drawn LAST — strictly in Safe Zones!) ---
            if is_short:
                _draw_short_karaoke_caption(
                    draw,
                    sc.get("words", []),
                    str(sc.get("caption_text", "")),
                    t_in_sc,
                    W,
                    1362,
                    theme,
                    f_cap,
                )
            else:
                _draw_long_static_dock(draw, str(sc.get("caption_text", "")), W, H, theme, f_cap)

            proc.stdin.write(frame.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg exited with status {ret}")

    return out_mp4
