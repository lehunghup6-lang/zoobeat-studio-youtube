"""Build YouTube-certified Brand Assets for ZooBeat Studio:
  - assets/avatar_800x800.png     (800x800 crisp PNG)
  - assets/banner_2560x1440.png   (2560x1440 YouTube TV/Desktop/Mobile Safe-Area certified)
  - assets/watermark_150x150.png  (150x150 transparent PNG badge)
"""
from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ASSETS_DIR = Path(__file__).resolve().parent
FONTS_DIR = ASSETS_DIR / "fonts"

AVATAR_SRC = Path(r"C:\Users\HungNhan\.gemini\antigravity\brain\2102b4e7-c049-417b-90f4-6ffd1c2f96d5\avatar_raw_fullbleed_1796117678428.jpg")
BANNER_SRC = Path(r"C:\Users\HungNhan\.gemini\antigravity\brain\2102b4e7-c049-417b-90f4-6ffd1c2f96d5\banner_bg_raw_v2_1796117673084.jpg")


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    p = FONTS_DIR / name
    if p.exists():
        return ImageFont.truetype(str(p), size)
    return ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", size)


def build_avatar() -> Path:
    im = Image.open(AVATAR_SRC).convert("RGB")
    # Center square crop and crisp resize to 800x800
    w, h = im.size
    side = min(w, h)
    im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
    im = im.resize((800, 800), Image.Resampling.LANCZOS)
    im = ImageEnhance.Sharpness(im).enhance(1.12)
    im = ImageEnhance.Color(im).enhance(1.06)
    out = ASSETS_DIR / "avatar_800x800.png"
    im.save(out, format="PNG", optimize=True)
    return out


