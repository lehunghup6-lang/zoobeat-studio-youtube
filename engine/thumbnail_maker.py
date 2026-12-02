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

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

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


def generate_landscape_thumbnail(
    photo_paths: list[Path],
    pillar: str,
    headline: str,
    badge_text: str,
    out_path: Path,
) -> Path:
    """1280x720 High-CTR Shock YouTube Thumbnail (< 2MB, bottom-right YT timestamp corner kept clear)."""
    W, H = 1280, 720
    canvas = Image.new("RGBA", (W, H), (8, 12, 32, 255))

    if len(photo_paths) >= 2:
        p_left = _cover_fit(Image.open(photo_paths[0]).convert("RGB"), W // 2, H)
        p_left_dark = ImageEnhance.Brightness(p_left.filter(ImageFilter.GaussianBlur(radius=7))).enhance(0.22)
        p_left_dark = ImageEnhance.Color(p_left_dark).enhance(1.5)
        p_right = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[1]).convert("RGB"), W // 2, H))

        canvas.paste(p_left_dark.convert("RGBA"), (0, 0))
        canvas.paste(p_right.convert("RGBA"), (W // 2, 0))

        beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(beam).line([(W // 2, 0), (W // 2, H)], fill=(56, 242, 224, 235), width=22)
        canvas = Image.alpha_composite(canvas, beam.filter(ImageFilter.GaussianBlur(radius=12)))
        ImageDraw.Draw(canvas).line([(W // 2, 0), (W // 2, H)], fill=(255, 255, 255, 255), width=5)

        qx_c, qy_c = W // 4, 225
        canvas = _draw_soundwave_arcs(canvas, qx_c, qy_c, radii=(130, 185), color=(56, 242, 224))
        ql = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        f_q = _font("display", 340)
        qbb = ImageDraw.Draw(ql).textbbox((0, 0), "?", font=f_q)
        qx = qx_c - (qbb[2] - qbb[0]) // 2 - qbb[0]
        qy = qy_c - (qbb[3] - qbb[1]) // 2 - qbb[1]
        ImageDraw.Draw(ql).text((qx, qy), "?", font=f_q, fill=(255, 218, 42, 235))
        canvas = Image.alpha_composite(canvas, ql.filter(ImageFilter.GaussianBlur(radius=24)))
        ImageDraw.Draw(canvas).text((qx, qy), "?", font=f_q, fill=(255, 230, 58, 255), stroke_width=11, stroke_fill=(8, 12, 32, 255))
        canvas = _draw_glow_arrow(canvas, (W // 2 + 125, 315), (qx_c + 120, 260), color=(255, 48, 76), width=18, head_len=52)
    elif photo_paths:
        p0 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H))
        canvas = p0.convert("RGBA")

    canvas = _add_soft_vignette(canvas, top_h=120, bot_h=370, top_alpha=120, bot_alpha=245)

    mascot = _load_mascot_clean(92)
    if mascot:
        canvas.alpha_composite(mascot, (W - 130, 24))

    lines = _split_shock_lines(headline)
    top_y = H - 305 if len(lines) == 2 else H - 205
    if badge_text:
        canvas = _draw_giant_floating_text(
            canvas,
            [(" ".join(badge_text.upper().split()), (56, 242, 224))],
            cx=W // 2 - 48,
            top_y=top_y - 68,
            font_size=48,
            max_w=W - 220,
            line_gap=2,
        )
    canvas = _draw_giant_floating_text(canvas, lines, cx=W // 2 - 48, top_y=top_y, font_size=158, max_w=W - 190, line_gap=4)

    canvas.convert("RGB").save(out_path, format="JPEG", quality=92, optimize=True)
    return out_path
