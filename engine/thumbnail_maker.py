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


def _draw_top_yellow_banner(canvas: Image.Image, text: str, h_bar: int = 96) -> Image.Image:
    """Draw a clean YouTube high-CTR yellow top banner with bold jet-black typography."""
    w, _ = canvas.size
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, w, h_bar], fill=(255, 224, 27, 255))
    d.rectangle([0, h_bar, w, h_bar + 6], fill=(10, 12, 22, 255))

    clean = " ".join((text or "ZOO BEAT STUDIO").upper().split())
    fs = 66
    while fs > 28:
        f = _font("display", fs)
        bb = d.textbbox((0, 0), clean, font=f)
        if (bb[2] - bb[0]) <= (w - 64):
            break
        fs -= 3
    f = _font("display", fs)
    bb = d.textbbox((0, 0), clean, font=f)
    tx = (w - (bb[2] - bb[0])) // 2 - bb[0]
    ty = (h_bar - (bb[3] - bb[1])) // 2 - bb[1]
    d.text((tx, ty), clean, font=f, fill=(10, 12, 22, 255))
    return canvas


def _draw_pill_label(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    fill_col: tuple[int, int, int],
    text_col: tuple[int, int, int] = (10, 12, 22),
    outline_col: tuple[int, int, int] = (255, 255, 255),
    font_size: int = 34,
    max_w: int = 340,
    radius: int = 16,
) -> tuple[int, int]:
    """Draw a high-contrast rounded pill centered at (cx, cy) and return (pw, ph)."""
    clean = " ".join((text or "").upper().split())
    fs = font_size
    while fs > 20:
        f = _font("display", fs)
        bb = draw.textbbox((0, 0), clean, font=f)
        if (bb[2] - bb[0]) + 34 <= max_w:
            break
        fs -= 2
    f = _font("display", fs)
    bb = draw.textbbox((0, 0), clean, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pw, ph = tw + 34, th + 20
    x0, y0 = cx - pw // 2, cy - ph // 2
    draw.rounded_rectangle(
        [x0, y0, x0 + pw, y0 + ph],
        radius=radius,
        fill=(*fill_col, 248),
        outline=(*outline_col, 255),
        width=3,
    )
    draw.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), clean, font=f, fill=(*text_col, 255))
    return pw, ph


def _short_name(name: str, max_len: int = 13) -> str:
    clean = " ".join((name or "").upper().split())
    aliases = {
        "HIPPOPOTAMUS": "HIPPO",
        "BOTTLENOSE DOLPHIN": "DOLPHIN",
        "AMERICAN FLAMINGO": "FLAMINGO",
        "AFRICAN ELEPHANT": "ELEPHANT",
        "GREEN SEA TURTLE": "SEA TURTLE",
        "HUMPBACK WHALE": "WHALE",
        "AFRICAN GREY PARROT": "GREY PARROT",
        "POISON DART FROG": "DART FROG",
        "GREAT HORNED OWL": "HORNED OWL",
    }
    if clean in aliases and len(aliases[clean]) <= max_len:
        return aliases[clean]
    if len(clean) <= max_len:
        return clean
    parts = clean.split()
    if len(parts) >= 2 and len(parts[-1]) <= max_len:
        return parts[-1]
    return clean[: max_len - 1].rstrip() + "."


