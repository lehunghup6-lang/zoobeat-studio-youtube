"""High-CTR Shock & Minimalist Thumbnail Engine v2 (16:9 1280x720 + 9:16 Baked Shorts Cover).

Design Philosophy (Modern Viral Cinema — ZERO clunky boxes!):
  - Full-bleed high-impact real HD animal photography with cinematic contrast & vibrancy boost
  - Shock visual contrast: Mystery Dark Silhouette + GIANT Glowing Neon '?' vs Razor-Sharp Real Animal Close-Up (or Split VS Lightning)
  - GIANT 2-3 Word Two-Tone Floating Typography (128-156px) with soft 3D shadow — instantly readable even at tiny mobile size!
  - Zero boxes around text, zero clutter, bottom-right duration corner always kept clear on 16:9.
"""
from __future__ import annotations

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
    im = ImageEnhance.Contrast(im).enhance(1.16)
    im = ImageEnhance.Color(im).enhance(1.22)
    im = ImageEnhance.Sharpness(im).enhance(1.18)
    return im


def _add_soft_vignette(canvas: Image.Image, top_h: int, bot_h: int, top_alpha: int = 190, bot_alpha: int = 235) -> Image.Image:
    w, h = canvas.size
    vig = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(top_h):
        a = int(top_alpha * ((1.0 - y / max(1, top_h)) ** 1.55))
        vd.line([(0, y), (w, y)], fill=(6, 9, 24, a))
    for y in range(h - bot_h, h):
        a = int(bot_alpha * (((y - (h - bot_h)) / max(1, bot_h)) ** 1.45))
        vd.line([(0, y), (w, y)], fill=(6, 9, 24, a))
    return Image.alpha_composite(canvas, vig)


def _draw_giant_floating_text(
    canvas: Image.Image,
    lines: list[tuple[str, tuple[int, int, int]]],
    cx: int,
    top_y: int,
    font_size: int,
    max_w: int,
    line_gap: int = 4,
) -> Image.Image:
    """Draw ultra-clean GIANT floating typography with blurred 3D drop shadow (NO BOXES!)."""
    w, h = canvas.size
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)

    # Auto-fit font size so text NEVER overflows max_w
    fs = font_size
    while fs > 52:
        f = _font("display", fs)
        widest = max(sd.textbbox((0, 0), txt, font=f)[2] for txt, _ in lines)
        if widest <= max_w:
            break
        fs -= 6
    f = _font("display", fs)

    # 1. Soft blurred deep shadow pass
    y = top_y
    positions: list[tuple[int, int, str, tuple[int, int, int]]] = []
    for txt, col in lines:
        bb = sd.textbbox((0, 0), txt, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        lx = cx - tw // 2
        sd.text((lx + 6, y + 10), txt, font=f, fill=(4, 6, 18, 245), stroke_width=14, stroke_fill=(4, 6, 18, 245))
        positions.append((lx, y, txt, col))
        y += th + line_gap

    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=9))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    # 2. Crisp razor-sharp foreground text pass
    draw = ImageDraw.Draw(canvas)
    for lx, ly, txt, col in positions:
        draw.text((lx, ly), txt, font=f, fill=(*col, 255), stroke_width=8, stroke_fill=(8, 12, 32, 255))
    return canvas


def _split_shock_lines(headline: str) -> list[tuple[str, tuple[int, int, int]]]:
    """Turn 2-4 shock words into a punchy 2-line two-tone (White + Electric Yellow) stack."""
    words = [w for w in headline.upper().split() if w][:4]
    if len(words) <= 2:
        return [(" ".join(words), (255, 222, 42))]
    mid = 1 if len(words) == 3 and len(words[0]) >= 5 else len(words) // 2
    l1 = " ".join(words[:mid])
    l2 = " ".join(words[mid:])
    return [(l1, (255, 255, 255)), (l2, (255, 222, 42))]


