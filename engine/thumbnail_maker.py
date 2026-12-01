"""High-CTR Studio Cover (9:16 1080x1920) & Landscape Thumbnail (16:9 1280x720 < 2MB) Generator.

Uses 100% REAL HD animal photography + ZooBeat Studio 3D mascot badge + huge bold 2-4 word typography
strictly inside YouTube Safe Zones (zero clutter, instant mobile readability!).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from config.settings import ASSETS_DIR, PILLAR_BADGES, VISUAL_THEMES, resolve_font


def _font(role: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(resolve_font(role), size)


def _cover_fit(im: Image.Image, tw: int, th: int) -> Image.Image:
    w, h = im.size
    sc = max(tw / w, th / h)
    nw, nh = int(w * sc), int(h * sc)
    res = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    return res.crop((x0, y0, x0 + tw, y0 + th))


def _load_mascot(size: int = 128) -> Image.Image | None:
    av = ASSETS_DIR / "avatar_800x800.png"
    if not av.exists():
        return None
    im = Image.open(av).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    out = Image.new("RGBA", (size + 12, size + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.ellipse([0, 0, size + 11, size + 11], fill=(16, 22, 62, 240), outline=(56, 242, 224, 255), width=5)
    out.paste(im, (6, 6), mask)
    return out


def _draw_centered_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    cx: int,
    top_y: int,
    max_w: int,
    fill: tuple[int, int, int, int],
    stroke: int = 8,
    line_gap: int = 10,
) -> int:
    words = text.upper().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textbbox((0, 0), cand, font=font)[2] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:2]
    y = top_y
    for line in lines:
        bb = draw.textbbox((0, 0), line, font=font)
        lw, lh = bb[2] - bb[0], bb[3] - bb[1]
        draw.text((cx - lw // 2 + 5, y + 6), line, font=font, fill=(8, 10, 28, 220))
        draw.text((cx - lw // 2, y), line, font=font, fill=fill, stroke_width=stroke, stroke_fill=(12, 16, 46, 255))
        y += lh + line_gap
    return y


def generate_vertical_cover(
    photo_paths: list[Path],
    pillar: str,
    headline: str,
    sub_badge: str,
    out_path: Path,
) -> Path:
    """1080x1920 Vertical Shorts Cover baked into Frame 0..9 for instant feed CTR."""
    W, H = 1080, 1920
    theme = VISUAL_THEMES.get(pillar, VISUAL_THEMES["sound_quiz"])
    canvas = Image.new("RGBA", (W, H), (*theme["bg_top"], 255))

    if photo_paths:
        if pillar == "showdown" and len(photo_paths) >= 2:
            # Split top/bottom VS showdown cover
            p1 = _cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H // 2)
            p2 = _cover_fit(Image.open(photo_paths[1]).convert("RGB"), W, H // 2)
            canvas.paste(p1.convert("RGBA"), (0, 0))
            canvas.paste(p2.convert("RGBA"), (0, H // 2))
            d_vs = ImageDraw.Draw(canvas)
            d_vs.line([(0, H // 2), (W, H // 2)], fill=(255, 214, 38, 255), width=12)
        else:
            p0 = _cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H)
            p0 = ImageEnhance.Color(p0).enhance(1.12)
            canvas = p0.convert("RGBA")

    # Strong top & bottom gradient vignettes for crisp readable typography
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(0, 620):
        a = int(215 * (1.0 - y / 620.0) ** 1.4)
        vd.line([(0, y), (W, y)], fill=(*theme["bg_bot"], a))
    for y in range(H - 640, H):
        a = int(225 * ((y - (H - 640)) / 640.0) ** 1.35)
        vd.line([(0, y), (W, y)], fill=(*theme["bg_bot"], a))
    canvas = Image.alpha_composite(canvas, vig)

    draw = ImageDraw.Draw(canvas)

    # Top Pillar Pill
    f_pill = _font("display", 42)
    pill_txt = (sub_badge or PILLAR_BADGES.get(pillar, "ZOOBEAT")).upper()
    bb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = bb[2] - bb[0], bb[3] - bb[1]
    draw.rounded_rectangle([(W - pw) // 2 - 36, 175, (W + pw) // 2 + 36, 175 + ph + 30], radius=32, fill=(*theme["accent"], 255), outline=(14, 18, 48, 255), width=5)
    draw.text(((W - pw) // 2, 188), pill_txt, font=f_pill, fill=(14, 18, 48, 255))

    # Giant High-CTR Hook Headline (2-4 punchy words)
    f_big = _font("display", 104)
    _draw_centered_wrapped(draw, headline, f_big, W // 2, 275, W - 120, (255, 255, 255, 255), stroke=10)

    # If VS showdown, place big fiery VS badge in center
    if pillar == "showdown":
        f_vs = _font("display", 110)
        draw.ellipse([W // 2 - 110, H // 2 - 110, W // 2 + 110, H // 2 + 110], fill=(255, 64, 96, 255), outline=(255, 214, 38, 255), width=10)
        vbb = draw.textbbox((0, 0), "VS", font=f_vs)
        draw.text((W // 2 - (vbb[2] - vbb[0]) // 2, H // 2 - (vbb[3] - vbb[1]) // 2 - 12), "VS", font=f_vs, fill=(255, 255, 255, 255))

    # Equalizer decoration strip near bottom safe zone + Mascot Badge
    eq_y = 1460
    bars = [42, 84, 128, 66, 114, 146, 92, 58, 124, 88, 134, 72, 108, 52]
    start_x = (W - len(bars) * 44) // 2
    for idx, bh in enumerate(bars):
        col = (*theme["accent2"], 235) if idx % 2 == 0 else (*theme["accent"], 235)
        bx = start_x + idx * 44
        draw.rounded_rectangle([bx, eq_y - bh, bx + 26, eq_y], radius=12, fill=col)

    mascot = _load_mascot(140)
    if mascot:
        canvas.alpha_composite(mascot, (72, 1510))
        f_br = _font("display", 46)
        draw.text((238, 1554), "ZOOBEAT STUDIO", font=f_br, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(12, 16, 46, 255))

    canvas.convert("RGB").save(out_path, format="PNG", optimize=True)
    return out_path


def generate_landscape_thumbnail(
    photo_paths: list[Path],
    pillar: str,
    headline: str,
    badge_text: str,
    out_path: Path,
) -> Path:
    """1280x720 High-CTR YouTube 16:9 Thumbnail (< 2MB JPEG) with 2-photo showcase & bold 3-word punch."""
    W, H = 1280, 720
    theme = VISUAL_THEMES.get(pillar, VISUAL_THEMES["mega_mix"])
    canvas = Image.new("RGBA", (W, H), (*theme["bg_top"], 255))

    if len(photo_paths) >= 2:
        left_im = _cover_fit(Image.open(photo_paths[0]).convert("RGB"), W // 2, H)
        right_im = _cover_fit(Image.open(photo_paths[1]).convert("RGB"), W // 2, H)
        canvas.paste(ImageEnhance.Color(left_im).enhance(1.14).convert("RGBA"), (0, 0))
        canvas.paste(ImageEnhance.Color(right_im).enhance(1.14).convert("RGBA"), (W // 2, 0))
        d_sep = ImageDraw.Draw(canvas)
        d_sep.line([(W // 2, 0), (W // 2, H)], fill=(255, 214, 42, 255), width=10)
    elif photo_paths:
        p0 = _cover_fit(Image.open(photo_paths[0]).convert("RGB"), W, H)
        canvas = ImageEnhance.Color(p0).enhance(1.14).convert("RGBA")

    # Left & Bottom rich contrast shadow for huge legible mobile thumbnail text
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    for y in range(H - 360, H):
        a = int(235 * ((y - (H - 360)) / 360.0) ** 1.3)
        vd.line([(0, y), (W, y)], fill=(10, 14, 42, a))
    for y in range(0, 180):
        a = int(175 * (1.0 - y / 180.0))
        vd.line([(0, y), (W, y)], fill=(10, 14, 42, a))
    canvas = Image.alpha_composite(canvas, vig)

    draw = ImageDraw.Draw(canvas)

    # Top-left bright pill badge (avoids bottom-right YouTube timestamp box!)
    f_badge = _font("display", 38)
    btxt = badge_text.upper()
    bb = draw.textbbox((0, 0), btxt, font=f_badge)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    draw.rounded_rectangle([42, 34, 42 + bw + 52, 34 + bh + 26], radius=28, fill=(*theme["accent"], 255), outline=(12, 16, 46, 255), width=5)
    draw.text((68, 44), btxt, font=f_badge, fill=(12, 16, 46, 255))

    # Mascot badge top-right
    mascot = _load_mascot(118)
    if mascot:
        canvas.alpha_composite(mascot, (W - 165, 26))

    # Huge bottom-center 3-word title (leaves bottom-right corner clear for YT duration pill)
    f_big = _font("display", 94)
    _draw_centered_wrapped(draw, headline, f_big, W // 2 - 40, H - 255, W - 240, (255, 255, 255, 255), stroke=10, line_gap=6)

    # Save crisp < 2MB JPEG
    rgb = canvas.convert("RGB")
    rgb.save(out_path, format="JPEG", quality=92, optimize=True)
    return out_path