def _render_thumb_tier_list(
    photo_paths: list[Path],
    headline: str,
    badge_text: str,
) -> Image.Image:
    """Layout 1: Crisp S/A/B/C/D Animal Tier List + Right-Side Hero Animal + Mystery '?' Slot."""
    W, H = 1280, 720
    canvas = Image.new("RGBA", (W, H), (16, 20, 34, 255))

    # Right-side 42% full-bleed hero beast
    hero_src = photo_paths[-1] if photo_paths else None
    if hero_src:
        hero = _apply_cinematic_pop(_cover_fit(Image.open(hero_src).convert("RGB"), 530, H))
        canvas.paste(hero.convert("RGBA"), (750, 0))
    d = ImageDraw.Draw(canvas)
    d.line([(750, 0), (750, H)], fill=(255, 224, 27, 255), width=8)

    # Subtle dark top vignette on right hero for crisp badge readability
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(150):
        a = int(175 * (1.0 - y / 150.0))
        vd.line([(754, y), (W, y)], fill=(8, 10, 20, a))
    canvas = Image.alpha_composite(canvas, vig)
    d = ImageDraw.Draw(canvas)

    tiers = [
        ("S", (255, 84, 84)),
        ("A", (255, 162, 56)),
        ("B", (255, 220, 58)),
        ("C", (134, 232, 82)),
        ("D", (72, 204, 255)),
    ]
    row_h, gap, x_start, y_start, tray_w = 124, 12, 20, 22, 712
    pool = photo_paths[:-1] if len(photo_paths) > 1 else photo_paths
    idx_p = 0
    for r_idx, (ltr, col) in enumerate(tiers):
        ry = y_start + r_idx * (row_h + gap)
        # Tier letter box
        d.rounded_rectangle([x_start, ry, x_start + 108, ry + row_h], radius=12, fill=(*col, 255))
        f_ltr = _font("display", 66)
        lbb = d.textbbox((0, 0), ltr, font=f_ltr)
        d.text(
            (x_start + 54 - (lbb[2] - lbb[0]) // 2 - lbb[0], ry + row_h // 2 - (lbb[3] - lbb[1]) // 2 - lbb[1]),
            ltr,
            font=f_ltr,
            fill=(14, 16, 26, 255),
        )
        # Tier animal tray
        tx0 = x_start + 116
        d.rounded_rectangle([tx0, ry, x_start + tray_w, ry + row_h], radius=12, fill=(28, 34, 54, 255), outline=(52, 62, 92, 255), width=2)

        slot_sz = 108
        sy = ry + (row_h - slot_sz) // 2
        if r_idx == 0:
            # S-Tier: Mystery '?' card + 1 star portrait!
            qx0 = tx0 + 14
            d.rounded_rectangle([qx0, sy, qx0 + slot_sz, sy + slot_sz], radius=14, fill=(24, 42, 110, 255), outline=(255, 224, 42, 255), width=5)
            fq = _font("display", 78)
            qbb = d.textbbox((0, 0), "?", font=fq)
            d.text((qx0 + slot_sz // 2 - (qbb[2] - qbb[0]) // 2 - qbb[0], sy + slot_sz // 2 - (qbb[3] - qbb[1]) // 2 - qbb[1]), "?", font=fq, fill=(255, 228, 52, 255))
            if pool:
                thumb = _apply_cinematic_pop(_cover_fit(Image.open(pool[-1]).convert("RGB"), slot_sz, slot_sz))
                canvas.paste(thumb.convert("RGBA"), (qx0 + slot_sz + 14, sy))
                d = ImageDraw.Draw(canvas)
        else:
            max_slots = 3 if len(pool) >= 4 else 2
            for s_i in range(max_slots):
                if not pool:
                    break
                p_cur = pool[idx_p % len(pool)]
                idx_p += 1
                px = tx0 + 14 + s_i * (slot_sz + 12)
                if px + slot_sz > x_start + tray_w - 10:
                    break
                thumb = _apply_cinematic_pop(_cover_fit(Image.open(p_cur).convert("RGB"), slot_sz, slot_sz))
                canvas.paste(thumb.convert("RGBA"), (px, sy))
                d = ImageDraw.Draw(canvas)

    # Top-right punchy yellow hook box + pointing arrow into S-Tier '?' slot
    tag_txt = " ".join((headline or "WHO IS S-TIER?!").upper().split())
    if len(tag_txt) > 18:
        tag_txt = "WHO MAKES S-TIER?!"
    _draw_pill_label(d, 1020, 62, tag_txt, fill_col=(255, 224, 27), text_col=(10, 12, 22), outline_col=(10, 12, 22), font_size=44, max_w=460, radius=14)
    canvas = _draw_glow_arrow(canvas, (830, 185), (275, 86), color=(255, 54, 78), width=18, head_len=52)
    return canvas


def _render_thumb_scale_compare(
    photo_paths: list[Path],
    headline: str,
    badge_text: str,
    animal_names: list[str] | None,
    scale_values: list[str] | None,
) -> Image.Image:
    """Layout 2: 3-Panel Bright Progression Scale (Starter -> Mid -> #1 Apex) with yellow banner."""
    W, H = 1280, 720
    canvas = Image.new("RGBA", (W, H), (14, 18, 32, 255))
    top_h = 98
    panel_h = H - top_h

    n = len(photo_paths)
    idxs = [0, n // 2, n - 1] if n >= 3 else ([0, n - 1, n - 1] if n == 2 else [0, 0, 0])
    col_w, div_w = 421, 8
    xs = [0, col_w + div_w, (col_w + div_w) * 2]

    for k, pi in enumerate(idxs):
        p_im = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[pi]).convert("RGB"), col_w, panel_h))
        canvas.paste(p_im.convert("RGBA"), (xs[k], top_h))

    # Subtle bottom gradient (last 240px only — keeps upper 70% bright and vivid!)
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(H - 250, H):
        a = int(215 * (((y - (H - 250)) / 250.0) ** 1.35))
        vd.line([(0, y), (W, y)], fill=(8, 10, 22, a))
    canvas = Image.alpha_composite(canvas, vig)
    d = ImageDraw.Draw(canvas)

    # Crisp 8px white dividers
    d.rectangle([col_w, top_h, col_w + div_w, H], fill=(255, 255, 255, 255))
    d.rectangle([xs[2] - div_w, top_h, xs[2], H], fill=(255, 255, 255, 255))

    # Top yellow headline
    vals = [str(v).upper().strip() for v in (scale_values or []) if str(v).strip()]
    if len(vals) >= 2:
        banner_txt = f"{vals[0]}   TO   {vals[-1]}"
    else:
        banner_txt = " ".join((badge_text or headline or "EXTREME ANIMAL SCALE").upper().split())
    canvas = _draw_top_yellow_banner(canvas, banner_txt, h_bar=94)
    d = ImageDraw.Draw(canvas)

    # Stepped progression pills & bars (Panel 3 sits comfortably at y=430..535 — bottom-right timestamp untouched!)
    bar_colors = [(52, 232, 224), (255, 166, 46), (255, 58, 92)]
    pill_ys = [552, 504, 444]
    bar_hs = [38, 86, 146]
    names = animal_names or []

    for k, pi in enumerate(idxs):
        cx = xs[k] + col_w // 2
        val_lbl = vals[pi] if pi < len(vals) else (vals[-1] if k == 2 and vals else ("#1" if k == 2 else f"#{k + 1}"))
        nm_lbl = _short_name(names[pi], 11) if pi < len(names) else ""
        stat_txt = f"{nm_lbl}: {val_lbl}" if nm_lbl else val_lbl
        _draw_pill_label(
            d,
            cx,
            pill_ys[k],
            stat_txt,
            fill_col=bar_colors[k] if k != 1 else (255, 224, 38),
            text_col=(10, 12, 22),
            outline_col=(255, 255, 255),
            font_size=34,
            max_w=col_w - 28,
            radius=14,
        )
        bx0, bx1 = xs[k] + 54, xs[k] + col_w - 54
        by_top = pill_ys[k] + 34
        by_bot = min(618, by_top + bar_hs[k])
        d.rounded_rectangle([bx0, by_top, bx1, by_bot], radius=12, fill=(*bar_colors[k], 242), outline=(255, 255, 255, 240), width=3)

    canvas = _draw_glow_arrow(canvas, (300, 495), (920, 385), color=(255, 224, 38), width=14, head_len=44)
    return canvas


def _render_thumb_sound_quiz_abc(
    photo_paths: list[Path],
    headline: str,
    badge_text: str,
    animal_names: list[str] | None,
) -> Image.Image:
    """Layout 3: Bright 3-Panel A | B | C Wildlife Sound Quiz (zero dark half-screen blur!)."""
    W, H = 1280, 720
    canvas = Image.new("RGBA", (W, H), (14, 18, 34, 255))
    top_h = 98
    panel_h = H - top_h
    col_w, div_w = 421, 8
    xs = [0, col_w + div_w, (col_w + div_w) * 2]

    for k in range(3):
        p_src = photo_paths[k % len(photo_paths)]
        p_im = _apply_cinematic_pop(_cover_fit(Image.open(p_src).convert("RGB"), col_w, panel_h))
        canvas.paste(p_im.convert("RGBA"), (xs[k], top_h))

    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(H - 220, H):
        a = int(205 * (((y - (H - 220)) / 220.0) ** 1.35))
        vd.line([(0, y), (W, y)], fill=(8, 10, 22, a))
    canvas = Image.alpha_composite(canvas, vig)
    d = ImageDraw.Draw(canvas)

    d.rectangle([col_w, top_h, col_w + div_w, H], fill=(255, 255, 255, 255))
    d.rectangle([xs[2] - div_w, top_h, xs[2], H], fill=(255, 255, 255, 255))

    banner_txt = " ".join((badge_text or headline or "GUESS ALL 10 REAL SOUNDS!").upper().split())
    canvas = _draw_top_yellow_banner(canvas, banner_txt, h_bar=94)

    # Compact glowing soundwave '?' medallion high in center (keeps animal faces unobstructed)
    qx, qy = W // 2, 194
    canvas = _draw_soundwave_arcs(canvas, qx, qy, radii=(58, 86), color=(56, 242, 224))
    d = ImageDraw.Draw(canvas)
    d.ellipse([qx - 48, qy - 48, qx + 48, qy + 48], fill=(16, 22, 54, 245), outline=(255, 224, 38, 255), width=5)
    fq = _font("display", 70)
    qbb = d.textbbox((0, 0), "?", font=fq)
    d.text((qx - (qbb[2] - qbb[0]) // 2 - qbb[0], qy - (qbb[3] - qbb[1]) // 2 - qbb[1]), "?", font=fq, fill=(255, 228, 52, 255))

    ltr_cols = [(255, 224, 38), (56, 242, 224), (255, 92, 132)]
    letters = ("A", "B", "C")
    names = animal_names or []
    for k in range(3):
        nm = _short_name(names[k], 11) if k < len(names) else f"ANIMAL {k + 1}"
        # Keep C panel badge left-shifted (y=572) so bottom-right duration pill is untouched
        _draw_pill_label(
            d,
            xs[k] + (col_w // 2 - 22 if k == 2 else col_w // 2),
            572,
            f"{letters[k]}: {nm}",
            fill_col=ltr_cols[k],
            text_col=(10, 12, 22),
            outline_col=(255, 255, 255),
            font_size=34,
            max_w=col_w - 52,
            radius=22,
        )
    return canvas


def _render_thumb_wild_lineup(
    photo_paths: list[Path],
    headline: str,
    badge_text: str,
) -> Image.Image:
    """Layout 4: WildCiencias-style 5-Strip Bright Wildlife Lineup + Split Black/Yellow Header."""
    W, H = 1280, 720
    canvas = Image.new("RGBA", (W, H), (14, 18, 30, 255))
    top_h = 104
    panel_h = H - top_h
    n_cols = 5 if len(photo_paths) >= 5 else max(3, min(4, len(photo_paths)))
    div_w = 6
    col_w = (W - div_w * (n_cols - 1)) // n_cols

    for k in range(n_cols):
        px = k * (col_w + div_w)
        pw = (W - px) if k == n_cols - 1 else col_w
        p_src = photo_paths[k % len(photo_paths)]
        p_im = _apply_cinematic_pop(_cover_fit(Image.open(p_src).convert("RGB"), pw, panel_h))
        canvas.paste(p_im.convert("RGBA"), (px, top_h))

    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(H - 190, H):
        a = int(195 * (((y - (H - 190)) / 190.0) ** 1.35))
        vd.line([(0, y), (W, y)], fill=(8, 10, 22, a))
    canvas = Image.alpha_composite(canvas, vig)
    d = ImageDraw.Draw(canvas)

    for k in range(1, n_cols):
        dx = k * (col_w + div_w) - div_w
        d.rectangle([dx, top_h, dx + div_w, H], fill=(255, 255, 255, 255))

    # Split Black + Yellow prestige header banner
    d.rectangle([0, 0, W, top_h], fill=(12, 15, 28, 255))
    d.rectangle([0, top_h - 5, W, top_h], fill=(255, 224, 27, 255))
    left_txt = " ".join((badge_text or "REAL ANIMAL CHALLENGE").upper().split())
    right_txt = " ".join((headline or "99% FAIL!").upper().split())
    r_w, _ = _draw_pill_label(d, W - 210, top_h // 2 - 2, right_txt, fill_col=(255, 224, 27), text_col=(10, 12, 22), outline_col=(255, 224, 27), font_size=40, max_w=390, radius=12)

    avail_left_w = W - r_w - 72
    fs_l = 52
    while fs_l > 24:
        fl = _font("display", fs_l)
        lbb = d.textbbox((0, 0), left_txt, font=fl)
        if (lbb[2] - lbb[0]) <= avail_left_w:
            break
        fs_l -= 3
    fl = _font("display", fs_l)
    lbb = d.textbbox((0, 0), left_txt, font=fl)
    d.text((28 - lbb[0], (top_h - 4) // 2 - (lbb[3] - lbb[1]) // 2 - lbb[1]), left_txt, font=fl, fill=(255, 255, 255, 255))

    # Numbered markers (#1..#4) + Mystery '?' on final strip (positioned at y=555, clear of timestamp!)
    for k in range(n_cols):
        px = k * (col_w + div_w)
        pw = (W - px) if k == n_cols - 1 else col_w
        cx = px + pw // 2
        if k == n_cols - 1:
            _draw_pill_label(d, cx, 556, "#1 ?", fill_col=(255, 224, 27), text_col=(10, 12, 22), outline_col=(255, 58, 92), font_size=40, max_w=pw - 24, radius=18)
        else:
            _draw_pill_label(d, cx, 580, f"#{n_cols - k}", fill_col=(18, 24, 52), text_col=(255, 255, 255), outline_col=(56, 242, 224), font_size=34, max_w=pw - 24, radius=16)

    return canvas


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
) -> Path:
    """1280x720 Bright High-CTR Long Thumbnail Engine (4 distinct layouts + clean <2MB JPEG)."""
    W, H = 1280, 720
    valid_photos = [p for p in (photo_paths or []) if p and Path(p).exists()]
    sub = (subformat or "").strip().lower()

    if len(valid_photos) >= 2:
        if sub == "tier_list":
            canvas = _render_thumb_tier_list(valid_photos, headline, badge_text)
        elif sub == "scale_compare":
            canvas = _render_thumb_scale_compare(valid_photos, headline, badge_text, animal_names, scale_values)
        elif len(valid_photos) >= 4 and (seed % 2 == 1 or pillar == "showdown"):
            canvas = _render_thumb_wild_lineup(valid_photos, headline, badge_text)
        else:
            canvas = _render_thumb_sound_quiz_abc(valid_photos, headline, badge_text, animal_names)
    elif valid_photos:
        canvas = Image.new("RGBA", (W, H), (14, 18, 32, 255))
        p0 = _apply_cinematic_pop(_cover_fit(Image.open(valid_photos[0]).convert("RGB"), W, H - 96))
        canvas.paste(p0.convert("RGBA"), (0, 96))
        canvas = _draw_top_yellow_banner(canvas, badge_text or headline, h_bar=94)
        d = ImageDraw.Draw(canvas)
        _draw_pill_label(d, W // 2, 575, headline or "WATCH TO THE END!", fill_col=(255, 58, 92), text_col=(255, 255, 255), outline_col=(255, 224, 27), font_size=44, max_w=W - 140)
    else:
        canvas = _draw_top_yellow_banner(Image.new("RGBA", (W, H), (18, 26, 58, 255)), headline or "ZOOBEAT STUDIO", h_bar=120)

    canvas.convert("RGB").save(out_path, format="JPEG", quality=92, optimize=True)
    return out_path