def build_banner() -> Path:
    # YouTube Banner Spec: 2560x1440 full TV, Desktop strip 2560x423 (Y=508..932), Mobile safe box 1546x423 (X=507..2053, Y=508..932)
    W, H = 2560, 1440
    raw = Image.open(BANNER_SRC).convert("RGB")
    rw, rh = raw.size

    # Base full-bleed ambient blurred backdrop for top/bottom TV bands
    bg = raw.resize((W, H), Image.Resampling.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=18))
    bg = ImageEnhance.Brightness(bg).enhance(0.68)

    # Place crisp full artwork centered vertically so the characters sit nicely inside Y=430..1020
    # Crop the bottom 82% of raw (where the characters live) and fit cleanly into a band of height ~820px centered at Y=720
    crop_top = int(rh * 0.16)
    crop_bot = int(rh * 0.96)
    mid_strip = raw.crop((0, crop_top, rw, crop_bot))
    target_w = W
    target_h = int(target_w * mid_strip.height / mid_strip.width)
    mid_resized = mid_strip.resize((target_w, target_h), Image.Resampling.LANCZOS)
    mid_resized = ImageEnhance.Contrast(mid_resized).enhance(1.06)
    mid_resized = ImageEnhance.Sharpness(mid_resized).enhance(1.10)

    # Soft vertical edge mask so mid_resized blends seamlessly into TV background
    mask = Image.new("L", (target_w, target_h), 255)
    md = ImageDraw.Draw(mask)
    fade = 110
    for i in range(fade):
        alpha = int(255 * (i / fade))
        md.line([(0, i), (target_w, i)], fill=alpha)
        md.line([(0, target_h - 1 - i), (target_w, target_h - 1 - i)], fill=alpha)

    paste_y = (H - target_h) // 2 + 12
    canvas = bg.convert("RGBA")
    canvas.paste(mid_resized.convert("RGBA"), (0, paste_y), mask)

    # Subtle radial dark glow right behind central typography for maximum pop on Mobile & Desktop
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    gd.ellipse([820, 505, 1740, 935], fill=(10, 14, 48, 195))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=38))
    canvas = Image.alpha_composite(canvas, glow_layer)

    draw = ImageDraw.Draw(canvas)

    # Main Title strictly centered in clean open space between Toucan (x~840) and Orange Cat (x~1740)
    f_main = _font("Fredoka-Bold.ttf", 92)
    f_sub = _font("Nunito-ExtraBold.ttf", 28)
    f_badge = _font("Nunito-ExtraBold.ttf", 24)

    # Top mini badge pill inside safe zone
    badge_txt = "DAILY ANIMAL BEATS  •  QUIZZES  •  FUN"
    bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
    bw, bh_t = bb[2] - bb[0], bb[3] - bb[1]
    px, py = 26, 10
    bx1, by1 = (W - bw) // 2 - px, 568
    bx2, by2 = (W + bw) // 2 + px, by1 + bh_t + py * 2
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=22, fill=(20, 30, 86, 225), outline=(56, 242, 224, 235), width=3)
    draw.text(((W - bw) // 2, by1 + py - 2), badge_txt, font=f_badge, fill=(56, 242, 224, 255))

    # Two-tone bold headline cleanly centered with generous breathing room
    parts = [
        ("ZOO", (255, 214, 42, 255)),
        ("BEAT", (56, 242, 224, 255)),
        (" STUDIO", (255, 255, 255, 255)),
    ]
    total_w = sum(draw.textbbox((0, 0), t, font=f_main)[2] - draw.textbbox((0, 0), t, font=f_main)[0] for t, _ in parts)
    cur_x = (W - total_w) // 2
    title_y = 650
    for txt, col in parts:
        draw.text((cur_x + 4, title_y + 6), txt, font=f_main, fill=(8, 10, 32, 225))
        draw.text((cur_x, title_y), txt, font=f_main, fill=col, stroke_width=4, stroke_fill=(12, 16, 48, 255))
        tb = draw.textbbox((0, 0), txt, font=f_main)
        cur_x += tb[2] - tb[0]

    # Tagline pill below title (clean contrast, stays well inside X=860..1700)
    tag_txt = "Animal Sound Challenges  •  Rhythm Remixes  •  Wild Showdowns"
    tb2 = draw.textbbox((0, 0), tag_txt, font=f_sub)
    tw2, th2 = tb2[2] - tb2[0], tb2[3] - tb2[1]
    tpx, tpy = 24, 10
    tx1, ty1 = (W - tw2) // 2 - tpx, 792
    tx2, ty2 = (W + tw2) // 2 + tpx, ty1 + th2 + tpy * 2
    draw.rounded_rectangle([tx1, ty1, tx2, ty2], radius=20, fill=(12, 18, 56, 200), outline=(255, 214, 42, 150), width=2)
    draw.text(((W - tw2) // 2, ty1 + tpy - 2), tag_txt, font=f_sub, fill=(248, 251, 255, 255))

    # Save crisp PNG (check size < 6MB; if >5.5MB save optimized)
    out = ASSETS_DIR / "banner_2560x1440.png"
    rgb_out = canvas.convert("RGB")
    rgb_out.save(out, format="PNG", optimize=True)
    if out.stat().st_size > 5_500_000:
        # High-quality JPEG fallback if PNG exceeds YouTube 6MB cap
        out_jpg = ASSETS_DIR / "banner_2560x1440.jpg"
        rgb_out.save(out_jpg, format="JPEG", quality=94, optimize=True)
    return out


def build_watermark() -> Path:
    # 150x150 transparent circular mascot badge with neon ring + crisp SUBSCRIBE pill
    S = 150
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    av = Image.open(AVATAR_SRC).convert("RGBA").resize((126, 126), Image.Resampling.LANCZOS)

    # Circular mask for avatar
    mask = Image.new("L", (126, 126), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 125, 125], fill=255)

    draw = ImageDraw.Draw(canvas)
    # Outer neon cyan-gold ring
    draw.ellipse([6, 4, 144, 142], fill=(16, 22, 62, 235), outline=(56, 242, 224, 255), width=5)
    canvas.paste(av, (12, 10), mask)

    # Bottom crisp SUBSCRIBE pill
    f_sub = _font("Fredoka-Bold.ttf", 20)
    draw.rounded_rectangle([14, 112, 136, 144], radius=14, fill=(255, 58, 92, 245), outline=(255, 255, 255, 255), width=2)
    txt = "SUBSCRIBE"
    bb = draw.textbbox((0, 0), txt, font=f_sub)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    draw.text(((S - tw) // 2, 112 + (32 - th) // 2 - 2), txt, font=f_sub, fill=(255, 255, 255, 255))

    out = ASSETS_DIR / "watermark_150x150.png"
    canvas.save(out, format="PNG", optimize=True)
    return out


if __name__ == "__main__":
    a = build_avatar()
    b = build_banner()
    w = build_watermark()
    for p in (a, b, w):
        print(f"OK: {p} ({p.stat().st_size / 1024:.1f} KB)")
    jpg = ASSETS_DIR / "banner_2560x1440.jpg"
    if jpg.exists():
        print(f"OK (YouTube <6MB JPG): {jpg} ({jpg.stat().st_size / 1024:.1f} KB)")