def _load_mascot_clean(size: int = 110) -> Image.Image | None:
    av = ASSETS_DIR / "avatar_800x800.png"
    if not av.exists():
        return None
    im = Image.open(av).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    out = Image.new("RGBA", (size + 8, size + 8), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse([0, 0, size + 7, size + 7], outline=(56, 242, 224, 240), width=4)
    out.paste(im, (4, 4), mask)
    return out


def generate_vertical_cover(
    photo_paths: list[Path],
    pillar: str,
    headline: str,
    sub_badge: str,
    out_path: Path,
) -> Path:
    """1080x1920 Ultra-Shock Full-Bleed Baked Shorts Cover (Frame 0..9) — Minimalist, Giant Text, Zero Boxes!"""
    W, H = 1080, 1920
    theme = VISUAL_THEMES.get(pillar, VISUAL_THEMES["sound_quiz"])
    canvas = Image.new("RGBA", (W, H), (*theme["bg_bot"], 255))

    if photo_paths:
        if pillar == "showdown" and len(photo_paths) >= 2:
            p1 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H // 2))
            p2 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[1]).convert("RGB"), W, H // 2))
            canvas.paste(p1.convert("RGBA"), (0, 0))
            canvas.paste(p2.convert("RGBA"), (0, H // 2))
            # Glowing divider beam
            beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            bd = ImageDraw.Draw(beam)
            bd.line([(0, H // 2), (W, H // 2)], fill=(255, 222, 42, 230), width=18)
            beam = beam.filter(ImageFilter.GaussianBlur(radius=8))
            canvas = Image.alpha_composite(canvas, beam)
            ImageDraw.Draw(canvas).line([(0, H // 2), (W, H // 2)], fill=(255, 255, 255, 255), width=6)
        elif pillar == "sound_quiz":
            # Dramatic half-mystery silhouette (top/left shadow) + razor-sharp animal!
            p0 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H))
            canvas = p0.convert("RGBA")
        else:
            p0 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H))
            canvas = p0.convert("RGBA")

    canvas = _add_soft_vignette(canvas, top_h=680, bot_h=660, top_alpha=215, bot_alpha=230)

    # Giant glowing neon "?" on Sound Quiz cover for instant curiosity shock!
    if pillar == "sound_quiz":
        q_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        qd = ImageDraw.Draw(q_layer)
        f_q = _font("display", 320)
        qbb = qd.textbbox((0, 0), "?", font=f_q)
        qx = (W - (qbb[2] - qbb[0])) // 2
        qy = 740
        qd.text((qx, qy), "?", font=f_q, fill=(255, 222, 42, 220))
        glow_q = q_layer.filter(ImageFilter.GaussianBlur(radius=22))
        canvas = Image.alpha_composite(canvas, glow_q)
        ImageDraw.Draw(canvas).text((qx, qy), "?", font=f_q, fill=(255, 232, 72, 245), stroke_width=10, stroke_fill=(12, 16, 42, 255))

    # Fiery minimalist VS badge (no thick clunky outline)
    if pillar == "showdown":
        glow_vs = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow_vs).ellipse([W // 2 - 135, H // 2 - 135, W // 2 + 135, H // 2 + 135], fill=(255, 48, 86, 200))
        canvas = Image.alpha_composite(canvas, glow_vs.filter(ImageFilter.GaussianBlur(radius=20)))
        d = ImageDraw.Draw(canvas)
        d.ellipse([W // 2 - 96, H // 2 - 96, W // 2 + 96, H // 2 + 96], fill=(255, 42, 82, 255))
        f_vs = _font("display", 104)
        vbb = d.textbbox((0, 0), "VS", font=f_vs)
        d.text((W // 2 - (vbb[2] - vbb[0]) // 2, H // 2 - (vbb[3] - vbb[1]) // 2 - 12), "VS", font=f_vs, fill=(255, 255, 255, 255))

    # Ultra-minimal subtle cyan accent tag at top (floating text, NO heavy box!)
    if sub_badge:
        f_tag = _font("display", 40)
        t_up = sub_badge.upper()
        tbb = ImageDraw.Draw(canvas).textbbox((0, 0), t_up, font=f_tag)
        ImageDraw.Draw(canvas).text(
            ((W - (tbb[2] - tbb[0])) // 2, 175),
            t_up,
            font=f_tag,
            fill=(*theme["accent2"], 255),
            stroke_width=5,
            stroke_fill=(8, 12, 32, 255),
        )

    # GIANT SHOCK FLOATING HEADLINE (136px, two-tone White + Electric Yellow, NO BOXES!)
    lines = _split_shock_lines(headline)
    canvas = _draw_giant_floating_text(canvas, lines, W // 2, 245, font_size=136, max_w=W - 96, line_gap=8)

    # Subtle mascot signature bottom-left (inside safe zone above Shorts title bar)
    mascot = _load_mascot_clean(108)
    if mascot:
        canvas.alpha_composite(mascot, (64, 1525))

    canvas.convert("RGB").save(out_path, format="PNG", optimize=True)
    return out_path


def generate_landscape_thumbnail(
    photo_paths: list[Path],
    pillar: str,
    headline: str,
    badge_text: str,
    out_path: Path,
) -> Path:
    """1280x720 High-CTR Shock YouTube Thumbnail (< 2MB):
       Left = Dramatic Mystery Silhouette + Giant Glowing '?' (or Rival #1)
       Right = Razor-Sharp Real Animal Close-Up (vibrant color pop)
       Bottom-Center = GIANT 142px Two-Tone Shock Words (ZERO BOXES!).
    """
    W, H = 1280, 720
    canvas = Image.new("RGBA", (W, H), (8, 12, 32, 255))

    if len(photo_paths) >= 2:
        # Left side: Dark mysterious high-contrast animal silhouette + Neon '?' for irresistible curiosity click!
        p_left = _cover_fit(Image.open(photo_paths[0]).convert("RGB"), W // 2, H)
        p_left_dark = ImageEnhance.Brightness(p_left.filter(ImageFilter.GaussianBlur(radius=6))).enhance(0.24)
        p_left_dark = ImageEnhance.Color(p_left_dark).enhance(1.5)

        # Right side: Ultra-sharp vibrant REAL animal hero!
        p_right = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[1]).convert("RGB"), W // 2, H))

        canvas.paste(p_left_dark.convert("RGBA"), (0, 0))
        canvas.paste(p_right.convert("RGBA"), (W // 2, 0))

        # Electric cyan-gold vertical energy split glow
        beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(beam).line([(W // 2, 0), (W // 2, H)], fill=(56, 242, 224, 235), width=22)
        canvas = Image.alpha_composite(canvas, beam.filter(ImageFilter.GaussianBlur(radius=12)))
        ImageDraw.Draw(canvas).line([(W // 2, 0), (W // 2, H)], fill=(255, 255, 255, 255), width=5)

        # Giant Neon "?" centered on left dark mystery panel
        ql = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        f_q = _font("display", 340)
        qbb = ImageDraw.Draw(ql).textbbox((0, 0), "?", font=f_q)
        qx = (W // 2 - (qbb[2] - qbb[0])) // 2
        qy = 48
        ImageDraw.Draw(ql).text((qx, qy), "?", font=f_q, fill=(255, 218, 42, 235))
        canvas = Image.alpha_composite(canvas, ql.filter(ImageFilter.GaussianBlur(radius=24)))
        ImageDraw.Draw(canvas).text((qx, qy), "?", font=f_q, fill=(255, 228, 58, 255), stroke_width=10, stroke_fill=(8, 12, 32, 255))
    elif photo_paths:
        p0 = _apply_cinematic_pop(_cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H))
        canvas = p0.convert("RGBA")

    # Smooth bottom shadow so GIANT floating words pop dramatically without ANY box!
    canvas = _add_soft_vignette(canvas, top_h=120, bot_h=340, top_alpha=110, bot_alpha=240)

    # Subtle mascot icon top-right
    mascot = _load_mascot_clean(96)
    if mascot:
        canvas.alpha_composite(mascot, (W - 134, 24))

    # GIANT SHOCK FLOATING TEXT (2-3 words max, 138px, shifted slightly left to leave bottom-right YT timestamp clear!)
    lines = _split_shock_lines(headline)
    top_y = H - 295 if len(lines) == 2 else H - 205
    canvas = _draw_giant_floating_text(canvas, lines, cx=W // 2 - 48, top_y=top_y, font_size=138, max_w=W - 220, line_gap=2)

    canvas.convert("RGB").save(out_path, format="JPEG", quality=92, optimize=True)
    return out_path
