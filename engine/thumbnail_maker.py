"""High-CTR Shock & Minimalist Thumbnail Engine v3 (16:9 1280x720 + 9:16 0.60s Baked Shorts Cover).

Design Philosophy (Modern Viral Cinema — ZERO clunky boxes!):
  - Full-bleed high-impact real HD animal photography with cinematic contrast & vibrancy pop
  - Unmistakable visual curiosity hooks:
      * Sound Quiz: Sharp Animal vs Blurred Dark Silhouette + GIANT Glowing '?' + Neon Arrow + Soundwaves
      * Animal VS: Dramatic Top/Bottom Clash + Electric Jagged Lightning Bolt + Fiery VS Badge
      * Spot Hidden: Crisp Safari Photo + Giant Glowing Target Ring + Pointing Red Arrow
      * Animal Beats: Hyper-Vivid Animal + Neon Rising Acoustic Equalizer Bars
  - GIANT 182px Floating Two-Tone Typography + Crisp Plain-English Bait Subtitle inside YouTube Safe Zones.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from config.settings import ASSETS_DIR, VISUAL_THEMES, resolve_font


def _font(role: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(resolve_font(role), size)


def _cover_fit(im: Image.Image, tw: int, th: int) -> Image.Image:
    w, h = im.size
    sc = max(tw / w, th / h)
    nw, nh = int(w * sc), int(h * sc)
    res = im.resize((nw, nh), Image.Resampling.LANCZOS)
    return res.crop(((nw - tw) // 2, (nh - th) // 2, (nw + tw) // 2, (nh + th) // 2))


def _apply_cinematic_pop(im: Image.Image) -> Image.Image:
    im = ImageEnhance.Contrast(im).enhance(1.20)
    im = ImageEnhance.Color(im).enhance(1.26)
    im = ImageEnhance.Sharpness(im).enhance(1.22)
    return im


def _add_soft_vignette(canvas: Image.Image, top_h: int, bot_h: int, top_alpha: int = 225, bot_alpha: int = 240) -> Image.Image:
    w, h = canvas.size
    vig = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(top_h):
        a = int(top_alpha * ((1.0 - y / max(1, top_h)) ** 1.45))
        vd.line([(0, y), (w, y)], fill=(6, 9, 24, a))
    for y in range(h - bot_h, h):
        a = int(bot_alpha * (((y - (h - bot_h)) / max(1, bot_h)) ** 1.38))
        vd.line([(0, y), (w, y)], fill=(6, 9, 24, a))
    return Image.alpha_composite(canvas, vig)


def _draw_glow_arrow(
    canvas: Image.Image,
    start_xy: tuple[int, int],
    end_xy: tuple[int, int],
    color: tuple[int, int, int] = (255, 52, 74),
    width: int = 20,
    head_len: int = 58,
) -> Image.Image:
    """Draw a bold glowing viral shock arrow with soft halo."""
    w, h = canvas.size
    sx, sy = start_xy
    ex, ey = end_xy
    ang = math.atan2(ey - sy, ex - sx)
    left_p = (int(ex - head_len * math.cos(ang - 0.52)), int(ey - head_len * math.sin(ang - 0.52)))
    right_p = (int(ex - head_len * math.cos(ang + 0.52)), int(ey - head_len * math.sin(ang + 0.52)))
    shaft_end = (int(ex - head_len * 0.55 * math.cos(ang)), int(ey - head_len * 0.55 * math.sin(ang)))

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.line([(sx, sy), shaft_end], fill=(*color, 210), width=width + 18)
    gd.polygon([(ex, ey), left_p, right_p], fill=(*color, 220))
    canvas = Image.alpha_composite(canvas, glow.filter(ImageFilter.GaussianBlur(radius=14)))

    fd = ImageDraw.Draw(canvas)
    fd.line([(sx, sy), shaft_end], fill=(*color, 255), width=width)
    fd.polygon([(ex, ey), left_p, right_p], fill=(*color, 255), outline=(255, 255, 255, 235))
    return canvas


def _draw_soundwave_arcs(
    canvas: Image.Image,
    cx: int,
    cy: int,
    radii: tuple[int, ...] = (150, 215, 280),
    color: tuple[int, int, int] = (56, 242, 224),
) -> Image.Image:
    """Draw clean glowing acoustic shockwave arcs around mystery voice / '?'."""
    w, h = canvas.size
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r in radii:
        box = [cx - r, cy - r, cx + r, cy + r]
        gd.arc(box, start=-42, end=42, fill=(*color, 190), width=14)
        gd.arc(box, start=138, end=222, fill=(*color, 190), width=14)
    canvas = Image.alpha_composite(canvas, glow.filter(ImageFilter.GaussianBlur(radius=10)))

    fd = ImageDraw.Draw(canvas)
    for idx, r in enumerate(radii):
        box = [cx - r, cy - r, cx + r, cy + r]
        alpha = max(120, 245 - idx * 42)
        fd.arc(box, start=-42, end=42, fill=(*color, alpha), width=8)
        fd.arc(box, start=138, end=222, fill=(*color, alpha), width=8)
    return canvas


def _draw_lightning_divider(canvas: Image.Image, y_mid: int, w: int) -> Image.Image:
    """Draw a jagged electric cyan-gold lightning divider across a VS cover."""
    pts = [
        (0, y_mid),
        (int(w * 0.16), y_mid - 22),
        (int(w * 0.30), y_mid + 18),
        (int(w * 0.44), y_mid - 24),
        (int(w * 0.56), y_mid + 24),
        (int(w * 0.70), y_mid - 18),
        (int(w * 0.84), y_mid + 22),
        (w, y_mid),
    ]
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).line(pts, fill=(255, 224, 42, 240), width=28, joint="curve")
    canvas = Image.alpha_composite(canvas, glow.filter(ImageFilter.GaussianBlur(radius=12)))
    ImageDraw.Draw(canvas).line(pts, fill=(255, 255, 255, 255), width=9, joint="curve")
    return canvas


def _draw_giant_floating_text(
    canvas: Image.Image,
    lines: list[tuple[str, tuple[int, int, int]]],
    cx: int,
    top_y: int,
    font_size: int,
    max_w: int,
    line_gap: int = 6,
) -> Image.Image:
    """Draw ultra-clean GIANT floating typography with deep 3D shadow (NO BOXES!)."""
    w, h = canvas.size
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)

    fs = font_size
    while fs > 36:
        f = _font("display", fs)
        widest = max((sd.textbbox((0, 0), txt, font=f)[2] - sd.textbbox((0, 0), txt, font=f)[0]) for txt, _ in lines)
        if widest + 24 <= max_w:
            break
        fs -= 4
    f = _font("display", fs)

    y = top_y
    positions: list[tuple[int, int, str, tuple[int, int, int]]] = []
    for txt, col in lines:
        bb = sd.textbbox((0, 0), txt, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        lx = cx - tw // 2 - bb[0]
        sd.text((lx + 6, y + 12), txt, font=f, fill=(4, 6, 18, 250), stroke_width=18, stroke_fill=(4, 6, 18, 250))
        positions.append((lx, y, txt, col))
        y += th + line_gap

    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=12))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    draw = ImageDraw.Draw(canvas)
    for lx, ly, txt, col in positions:
        draw.text((lx, ly), txt, font=f, fill=(*col, 255), stroke_width=11, stroke_fill=(6, 10, 28, 255))
    return canvas


def _split_shock_lines(headline: str) -> list[tuple[str, tuple[int, int, int]]]:
    """Turn 2-4 shock words into ultra-punchy high-contrast floating lines."""
    clean = " ".join(headline.upper().split())
    words = [w for w in clean.split() if w][:4]
    if not words:
        words = ["99%", "FAIL!"]
    hot_tokens = ("99%", "FAIL", "IMPOSSIBLE", "NO", "MISS", "SHOCK")
    is_hot = any(tok in clean for tok in hot_tokens)
    hi_col = (255, 228, 38) if not is_hot else (255, 62, 86)

    if len(words) == 1:
        return [(words[0], hi_col)]
    if len(words) == 2:
        # Stack 2 bold lines on Shorts/thumbnails when both are impact words, or keep 1 if tiny
        if len(clean) <= 10:
            return [(words[0], (255, 255, 255)), (words[1], (255, 228, 38) if is_hot else hi_col)]
        return [(words[0], (255, 255, 255)), (words[1], hi_col)]
    mid = 1 if (len(words) == 3 and len(words[0]) >= 5) else len(words) // 2
    l1 = " ".join(words[:mid])
    l2 = " ".join(words[mid:])
    return [(l1, (255, 255, 255)), (l2, (255, 228, 38))]


def _load_mascot_clean(size: int = 92) -> Image.Image | None:
    av = ASSETS_DIR / "avatar_800x800.png"
    if not av.exists():
        return None
    im = Image.open(av).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    out = Image.new("RGBA", (size + 8, size + 8), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse([0, 0, size + 7, size + 7], outline=(56, 242, 224, 245), width=4)
    out.paste(im, (4, 4), mask)
    return out


def generate_vertical_cover(
    photo_paths: list[Path],
    pillar: str,
    headline: str,
    sub_badge: str,
    out_path: Path,
) -> Path:
    """1080x1920 Ultra-Shock Full-Bleed Baked Shorts Cover (Frame 0..17 = 0.60s) for Mobile Cover Picking."""
    W, H = 1080, 1920
    theme = VISUAL_THEMES.get(pillar, VISUAL_THEMES["sound_quiz"])
    canvas = Image.new("RGBA", (W, H), (*theme["bg_bot"], 255))

    if photo_paths:
        if pillar == "sound_quiz":
            # Left = razor-sharp animal | Right = dark mystery silhouette + GIANT '?' + soundwaves + arrow!
            p_left = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W // 2, H))
            r_src = photo_paths[1] if len(photo_paths) >= 2 else photo_paths[0]
            p_right_raw = _cover_fit(Image.open(r_src).convert("RGB"), W // 2, H)
            p_right = ImageEnhance.Color(
                ImageEnhance.Brightness(p_right_raw.filter(ImageFilter.GaussianBlur(radius=9))).enhance(0.20)
            ).enhance(1.5)
            canvas.paste(p_left.convert("RGBA"), (0, 0))
            canvas.paste(p_right.convert("RGBA"), (W // 2, 0))

            beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(beam).line([(W // 2, 0), (W // 2, H)], fill=(56, 242, 224, 235), width=22)
            canvas = Image.alpha_composite(canvas, beam.filter(ImageFilter.GaussianBlur(radius=12)))
            ImageDraw.Draw(canvas).line([(W // 2, 0), (W // 2, H)], fill=(255, 255, 255, 255), width=5)

            qx_c, qy_c = int(W * 0.75), 955
            canvas = _draw_soundwave_arcs(canvas, qx_c, qy_c, radii=(150, 210, 270), color=(56, 242, 224))
            ql = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            f_q = _font("display", 390)
            qbb = ImageDraw.Draw(ql).textbbox((0, 0), "?", font=f_q)
            qx = qx_c - (qbb[2] - qbb[0]) // 2 - qbb[0]
            qy = qy_c - (qbb[3] - qbb[1]) // 2 - qbb[1]
            ImageDraw.Draw(ql).text((qx, qy), "?", font=f_q, fill=(255, 224, 42, 245))
            canvas = Image.alpha_composite(canvas, ql.filter(ImageFilter.GaussianBlur(radius=24)))
            ImageDraw.Draw(canvas).text((qx, qy), "?", font=f_q, fill=(255, 232, 56, 255), stroke_width=12, stroke_fill=(8, 12, 32, 255))
            canvas = _draw_glow_arrow(canvas, (350, 1145), (595, 1020), color=(255, 48, 76), width=22, head_len=62)

        elif pillar == "showdown" and len(photo_paths) >= 2:
            p1 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H // 2))
            p2 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[1]).convert("RGB"), W, H // 2))
            canvas.paste(p1.convert("RGBA"), (0, 0))
            canvas.paste(p2.convert("RGBA"), (0, H // 2))
            canvas = _draw_lightning_divider(canvas, H // 2, W)

            glow_vs = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(glow_vs).ellipse([W // 2 - 150, H // 2 - 150, W // 2 + 150, H // 2 + 150], fill=(255, 42, 82, 225))
            canvas = Image.alpha_composite(canvas, glow_vs.filter(ImageFilter.GaussianBlur(radius=22)))
            d = ImageDraw.Draw(canvas)
            d.ellipse([W // 2 - 108, H // 2 - 108, W // 2 + 108, H // 2 + 108], fill=(255, 42, 82, 255), outline=(255, 228, 42, 255), width=6)
            f_vs = _font("display", 118)
            vbb = d.textbbox((0, 0), "VS", font=f_vs)
            d.text((W // 2 - (vbb[2] - vbb[0]) // 2 - vbb[0], H // 2 - (vbb[3] - vbb[1]) // 2 - vbb[1]), "VS", font=f_vs, fill=(255, 255, 255, 255))

        elif pillar == "hidden_spot":
            p0 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H))
            canvas = p0.convert("RGBA")
            tx, ty, tr = int(W * 0.54), 980, 175
            ring_g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(ring_g).ellipse([tx - tr, ty - tr, tx + tr, ty + tr], outline=(255, 52, 74, 240), width=26)
            canvas = Image.alpha_composite(canvas, ring_g.filter(ImageFilter.GaussianBlur(radius=14)))
            ImageDraw.Draw(canvas).ellipse([tx - tr, ty - tr, tx + tr, ty + tr], outline=(255, 52, 74, 255), width=14)
            ImageDraw.Draw(canvas).ellipse([tx - tr + 10, ty - tr + 10, tx + tr - 10, ty + tr - 10], outline=(255, 232, 56, 230), width=4)
            canvas = _draw_glow_arrow(canvas, (195, 1180), (tx - tr - 18, ty + 35), color=(255, 48, 76), width=22, head_len=64)

        else:  # animal_beats / fallback
            p0 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H))
            canvas = p0.convert("RGBA")
            eq_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ed = ImageDraw.Draw(eq_layer)
            heights = [55, 95, 145, 85, 170, 125, 190, 130, 165, 95, 140, 70]
            bx0, bw_bar, gap = 150, 44, 22
            base_y = 1305
            for i, bh in enumerate(heights):
                x0 = bx0 + i * (bw_bar + gap)
                col = (56, 242, 224, 225) if i % 2 == 0 else (255, 224, 42, 225)
                ed.rounded_rectangle([x0, base_y - bh, x0 + bw_bar, base_y], radius=16, fill=col)
            canvas = Image.alpha_composite(canvas, eq_layer.filter(ImageFilter.GaussianBlur(radius=10)))
            fd = ImageDraw.Draw(canvas)
            for i, bh in enumerate(heights):
                x0 = bx0 + i * (bw_bar + gap)
                col = (56, 242, 224, 255) if i % 2 == 0 else (255, 228, 56, 255)
                fd.rounded_rectangle([x0, base_y - bh, x0 + bw_bar, base_y], radius=16, fill=col, outline=(8, 12, 32, 230), width=3)

    canvas = _add_soft_vignette(canvas, top_h=650, bot_h=690, top_alpha=225, bot_alpha=240)

    # Crisp Red Panda DJ signature top-right (above headline zone)
    mascot = _load_mascot_clean(92)
    if mascot:
        canvas.alpha_composite(mascot, (W - 134, 88))

    # 1. GIANT SHOCK FLOATING HEADLINE (Upper-Center Safe Zone y=230)
    lines = _split_shock_lines(headline)
    canvas = _draw_giant_floating_text(canvas, lines, W // 2, 230, font_size=182, max_w=W - 72, line_gap=8)

    # 2. CRYSTAL-CLEAR PLAIN-ENGLISH BAIT SUBTITLE (Lower Safe Zone y=1375, well above Shorts UI!)
    if sub_badge:
        sub_clean = " ".join(sub_badge.upper().split())
        canvas = _draw_giant_floating_text(
            canvas,
            [(sub_clean, (56, 242, 224))],
            W // 2,
            1375,
            font_size=70,
            max_w=W - 110,
            line_gap=4,
        )

    canvas.convert("RGB").save(out_path, format="PNG", optimize=True)
    return out_path


# ==================== EDITORIAL THUMBNAIL ENGINE v7.2 (1280x720 3-LAYER DOCUMENTARY) ====================

EDITORIAL_STYLES: tuple[str, ...] = (
    "cinema_gradient",
    "vox_highlight",
    "magazine_left",
    "clean_duo",
)

EDITORIAL_PALETTES: dict[str, dict[str, Any]] = {
    # Aerospace Cyan (Sound Quiz / Mega Mix)
    "sound_quiz": {
        "lead_grad": ((255, 255, 255), (204, 222, 238)),
        "accent_grad": ((186, 230, 253), (14, 165, 233)),
        "tape_bg": (56, 189, 248),
        "tape_fg": (7, 14, 26),
        "tint": (5, 12, 22),
    },
    # Burnished Gold (Tier List)
    "tier_list": {
        "lead_grad": ((255, 251, 235), (226, 214, 192)),
        "accent_grad": ((254, 243, 180), (245, 158, 11)),
        "tape_bg": (250, 204, 21),
        "tape_fg": (10, 14, 24),
        "tint": (10, 10, 18),
    },
    # Documentary Crimson (Scale Compare / Showdown)
    "scale_compare": {
        "lead_grad": ((255, 255, 255), (218, 218, 228)),
        "accent_grad": ((255, 122, 145), (225, 29, 72)),
        "tape_bg": (225, 29, 72),
        "tape_fg": (255, 255, 255),
        "tint": (12, 8, 15),
    },
    # Luminous Forest Emerald (Wild Lineup / Hidden Spot / Animal Beats)
    "wild_lineup": {
        "lead_grad": ((255, 255, 255), (212, 228, 220)),
        "accent_grad": ((167, 243, 208), (16, 185, 129)),
        "tape_bg": (52, 211, 153),
        "tape_fg": (6, 18, 14),
        "tint": (5, 14, 12),
    },
}


def _select_editorial_palette(pillar: str, subformat: str) -> dict[str, Any]:
    sub = (subformat or "").strip().lower()
    pil = (pillar or "").strip().lower()
    if sub == "tier_list":
        return EDITORIAL_PALETTES["tier_list"]
    if sub == "scale_compare" or pil == "showdown":
        return EDITORIAL_PALETTES["scale_compare"]
    if sub in ("wild_lineup", "wild_secret") or pil in ("hidden_spot", "animal_beats"):
        return EDITORIAL_PALETTES["wild_lineup"]
    return EDITORIAL_PALETTES["sound_quiz"]


def _pick_best_hero_photo(photo_paths: list[Path]) -> Path | None:
    """Pick the strongest 16:9 landscape hero wildlife photo (AR + bokeh subject separation + sharpness)."""
    best_path: Path | None = None
    best_score = -1e9
    for idx, p in enumerate(photo_paths):
        try:
            with Image.open(p) as im_raw:
                w, h = im_raw.size
                if w < 480 or h < 320:
                    continue
                ar = w / max(1, h)
                rgb = im_raw.convert("RGB")
                probe = np.asarray(rgb.resize((160, 90), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        except Exception:
            continue

        r, g, b = probe[:, :, 0], probe[:, :, 1], probe[:, :, 2]
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        mean_lum = float(lum.mean())
        cmax = np.maximum(np.maximum(r, g), b)
        cmin = np.minimum(np.minimum(r, g), b)
        sat = float(np.where(cmax > 0.05, (cmax - cmin) / np.maximum(cmax, 1e-4), 0.0).mean())

        roi = lum[14:74, 24:136]
        roi_sharp = float(np.abs(np.diff(roi, axis=1)).mean() + np.abs(np.diff(roi, axis=0)).mean())

        top_band = lum[:12, :]
        edge_sharp = float(np.abs(np.diff(top_band, axis=1)).mean() + np.abs(np.diff(top_band, axis=0)).mean())
        bokeh_sep = max(0.0, roi_sharp - edge_sharp)

        if ar >= 1.40:
            ar_score = 3.5
        elif ar >= 1.20:
            ar_score = 2.2
        elif ar >= 0.95:
            ar_score = 0.5
        else:
            ar_score = -3.5

        res_score = min(1.5, (w * h) / (1280.0 * 720.0))
        exp_penalty = 0.0 if (0.14 <= mean_lum <= 0.86) else -2.2
        exp_score = max(-1.5, 1.2 - abs(mean_lum - 0.45) * 2.0) + exp_penalty
        score = ar_score + res_score + roi_sharp * 18.0 + bokeh_sep * 14.0 + sat * 2.0 + exp_score - idx * 0.05
        if score > best_score:
            best_score = score
            best_path = p
    return best_path or (photo_paths[0] if photo_paths else None)


def _prepare_editorial_hero_bg(
    hero_path: Path | None,
    tint: tuple[int, int, int],
    w: int = 1280,
    h: int = 720,
) -> Image.Image:
    """Build full-bleed dramatic wildlife hero canvas with smart saliency mirroring + head-safe vertical crop."""
    if not hero_path or not Path(hero_path).exists():
        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
        dx = (xx - 0.72) * 1.25
        dy = (yy - 0.48) * 1.05
        spot = np.exp(-(dx * dx + dy * dy) * 4.5)[:, :, None]
        base = np.array(tint, dtype=np.float32)[None, None, :]
        glow = np.clip(base + np.array([28.0, 52.0, 74.0], dtype=np.float32)[None, None, :], 0, 255)
        comp = base + (glow - base) * (spot * 0.85)
        return Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8)).convert("RGBA")

    raw = Image.open(hero_path).convert("RGB")
    mx, my = max(4, int(raw.width * 0.02)), max(4, int(raw.height * 0.02))
    if raw.width > 400 and raw.height > 240:
        raw = raw.crop((mx, my, raw.width - mx, raw.height - my))

    # Smart Left-vs-Right Saliency Check: mirror so hero animal sits cleanly on Right half behind 0 text!
    probe = np.asarray(raw.resize((160, 90), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    lum = 0.299 * probe[:, :, 0] + 0.587 * probe[:, :, 1] + 0.114 * probe[:, :, 2]
    grad = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1])) + np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
    saliency = lum * 0.35 + grad * 2.4
    left_energy = float(saliency[10:80, 12:68].mean())
    right_energy = float(saliency[10:80, 92:148].mean())
    if left_energy > right_energy * 1.05:
        raw = ImageOps.mirror(raw)
        saliency = np.fliplr(saliency)

    # Compute saliency-weighted vertical center on subject half, clamped to [0.24, 0.48] so heads/eyes never clip
    sub_sal = saliency[8:82, 76:152]
    row_weights = (sub_sal.mean(axis=1) ** 2) + 1e-6
    row_coords = np.linspace(8.0 / 90.0, 82.0 / 90.0, sub_sal.shape[0], dtype=np.float32)
    sal_cy = float(np.sum(row_weights * row_coords) / np.sum(row_weights))
    best_cy = max(0.24, min(0.48, sal_cy))

    raw = ImageEnhance.Contrast(raw).enhance(1.13)
    raw = ImageEnhance.Color(raw).enhance(1.12)
    raw = ImageEnhance.Sharpness(raw).enhance(1.15)
    bg = ImageOps.fit(raw, (w, h), method=Image.Resampling.LANCZOS, centering=(0.54, best_cy))

    # Silky exponential left-column scrim (preserves right 55% crisp & bright)
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    scrim_mask = np.clip((0.64 - xx) / 0.64, 0.0, 1.0) ** 1.48
    bg_arr = np.asarray(bg, dtype=np.float32)
    tint_arr = np.array(tint, dtype=np.float32)[None, None, :]
    alpha = scrim_mask[:, :, None] * 0.90
    comp = bg_arr * (1.0 - alpha) + tint_arr * alpha
    return Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8)).convert("RGBA")


def _compose_editorial_copy(
    pillar: str,
    subformat: str,
    headline: str,
    badge_text: str,
    scale_values: list[str] | None,
) -> tuple[str, str, str]:
    """Compose rich 3-layer (hook_text, eyebrow, sub_hook) tailored to Long-form subformat."""
    sub = (subformat or "").strip().lower()
    pil = (pillar or "").strip().lower()
    hl_clean = " ".join((headline or "").upper().split())
    bg_clean = " ".join((badge_text or "").upper().split())
    vals = [str(v).upper().strip() for v in (scale_values or []) if str(v).strip()]

    if sub == "tier_list":
        eyebrow = "ANIMAL POWER TIER LIST"
        words = hl_clean.split()
        hook = hl_clean if (len(words) >= 2 and hl_clean not in ("WHO WINS?", "TEST YOUR EARS")) else "WHO MAKES S-TIER?!"
        sub_hook = "D-TIER TO S-TIER RANKED"
        return hook, eyebrow, sub_hook

    if sub == "scale_compare":
        is_lb = any("LB" in txt for txt in (hl_clean, bg_clean, *vals))
        eyebrow = "HEAVIEST ANIMALS SCALE" if is_lb else "EXTREME ANIMAL SCALE"
        if vals:
            top_v = vals[-1]
            if len(hl_clean.split()) >= 3 and any(tok in hl_clean for tok in ("TO", "VS", "BEAST", "APEX", "HUMAN")):
                hook = hl_clean
            elif len(vals) >= 2 and len(f"{vals[0]} TO {top_v}") <= 24:
                hook = f"{vals[0]} TO {top_v}"
            else:
                hook = f"HUMAN TO {top_v}" if len(f"HUMAN TO {top_v}") <= 24 else f"{top_v} APEX BEAST"
        else:
            hook = hl_clean or "EXTREME ANIMAL SCALE"
        sub_hook = f"FROM {vals[0]} TO APEX GIANT" if len(vals) >= 2 else "HUMAN VS APEX GIANTS"
        return hook, eyebrow, sub_hook

    if sub == "sound_quiz" or pil in ("sound_quiz", "mega_mix"):
        eyebrow = bg_clean if (bg_clean and len(bg_clean) >= 6 and len(bg_clean) <= 28) else "10 REAL ANIMAL SOUNDS"
        words = hl_clean.split()
        if not words:
            hook = "99% FAIL ACT 3!"
        elif len(words) <= 2 and "99%" in hl_clean and "FAIL" in hl_clean:
            hook = "99% FAIL ACT 3!"
        else:
            hook = hl_clean
        sub_hook = "EASY • TRICKY • IMPOSSIBLE"
        return hook, eyebrow, sub_hook

    eyebrow = bg_clean if (bg_clean and len(bg_clean) >= 6 and len(bg_clean) <= 28) else "WILDLIFE SOUND TEST"
    hook = hl_clean or "ONLY 1% HEAR THIS"
    sub_hook = "CAN YOU GUESS ALL 10?"
    return hook, eyebrow, sub_hook


def _split_balanced_lines(text: str, max_line_chars: int = 14, max_lines: int = 3) -> list[str]:
    """Split headline into balanced visual lines (avoiding tiny 2-char orphan endings like '3!')."""
    words = [w for w in (text or "").strip().upper().split() if w]
    if not words:
        return ["99% FAIL", "ACT 3!"]
    if len(words) == 1:
        return [words[0]]
    if len(words) == 2:
        joined = " ".join(words)
        return [joined] if len(joined) <= max_line_chars and len(words[0]) <= 4 else words

    def _score_parts(parts: list[str]) -> float:
        lens = [len(p) for p in parts]
        mx, mn = max(lens), min(lens)
        overflow = sum(max(0, l - max_line_chars) * 6.0 for l in lens)
        orphan = sum(8.0 for l in lens if l <= 3) + (4.5 if len(parts[-1]) <= 4 else 0.0)
        return mx * 1.4 + (mx - mn) * 1.1 + overflow + orphan

    best_2: list[str] | None = None
    best_2_score = 1e9
    for i in range(1, len(words)):
        cand = [" ".join(words[:i]), " ".join(words[i:])]
        sc = _score_parts(cand)
        if sc < best_2_score:
            best_2_score = sc
            best_2 = cand

    if best_2 and max(len(x) for x in best_2) <= max_line_chars:
        return best_2

    if max_lines >= 3 and len(words) >= 3:
        best_3: list[str] | None = None
        best_3_score = 1e9
        for i in range(1, len(words) - 1):
            for j in range(i + 1, len(words)):
                cand = [" ".join(words[:i]), " ".join(words[i:j]), " ".join(words[j:])]
                sc = _score_parts(cand)
                if sc < best_3_score:
                    best_3_score = sc
                    best_3 = cand
        if best_3:
            return best_3

    return best_2 or [" ".join(words)]


def _fit_line_font(
    font_role: str,
    text: str,
    max_width: int,
    max_font: int,
    min_font: int = 44,
    stroke_w: int = 2,
) -> tuple[ImageFont.FreeTypeFont, tuple[int, int, int, int], int]:
    dummy = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    for sz in range(max_font, min_font - 1, -2):
        f = _font(font_role, sz)
        bb = dummy.textbbox((0, 0), text, font=f, stroke_width=stroke_w)
        if (bb[2] - bb[0]) <= max_width:
            return f, bb, sz
    f = _font(font_role, min_font)
    return f, dummy.textbbox((0, 0), text, font=f, stroke_width=stroke_w), min_font


def _render_gradient_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    grad_top: tuple[int, int, int],
    grad_bot: tuple[int, int, int],
    stroke_w: int = 2,
    bloom_alpha: int = 0,
) -> Image.Image:
    pad = 28
    td = ImageDraw.Draw(Image.new("RGBA", (8, 8), (0, 0, 0, 0)))
    bb = td.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = max(4, bb[2] - bb[0]), max(4, bb[3] - bb[1])
    w, h = tw + pad * 2, th + pad * 2

    mask = Image.new("L", (w, h), 0)
    ox, oy = pad - bb[0], pad - bb[1]
    ImageDraw.Draw(mask).text((ox, oy), text, font=font, fill=255)

    y_grad = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    grad_rgb = np.zeros((h, w, 3), dtype=np.uint8)
    for c in range(3):
        grad_rgb[:, :, c] = np.clip(grad_top[c] * (1.0 - y_grad) + grad_bot[c] * y_grad, 0, 255).astype(np.uint8)
    fill_im = Image.fromarray(grad_rgb).convert("RGBA")
    fill_im.putalpha(mask)

    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    shad_mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shad_mask).text((ox + 4, oy + 9), text, font=font, fill=225)
    shad_mask = shad_mask.filter(ImageFilter.GaussianBlur(radius=16))
    shad = Image.new("RGBA", (w, h), (4, 6, 12, 0))
    shad.putalpha(shad_mask)
    canvas = Image.alpha_composite(canvas, shad)

    if bloom_alpha > 0:
        bm = mask.filter(ImageFilter.GaussianBlur(radius=18))
        bm_arr = (np.asarray(bm, dtype=np.float32) * (bloom_alpha / 255.0)).astype(np.uint8)
        bloom_im = Image.new("RGBA", (w, h), (grad_bot[0], grad_bot[1], grad_bot[2], 0))
        bloom_im.putalpha(Image.fromarray(bm_arr))
        canvas = Image.alpha_composite(canvas, bloom_im)

    if stroke_w > 0:
        st_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(st_im).text(
            (ox, oy), text, font=font, fill=(0, 0, 0, 0), stroke_width=stroke_w, stroke_fill=(6, 8, 14, 210)
        )
        canvas = Image.alpha_composite(canvas, st_im)

    return Image.alpha_composite(canvas, fill_im)


def _render_vox_tape_line(
    text: str,
    font: ImageFont.FreeTypeFont,
    tape_bg: tuple[int, int, int],
    tape_fg: tuple[int, int, int],
    angle_deg: float = -1.8,
) -> Image.Image:
    td = ImageDraw.Draw(Image.new("RGBA", (8, 8), (0, 0, 0, 0)))
    bb = td.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = max(24, int(th * 0.28)), max(14, int(th * 0.16))
    bw, bh = tw + px * 2, th + py * 2
    margin = 24
    tape = Image.new("RGBA", (bw + margin * 2, bh + margin * 2), (0, 0, 0, 0))
    rad = max(10, min(16, int(bh * 0.14)))
    ImageDraw.Draw(tape).rounded_rectangle([margin, margin, margin + bw, margin + bh], radius=rad, fill=(*tape_bg, 255))
    ImageDraw.Draw(tape).text((margin + px - bb[0], margin + py - bb[1]), text, font=font, fill=(*tape_fg, 255))
    tape = tape.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    bbox = tape.getbbox()
    if bbox:
        tape = tape.crop(bbox)

    sh_pad = 22
    out = Image.new("RGBA", (tape.width + sh_pad * 2, tape.height + sh_pad * 2), (0, 0, 0, 0))
    tsh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    tsh.paste((0, 0, 0, 185), (sh_pad, sh_pad + 10), tape.split()[3])
    tsh = tsh.filter(ImageFilter.GaussianBlur(radius=14))
    out = Image.alpha_composite(out, tsh)
    out.alpha_composite(tape, (sh_pad, sh_pad))
    return out


def _draw_curved_editorial_arrow(
    canvas: Image.Image,
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    color: tuple[int, int, int],
    width: int = 8,
) -> Image.Image:
    """Sleek thin curved quadratic Bezier editorial arrow guiding gaze toward focal animal."""
    pts = []
    for i in range(25):
        s = i / 24.0
        inv = 1.0 - s
        pts.append(
            (
                inv * inv * p0[0] + 2.0 * inv * s * p1[0] + s * s * p2[0],
                inv * inv * p0[1] + 2.0 * inv * s * p1[1] + s * s * p2[1],
            )
        )

    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).line([(x + 4, y + 6) for x, y in pts], fill=(0, 0, 0, 185), width=width + 5, joint="curve")
    sh = sh.filter(ImageFilter.GaussianBlur(radius=6))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.line(pts, fill=(*color, 240), width=width, joint="curve")
    tip, prev = pts[-1], pts[-3]
    ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
    hl = max(24, width * 3.4)
    a1 = (tip[0] - hl * math.cos(ang - 0.52), tip[1] - hl * math.sin(ang - 0.52))
    a2 = (tip[0] - hl * math.cos(ang + 0.52), tip[1] - hl * math.sin(ang + 0.52))
    ld.line([a1, tip, a2], fill=(*color, 248), width=width, joint="curve")

    out = Image.alpha_composite(canvas, sh)
    return Image.alpha_composite(out, layer)


def _render_sub_hook_card(
    text: str,
    accent: tuple[int, int, int],
    max_w: int = 500,
) -> Image.Image | None:
    """Render sleek dark frosted glass curiosity kicker card with 7px solid left accent stripe."""
    clean = " ".join((text or "").upper().split())
    if not clean:
        return None
    dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8), (0, 0, 0, 0)))
    font = _font("ui", 26)
    for sz in range(26, 15, -1):
        cand = _font("ui", sz)
        bb = dummy.textbbox((0, 0), clean, font=cand)
        if (bb[2] - bb[0]) <= max_w - 42:
            font = cand
            break
    bb = dummy.textbbox((0, 0), clean, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_l, pad_r, pad_y = 22, 20, 12
    cw = min(max_w, tw + pad_l + pad_r)
    ch = th + pad_y * 2
    rad = 10

    # Rounded mask so 7px left stripe hugs the exact glass corner radius cleanly
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=rad, fill=255)

    card = Image.new("RGBA", (cw, ch), (10, 14, 24, 198))
    cd = ImageDraw.Draw(card)
    cd.rectangle([0, 0, 7, ch], fill=(*accent, 255))
    card.putalpha(Image.fromarray(np.minimum(np.asarray(card)[:, :, 3], np.asarray(mask))))

    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=rad, outline=(*accent, 225), width=2)
    tx = pad_l - bb[0]
    ty = (ch - th) // 2 - bb[1]
    cd.text((tx + 1, ty + 2), clean, font=font, fill=(4, 6, 12, 210))
    cd.text((tx, ty), clean, font=font, fill=(255, 255, 255, 252))

    sh_pad = 16
    out = Image.new("RGBA", (cw + sh_pad * 2, ch + sh_pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [sh_pad, sh_pad + 6, sh_pad + cw, sh_pad + ch + 6], radius=rad, fill=(2, 4, 10, 185)
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=10))
    out = Image.alpha_composite(out, sh)
    out.alpha_composite(card, (sh_pad, sh_pad))
    return out


def _render_editorial_thumbnail_single(
    hero_path: Path | None,
    hook_text: str,
    eyebrow: str,
    sub_hook: str,
    palette: dict[str, Any],
    style_name: str,
    out_path: Path,
) -> Path:
    W, H = 1280, 720
    lead_grad = palette["lead_grad"]
    accent_grad = palette["accent_grad"]
    tape_bg = palette["tape_bg"]
    tape_fg = palette["tape_fg"]
    tint = palette["tint"]

    canvas = _prepare_editorial_hero_bg(hero_path, tint, W, H)

    style_specs = {
        "cinema_gradient": ("anton", 112, 128, 14),
        "vox_highlight": ("barlow", 100, 112, 14),
        "magazine_left": ("ui", 86, 98, 13),
        "clean_duo": ("bebas", 118, 134, 14),
    }
    font_role, lead_max, climax_max, max_ch = style_specs.get(style_name, style_specs["cinema_gradient"])

    lines = _split_balanced_lines(hook_text, max_line_chars=max_ch, max_lines=3)
    left_x = 64
    max_col_w = 490  # Strict clamp inside X in [64..575] -> clean framing away from right focal animal!

    fitted = []
    for li, ln in enumerate(lines):
        is_punch = (li == len(lines) - 1)
        avail = int(max_col_w * 0.84) if (style_name == "vox_highlight" and is_punch) else max_col_w
        cap = climax_max if is_punch else lead_max
        f, bb, sz = _fit_line_font(font_role, ln, avail, cap, min_font=44, stroke_w=2)
        fitted.append((ln, f, bb, sz, is_punch))

    min_sz = min(x[3] for x in fitted)
    max_allowed = max(46, int(min_sz * 1.48))
    blocks: list[tuple[Image.Image, bool]] = []
    for ln, f, _bb, sz, is_punch in fitted:
        if sz > max_allowed:
            f = _font(font_role, max_allowed)
        if is_punch and style_name == "vox_highlight":
            blk = _render_vox_tape_line(ln, f, tape_bg, tape_fg, angle_deg=-1.8)
        elif is_punch:
            blk = _render_gradient_text(ln, f, accent_grad[0], accent_grad[1], stroke_w=2, bloom_alpha=72)
        else:
            blk = _render_gradient_text(
                ln,
                f,
                lead_grad[0],
                lead_grad[1],
                stroke_w=2 if style_name != "vox_highlight" else 1,
                bloom_alpha=0,
            )
        blocks.append((blk, is_punch))

    sub_card = _render_sub_hook_card(sub_hook, tape_bg, max_w=500)
    sh_pad = 16
    has_arrow = style_name in ("cinema_gradient", "clean_duo")
    arrow_alloc = 54 if has_arrow else 0

    gap = -28
    blocks_h = sum(b.height for b, _ in blocks) + gap * max(0, len(blocks) - 1)
    eye_alloc = 42
    last_is_tape = bool(blocks and blocks[-1][1] and style_name == "vox_highlight")
    sub_offset = 14 if last_is_tape else 8
    sub_h = (sub_card.height - sh_pad * 2) if sub_card else 0
    total_stack_h = eye_alloc + blocks_h + (sub_offset + sub_h if sub_card else 0) + arrow_alloc

    eye_y = max(62, (H - total_stack_h) // 2)
    # Keep bottom safely above frame floor
    if eye_y + total_stack_h > H - 34:
        eye_y = max(46, H - 34 - total_stack_h)
    y_cursor = eye_y + eye_alloc

    # Layer 1 — Top Eyebrow (ALL 4 styles!)
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle([left_x, eye_y, left_x + 8, eye_y + 30], radius=3, fill=(*tape_bg, 255))
    eye_clean = " ".join((eyebrow or "WILDLIFE QUIZ").upper().split())[:30]
    f_eye = _font("mono", 24)
    for esz in range(24, 16, -1):
        cand_f = _font("mono", esz)
        ebb = dr.textbbox((0, 0), eye_clean, font=cand_f)
        if (ebb[2] - ebb[0]) <= 490:
            f_eye = cand_f
            break
    ebb = dr.textbbox((0, 0), eye_clean, font=f_eye)
    ey_tx = left_x + 20 - ebb[0]
    ey_ty = eye_y + (30 - (ebb[3] - ebb[1])) // 2 - ebb[1]
    dr.text((ey_tx + 2, ey_ty + 3), eye_clean, font=f_eye, fill=(4, 6, 12, 220))
    dr.text((ey_tx, ey_ty), eye_clean, font=f_eye, fill=(*accent_grad[0], 250))

    # Layer 2 — GIANT 2-to-3 Line Hero Punchline
    last_bottom_y = y_cursor
    for blk, is_punch in blocks:
        offset_x = 22 if (is_punch and style_name == "vox_highlight") else 28
        px = max(32, left_x - offset_x)
        canvas.alpha_composite(blk, (px, int(y_cursor)))
        y_cursor += blk.height + gap
        last_bottom_y = int(y_cursor)

    # Layer 3 — Frosted Dark Glass Sub-Hook Kicker
    sub_bottom_y = last_bottom_y
    if sub_card:
        sub_y = last_bottom_y + sub_offset
        canvas.alpha_composite(sub_card, (left_x - sh_pad, sub_y - sh_pad))
        sub_bottom_y = sub_y + sub_h

    # Curved Bezier Arrow cleanly below Layer 3
    if has_arrow:
        arr_y = min(642, sub_bottom_y + 22)
        arr_col = tape_bg if style_name == "cinema_gradient" else (248, 250, 252)
        canvas = _draw_curved_editorial_arrow(
            canvas,
            p0=(left_x + 48, arr_y + 18),
            p1=(left_x + 265, arr_y + 44),
            p2=(568, arr_y - 34),
            color=arr_col,
            width=8,
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(str(out_path), format="JPEG", quality=93, optimize=True)
    return out_path


def generate_landscape_thumbnail(
    photo_paths: list[Path],
    pillar: str,
    headline: str,
    badge_text: str,
    out_path: Path,
    subformat: str = "",
    animal_names: list[str] | None = None,
    scale_values: list[str] | None = None,
    seed: int = 0,
    style_override: str = "",
    generate_ab_variants: bool = False,
    eyebrow_override: str = "",
    sub_hook_override: str = "",
) -> Path:
    """1280x720 Editorial Thumbnail Engine v7.2 (3-Layer Documentary Copy + Full-Bleed Hero + A/B/C Variants)."""
    valid_photos = [p for p in (photo_paths or []) if p and Path(p).exists()]
    hero_path = _pick_best_hero_photo(valid_photos)
    palette = _select_editorial_palette(pillar, subformat)
    hook_text, eyebrow, sub_hook = _compose_editorial_copy(pillar, subformat, headline, badge_text, scale_values)
    if eyebrow_override.strip():
        eyebrow = eyebrow_override.strip().upper()
    if sub_hook_override.strip():
        sub_hook = sub_hook_override.strip().upper()

    forced = (style_override or "").strip().lower()
    style_name = forced if forced in EDITORIAL_STYLES else EDITORIAL_STYLES[seed % len(EDITORIAL_STYLES)]

    _render_editorial_thumbnail_single(hero_path, hook_text, eyebrow, sub_hook, palette, style_name, out_path)

    if generate_ab_variants:
        other_styles = [s for s in EDITORIAL_STYLES if s != style_name][:2]
        for tag, alt_st in zip(("B", "C"), other_styles):
            alt_out = out_path.parent / f"thumbnail_{tag}_{alt_st}.jpg"
            _render_editorial_thumbnail_single(hero_path, hook_text, eyebrow, sub_hook, palette, alt_st, alt_out)

    return out_path
