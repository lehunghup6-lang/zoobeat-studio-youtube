"""Documentary 16:9 Broadcast UI Renderer for ZooBeat Studio Long-Form Episodes (1920x1080).

Design principles (Netflix / BBC / NatGeo Documentary Broadcast):
  - Clean documentary typography (`Anton`, `BarlowCondensed-ExtraBold`, `BeVietnamPro-ExtraBold/Bold`, `JetBrainsMono-Bold`).
  - Frosted dark-glass HUD panels (`rgba(10, 14, 24, 206)`) with subtle 1.5px rim & 6px accent stripe — zero cartoonish bubble outlines!
  - Pre-bakes static scene HUD patches (with soft Gaussian drop shadows) ONCE per scene so 30fps @ 1080p stays fast.
  - Strictly enforces Safe-Zone vertical lanes:
      * Y = 0..5      : Slim 5px single-accent progress hairline
      * Y = 26..76    : Top-left badge pill, optional top-center alert pill, top-right phase pill
      * Y = 92..912   : Mode-specific HUD strictly above Y = 912
      * Y = 934..1034 : Documentary Subtitle Dock (BeVietnamPro-Bold 36px, pure white, clear of YT player controls)
"""
from __future__ import annotations

import functools
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from config.settings import PILLAR_BADGES, resolve_font


@functools.lru_cache(maxsize=96)
def _doc_font(role: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(resolve_font(role), size)


def _fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    role: str,
    max_w: int,
    max_sz: int,
    min_sz: int = 16,
) -> tuple[ImageFont.FreeTypeFont, tuple[int, int, int, int]]:
    clean = " ".join((text or "").split())
    for sz in range(max_sz, min_sz - 1, -2):
        f = _doc_font(role, sz)
        bb = draw.textbbox((0, 0), clean, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f, bb
    f = _doc_font(role, min_sz)
    return f, draw.textbbox((0, 0), clean, font=f)


def _wrap_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_w: int,
    max_lines: int = 2,
) -> list[str]:
    words = [w for w in (text or "").strip().split() if w]
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                # Merge remaining onto final line candidate cleanly
                continue
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        tail = " ".join(lines[max_lines - 1 :])
        lines = lines[: max_lines - 1] + [tail]
    return lines[:max_lines]


def _make_glass_card(
    w: int,
    h: int,
    *,
    radius: int = 14,
    fill_rgba: tuple[int, int, int, int] = (10, 14, 24, 208),
    border_rgba: tuple[int, int, int, int] = (255, 255, 255, 48),
    left_stripe: tuple[int, int, int] | None = None,
    right_stripe: tuple[int, int, int] | None = None,
    top_stripe: tuple[int, int, int] | None = None,
    stripe_px: int = 6,
    shadow_pad: int = 16,
) -> tuple[Image.Image, int, int]:
    """Create a sleek frosted dark-glass panel with clipped accent stripe and soft drop shadow.

    Returns `(rgba_canvas, inner_x0, inner_y0)` where `(inner_x0, inner_y0)` is `(shadow_pad, shadow_pad)`.
    """
    cw, ch = w + shadow_pad * 2, h + shadow_pad * 2
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [shadow_pad, shadow_pad + 6, shadow_pad + w - 1, shadow_pad + h + 5],
        radius=radius,
        fill=(2, 4, 10, 165),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=10))
    out = Image.alpha_composite(out, sh)

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)

    panel = Image.new("RGBA", (w, h), fill_rgba)
    pd = ImageDraw.Draw(panel)
    if left_stripe is not None:
        pd.rectangle([0, 0, stripe_px, h], fill=(*left_stripe, 255))
    if right_stripe is not None:
        pd.rectangle([w - stripe_px, 0, w, h], fill=(*right_stripe, 255))
    if top_stripe is not None:
        pd.rectangle([0, 0, w, stripe_px], fill=(*top_stripe, 255))

    arr_p = np.asarray(panel).copy()
    arr_p[:, :, 3] = np.minimum(arr_p[:, :, 3], np.asarray(mask))
    panel = Image.fromarray(arr_p, mode="RGBA")

    pd2 = ImageDraw.Draw(panel)
    pd2.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, outline=border_rgba, width=2)

    out.alpha_composite(panel, (shadow_pad, shadow_pad))
    return out, shadow_pad, shadow_pad


def _make_rect_choice_photo(photo_path: Path, pw: int = 406, ph: int = 262) -> Image.Image:
    raw = Image.open(photo_path).convert("RGB")
    raw = ImageEnhance.Contrast(raw).enhance(1.10)
    raw = ImageEnhance.Color(raw).enhance(1.12)
    raw = ImageEnhance.Sharpness(raw).enhance(1.10)
    fitted = ImageOps.fit(raw, (pw, ph), method=Image.Resampling.LANCZOS, centering=(0.5, 0.36)).convert("RGBA")
    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=10, fill=255)
    fitted.putalpha(mask)
    return fitted


def _draw_shadow_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, ...],
    shadow_alpha: int = 200,
) -> None:
    x, y = xy
    if len(fill) == 4 or getattr(draw, "mode", "RGB") == "RGBA":
        draw.text((x + 1, y + 2), text, font=font, fill=(4, 6, 12, shadow_alpha))
        draw.text((x, y), text, font=font, fill=fill if len(fill) == 4 else (*fill, 255))
    else:
        draw.text((x + 2, y + 3), text, font=font, fill=(4, 6, 12))
        draw.text((x, y), text, font=font, fill=fill[:3])


class LongBroadcastRenderer:
    """Renders 16:9 Netflix/NatGeo documentary HUD overlays with per-scene caching for high 30fps throughput."""

    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self.W = width
        self.H = height
        self._rect_photo_cache: dict[str, Image.Image] = {}
        self._scene_cache_idx: int = -1
        self._static_patches: list[tuple[int, int, Image.Image]] = []

    def _get_choice_photo(self, photo_path: str) -> Image.Image | None:
        if not photo_path or not Path(photo_path).exists():
            return None
        if photo_path not in self._rect_photo_cache:
            self._rect_photo_cache[photo_path] = _make_rect_choice_photo(Path(photo_path), 406, 262)
        return self._rect_photo_cache[photo_path]

    def _build_top_pill(self, text: str, accent: tuple[int, int, int], align_right: bool = False) -> Image.Image:
        clean = " ".join((text or "").upper().split())[:34]
        dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        f, bb = _fit_text(dummy, clean, "mono", 480, 19, 14)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        w = max(120, tw + 40)
        h = 44
        card, ix, iy = _make_glass_card(
            w,
            h,
            radius=10,
            fill_rgba=(10, 14, 24, 206),
            border_rgba=(255, 255, 255, 52),
            left_stripe=None if align_right else accent,
            right_stripe=accent if align_right else None,
            stripe_px=5,
            shadow_pad=10,
        )
        cd = ImageDraw.Draw(card)
        tx = ix + (16 if not align_right else 18) - bb[0]
        ty = iy + (h - th) // 2 - bb[1]
        _draw_shadow_text(cd, (tx, ty), clean, f, (248, 250, 252, 248))
        return card

    def _build_subtitle_patch(self, caption_text: str) -> tuple[int, int, Image.Image] | None:
        clean = " ".join((caption_text or "").strip().split())
        if not clean:
            return None
        dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        max_w = 1520
        f = _doc_font("ui_bold", 36)
        lines = _wrap_lines(dummy, clean, f, max_w, max_lines=2)
        if len(lines) == 2:
            f = _doc_font("ui_bold", 33)
            lines = _wrap_lines(dummy, clean, f, max_w, max_lines=2)

        line_bbs = [dummy.textbbox((0, 0), ln, font=f) for ln in lines]
        max_lw = max((bb[2] - bb[0]) for bb in line_bbs)
        line_h = max((bb[3] - bb[1]) for bb in line_bbs)
        gap = 8
        tot_th = line_h * len(lines) + gap * max(0, len(lines) - 1)
        pad_x, pad_y = 28, 12
        cw = min(1620, max_lw + pad_x * 2)
        ch = tot_th + pad_y * 2

        card, ix, iy = _make_glass_card(
            cw,
            ch,
            radius=12,
            fill_rgba=(8, 11, 20, 198),
            border_rgba=(255, 255, 255, 42),
            shadow_pad=12,
        )
        cd = ImageDraw.Draw(card)
        cur_y = iy + pad_y
        for ln, bb in zip(lines, line_bbs):
            lw = bb[2] - bb[0]
            tx = ix + (cw - lw) // 2 - bb[0]
            ty = cur_y - bb[1]
            _draw_shadow_text(cd, (tx, ty), ln, f, (255, 255, 255, 255))
            cur_y += line_h + gap

        px = (self.W - card.width) // 2
        # Anchor strictly in Y in [928..1034] — clear of Y=912 HUD floor and Y>=1034 YT player bar!
        py = min(1036 - (card.height - 12), max(926 - 12, 976 - card.height // 2))
        return (px, py, card)

    def _prepare_showdown_patches(self, sc: dict[str, Any], theme: dict[str, Any]) -> list[tuple[int, int, Image.Image]]:
        patches: list[tuple[int, int, Image.Image]] = []
        na = str(sc.get("name_a", "ANIMAL A")).upper()
        nb = str(sc.get("name_b", "ANIMAL B")).upper()
        c_a = (56, 189, 248)  # Cyan
        c_b = (244, 63, 94)   # Crimson

        # Top-Left Fighter Name Plate (X=56, Y=96)
        dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        fa, bba = _fit_text(dummy, na, "barlow", 520, 52, 32)
        w_a = max(240, (bba[2] - bba[0]) + 54)
        h_p = 76
        card_a, ixa, iya = _make_glass_card(
            w_a, h_p, radius=12, fill_rgba=(10, 14, 24, 210), border_rgba=(*c_a, 140), left_stripe=c_a, stripe_px=7, shadow_pad=14
        )
        _draw_shadow_text(ImageDraw.Draw(card_a), (ixa + 26 - bba[0], iya + (h_p - (bba[3] - bba[1])) // 2 - bba[1]), na, fa, (255, 255, 255, 255))
        patches.append((56 - 14, 96 - 14, card_a))

        # Top-Right Fighter Name Plate (X_right=1864, Y=96)
        fb, bbb = _fit_text(dummy, nb, "barlow", 520, 52, 32)
        w_b = max(240, (bbb[2] - bbb[0]) + 54)
        card_b, ixb, iyb = _make_glass_card(
            w_b, h_p, radius=12, fill_rgba=(10, 14, 24, 210), border_rgba=(*c_b, 140), right_stripe=c_b, stripe_px=7, shadow_pad=14
        )
        _draw_shadow_text(ImageDraw.Draw(card_b), (ixb + w_b - 26 - (bbb[2] - bbb[0]) - bbb[0], iyb + (h_p - (bbb[3] - bbb[1])) // 2 - bbb[1]), nb, fb, (255, 255, 255, 255))
        patches.append((1864 - w_b - 14, 96 - 14, card_b))

        # Unified Frosted Comparison HUD Card (X=250..1670, Y=598..892)
        hud_w, hud_h = 1420, 294
        hud_x, hud_y = 250, 598
        card_h, ixh, iyh = _make_glass_card(
            hud_w, hud_h, radius=16, fill_rgba=(10, 14, 24, 216), border_rgba=(148, 163, 184, 95), top_stripe=(250, 204, 21), stripe_px=4, shadow_pad=16
        )
        hd = ImageDraw.Draw(card_h)
        bait_txt = str(sc.get("bait_banner") or "HEAD-TO-HEAD WILDLIFE STATS").upper()
        f_hdr, hbb = _fit_text(hd, bait_txt, "mono", 1200, 20, 14)
        _draw_shadow_text(hd, (ixh + (hud_w - (hbb[2] - hbb[0])) // 2 - hbb[0], iyh + 20 - hbb[1]), bait_txt, f_hdr, (250, 204, 21, 255))
        hd.line([(ixh + 36, iyh + 62), (ixh + hud_w - 36, iyh + 62)], fill=(255, 255, 255, 34), width=2)

        stats_rows = sc.get("stats_compare") or []
        row_rel_ys = (84, 152, 220)
        for row, ry in zip(stats_rows[:3], row_rel_ys):
            s_lbl = str(row[0]).upper()
            ta = str(row[3] if len(row) >= 5 else row[1]).upper()
            tb = str(row[4] if len(row) >= 5 else row[2]).upper()

            # Center metric label (strictly inside X=845..1075 relative to screen -> 595..825 inside card)
            f_ml, mbb = _fit_text(hd, s_lbl, "mono", 220, 19, 14)
            _draw_shadow_text(hd, (ixh + (hud_w - (mbb[2] - mbb[0])) // 2 - mbb[0], iyh + ry + 10 - mbb[1]), s_lbl, f_ml, (226, 232, 240, 248))

            # Left value inside [36..250] of card
            f_va, vabb = _fit_text(hd, ta, "barlow", 215, 33, 22)
            _draw_shadow_text(hd, (ixh + 36 - vabb[0], iyh + ry + 2 - vabb[1]), ta, f_va, (56, 189, 248, 255))

            # Right value right-aligned at [hud_w - 36]
            f_vb, vbbb = _fit_text(hd, tb, "barlow", 215, 33, 22)
            _draw_shadow_text(hd, (ixh + hud_w - 36 - (vbbb[2] - vbbb[0]) - vbbb[0], iyh + ry + 2 - vbbb[1]), tb, f_vb, (253, 164, 175, 255))

            # Empty bar tracks (Center-outward symmetric: left 270..580, right 840..1150)
            hd.rounded_rectangle([ixh + 270, iyh + ry + 10, ixh + 580, iyh + ry + 32], radius=8, fill=(28, 36, 56, 245))
            hd.rounded_rectangle([ixh + 840, iyh + ry + 10, ixh + 1150, iyh + ry + 32], radius=8, fill=(28, 36, 56, 245))

        patches.append((hud_x - 16, hud_y - 16, card_h))
        return patches

    def _prepare_scale_patches(self, sc: dict[str, Any], theme: dict[str, Any]) -> list[tuple[int, int, Image.Image]]:
        patches: list[tuple[int, int, Image.Image]] = []
        val_txt = str(sc.get("scale_value_label", "")).strip().upper()
        an_txt = str(sc.get("animal_name", "")).strip().upper()
        ratio_txt = str(sc.get("scale_ratio_label", "")).strip().upper()
        human_txt = str(sc.get("scale_human_label", "")).strip().upper()
        accent = (244, 63, 94) if float(sc.get("scale_fill_frac", 0.5)) >= 0.85 else (250, 204, 21)

        # Top-Left Metric Card (X=56, Y=100, W=560)
        mw, mh = 560, 236
        card_m, ix, iy = _make_glass_card(
            mw, mh, radius=16, fill_rgba=(10, 14, 24, 212), border_rgba=(*accent, 145), left_stripe=accent, stripe_px=7, shadow_pad=16
        )
        md = ImageDraw.Draw(card_m)
        if val_txt:
            fv, vbb = _fit_text(md, val_txt, "anton", mw - 56, 78, 42)
            _draw_shadow_text(md, (ix + 26 - vbb[0], iy + 22 - vbb[1]), val_txt, fv, (255, 255, 255, 255))
        if an_txt:
            fa, abb = _fit_text(md, an_txt, "barlow", mw - 56, 42, 26)
            _draw_shadow_text(md, (ix + 26 - abb[0], iy + 114 - abb[1]), an_txt, fa, (226, 232, 240, 248))
        if ratio_txt:
            fr, rbb = _fit_text(md, ratio_txt, "mono", mw - 80, 20, 15)
            pw = (rbb[2] - rbb[0]) + 28
            md.rounded_rectangle([ix + 26, iy + 174, ix + 26 + pw, iy + 210], radius=8, fill=(*accent, 235))
            fg = (10, 14, 24, 255) if sum(accent) > 400 else (255, 255, 255, 255)
            md.text((ix + 40 - rbb[0], iy + 192 - (rbb[3] - rbb[1]) // 2 - rbb[1]), ratio_txt, font=fr, fill=fg)
        patches.append((56 - 16, 100 - 16, card_m))

        # Bottom Progression Meter Shell (X=160..1760, Y=720..892)
        bw, bh = 1600, 172
        card_b, ixb, iyb = _make_glass_card(
            bw, bh, radius=16, fill_rgba=(10, 14, 24, 214), border_rgba=(255, 255, 255, 58), shadow_pad=16
        )
        bd = ImageDraw.Draw(card_b)
        fh, hbb = _fit_text(bd, human_txt or "BASELINE", "mono", 1200, 20, 15)
        _draw_shadow_text(bd, (ixb + 32 - hbb[0], iyb + 20 - hbb[1]), human_txt or "BASELINE", fh, (203, 213, 225, 245))
        # Baseline track + bar
        bd.rounded_rectangle([ixb + 32, iyb + 52, ixb + 1346, iyb + 74], radius=8, fill=(28, 36, 56, 245))
        bd.rounded_rectangle([ixb + 32, iyb + 52, ixb + 240, iyb + 74], radius=8, fill=(148, 163, 184, 245))

        # Apex animal track + right-aligned label inside X=1370..1568
        bd.rounded_rectangle([ixb + 32, iyb + 100, ixb + 1346, iyb + 134], radius=10, fill=(28, 36, 56, 245))
        lbl_r = f"{val_txt}" if val_txt else an_txt
        fr2, rbb2 = _fit_text(bd, lbl_r, "barlow", 190, 32, 20)
        _draw_shadow_text(bd, (ixb + bw - 32 - (rbb2[2] - rbb2[0]) - rbb2[0], iyb + 117 - (rbb2[3] - rbb2[1]) // 2 - rbb2[1]), lbl_r, fr2, (*accent, 255))
        patches.append((160 - 16, 720 - 16, card_b))
        return patches

    def _prepare_quiz_guess_patches(self, sc: dict[str, Any], theme: dict[str, Any]) -> list[tuple[int, int, Image.Image]]:
        patches: list[tuple[int, int, Image.Image]] = []
        choices = sc.get("choices") or []
        xs = (275, 745, 1215)
        card_y, card_w, card_h = 294, 430, 374
        ltr_cols = ((250, 204, 21), (56, 189, 248), (244, 63, 94))

        for ci, ch in enumerate(choices[:3]):
            card, ix, iy = _make_glass_card(
                card_w, card_h, radius=16, fill_rgba=(10, 14, 24, 218), border_rgba=(255, 255, 255, 62), shadow_pad=14
            )
            photo = self._get_choice_photo(str(ch.get("photo_path") or ""))
            if photo is not None:
                card.alpha_composite(photo, (ix + 12, iy + 12))

            cd = ImageDraw.Draw(card)
            ltr = str(ch.get("letter", "A")).upper()[:1]
            col = ltr_cols[ci % len(ltr_cols)]
            cd.rounded_rectangle([ix + 16, iy + 294, ix + 68, iy + 346], radius=10, fill=(*col, 255))
            fl = _doc_font("anton", 34)
            lbb = cd.textbbox((0, 0), ltr, font=fl)
            fg = (10, 14, 24, 255) if sum(col) > 380 else (255, 255, 255, 255)
            cd.text((ix + 42 - (lbb[2] + lbb[0]) // 2, iy + 320 - (lbb[3] + lbb[1]) // 2), ltr, font=fl, fill=fg)

            cname = str(ch.get("name", "")).upper()
            fc, cbb = _fit_text(cd, cname, "barlow", card_w - 102, 34, 20)
            _draw_shadow_text(cd, (ix + 84 - cbb[0], iy + 320 - (cbb[3] - cbb[1]) // 2 - cbb[1]), cname, fc, (255, 255, 255, 255))
            patches.append((xs[ci] - 14, card_y - 14, card))

        clue_txt = str(sc.get("clue") or "LISTEN CLOSELY!").strip().upper()
        if clue_txt:
            dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
            fcl, clbb = _fit_text(dummy, clue_txt, "ui_bold", 1220, 26, 18)
            cw = max(420, min(1280, (clbb[2] - clbb[0]) + 64))
            ch_h = 56
            card_cl, ixc, iyc = _make_glass_card(
                cw, ch_h, radius=12, fill_rgba=(10, 14, 24, 206), border_rgba=(56, 189, 248, 120), left_stripe=(56, 189, 248), stripe_px=6, shadow_pad=12
            )
            _draw_shadow_text(
                ImageDraw.Draw(card_cl),
                (ixc + (cw - (clbb[2] - clbb[0])) // 2 - clbb[0], iyc + (ch_h - (clbb[3] - clbb[1])) // 2 - clbb[1]),
                clue_txt,
                fcl,
                (186, 230, 253, 255),
            )
            patches.append(((self.W - card_cl.width) // 2, 694 - 12, card_cl))
        return patches

    def _prepare_spec_box_patch(self, sc: dict[str, Any], accent: tuple[int, int, int]) -> tuple[int, int, Image.Image] | None:
        chips = sc.get("panel_chips") or []
        if not chips:
            return None
        rows = chips[:3]
        bw = 404
        row_h = 68
        bh = 24 + len(rows) * row_h
        card, ix, iy = _make_glass_card(
            bw, bh, radius=14, fill_rgba=(10, 14, 24, 208), border_rgba=(255, 255, 255, 52), right_stripe=accent, stripe_px=6, shadow_pad=14
        )
        cd = ImageDraw.Draw(card)
        cy = iy + 18
        for idx_r, (k_lbl, v_lbl) in enumerate(rows):
            ks = str(k_lbl).upper()
            vs = str(v_lbl).upper()
            fk, kbb = _fit_text(cd, ks, "mono", bw - 52, 16, 13)
            _draw_shadow_text(cd, (ix + 24 - kbb[0], cy - kbb[1]), ks, fk, (148, 163, 184, 245))
            fv, vbb = _fit_text(cd, vs, "ui_bold", bw - 52, 23, 16)
            _draw_shadow_text(cd, (ix + 24 - vbb[0], cy + 22 - vbb[1]), vs, fv, (255, 255, 255, 255))
            if idx_r < len(rows) - 1:
                cd.line([(ix + 22, cy + 56), (ix + bw - 22, cy + 56)], fill=(255, 255, 255, 26), width=1)
            cy += row_h
        return (1864 - bw - 14, 100 - 14, card)

    def _prepare_lower_third_patches(self, sc: dict[str, Any], mode: str, theme: dict[str, Any]) -> list[tuple[int, int, Image.Image]]:
        patches: list[tuple[int, int, Image.Image]] = []
        accent = (250, 204, 21) if mode == "quiz_reveal" else ((52, 211, 153) if mode == "story_beat" else (56, 189, 248))
        spec = self._prepare_spec_box_patch(sc, accent)
        if spec:
            patches.append(spec)

        if mode == "story_beat":
            eye = str(sc.get("badge") or "WILD SECRET").upper()
            head = str(sc.get("impact_text") or "").strip().upper()
            sub = str(sc.get("round_label") or "").strip().upper()
        else:
            c_ltr = str(sc.get("correct_letter") or "").strip().upper()
            raw_n = str(sc.get("animal_name") or "").strip().upper()
            eye = f"ANSWER {c_ltr} • REVEALED" if (mode == "quiz_reveal" and c_ltr) else str(sc.get("badge") or "ANIMAL PROFILE").upper()
            head = raw_n
            sub = str(sc.get("sound_label") or "").strip().upper()

        if head:
            dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
            fh, hbb = _fit_text(dummy, head, "anton", 840, 62, 34)
            fe, ebb = _fit_text(dummy, eye, "mono", 720, 19, 14)
            fs, sbb = _fit_text(dummy, sub, "ui_bold", 840, 24, 16) if sub else (fh, (0, 0, 0, 0))
            max_tw = max(hbb[2] - hbb[0], ebb[2] - ebb[0], (sbb[2] - sbb[0]) if sub else 0)
            cw = max(520, min(940, max_tw + 76))
            ch = 176 if sub else 140
            card_l, ix, iy = _make_glass_card(
                cw, ch, radius=16, fill_rgba=(10, 14, 24, 212), border_rgba=(*accent, 140), left_stripe=accent, stripe_px=7, shadow_pad=16
            )
            ld = ImageDraw.Draw(card_l)
            _draw_shadow_text(ld, (ix + 28 - ebb[0], iy + 20 - ebb[1]), eye, fe, (*accent, 250))
            _draw_shadow_text(ld, (ix + 28 - hbb[0], iy + 52 - hbb[1]), head, fh, (255, 255, 255, 255))
            if sub:
                _draw_shadow_text(ld, (ix + 28 - sbb[0], iy + 128 - sbb[1]), sub, fs, (203, 213, 225, 250))
            patches.append((56 - 16, 892 - ch - 16, card_l))
        return patches

    def _prepare_ranking_patches(self, sc: dict[str, Any], theme: dict[str, Any]) -> list[tuple[int, int, Image.Image]]:
        patches: list[tuple[int, int, Image.Image]] = []
        rlist = sc.get("rank_list") or []
        pw = 500
        row_h = 62
        gap_y = 8
        ph = 28 + len(rlist[:5]) * row_h + max(0, len(rlist[:5]) - 1) * gap_y
        card_r, ix, iy = _make_glass_card(
            pw, ph, radius=16, fill_rgba=(10, 14, 24, 210), border_rgba=(255, 255, 255, 52), left_stripe=(250, 204, 21), stripe_px=6, shadow_pad=16
        )
        rd = ImageDraw.Draw(card_r)
        cur_y = iy + 14
        for ri, ritem in enumerate(rlist[:5]):
            rk = int(ritem.get("rank", ri + 1))
            is_act = bool(ritem.get("active"))
            is_rev = bool(ritem.get("revealed", True))
            lbl_txt = str(ritem.get("label", "???")).upper() if is_rev else "???"
            r_bg = (30, 41, 74, 245) if is_act else (18, 24, 42, 215)
            r_bd = (250, 204, 21, 245) if is_act else (255, 255, 255, 32)
            rd.rounded_rectangle([ix + 18, cur_y, ix + pw - 18, cur_y + row_h], radius=10, fill=r_bg, outline=r_bd, width=2 if is_act else 1)
            fn = _doc_font("mono", 22)
            n_col = (250, 204, 21, 255) if rk == 1 else ((226, 232, 240, 245) if rk <= 3 else (148, 163, 184, 240))
            _draw_shadow_text(rd, (ix + 34, cur_y + 18), f"#{rk}", fn, n_col)
            fl, lbb = _fit_text(rd, lbl_txt, "barlow", pw - 130, 30, 18)
            _draw_shadow_text(rd, (ix + 96 - lbb[0], cur_y + (row_h - (lbb[3] - lbb[1])) // 2 - lbb[1]), lbl_txt, fl, (255, 255, 255, 255) if (is_act or is_rev) else (148, 163, 184, 210))
            cur_y += row_h + gap_y
        patches.append((56 - 16, 102 - 16, card_r))

        snd_lbl = str(sc.get("sound_label") or "").strip().upper()
        if snd_lbl:
            dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
            fs, sbb = _fit_text(dummy, snd_lbl, "ui_bold", 620, 26, 16)
            sw = max(340, (sbb[2] - sbb[0]) + 56)
            sh = 62
            card_s, ixs, iys = _make_glass_card(
                sw, sh, radius=12, fill_rgba=(10, 14, 24, 212), border_rgba=(56, 189, 248, 130), right_stripe=(56, 189, 248), stripe_px=6, shadow_pad=14
            )
            _draw_shadow_text(ImageDraw.Draw(card_s), (ixs + 24 - sbb[0], iys + (sh - (sbb[3] - sbb[1])) // 2 - sbb[1]), snd_lbl, fs, (186, 230, 253, 255))
            patches.append((1864 - sw - 14, 886 - sh - 14, card_s))
        return patches

    def prepare_scene(self, sc_idx: int, sc: dict[str, Any], pillar: str, theme: dict[str, Any]) -> None:
        if sc_idx == self._scene_cache_idx:
            return
        self._scene_cache_idx = sc_idx
        mode = sc.get("visual_mode", "animal_beats")
        patches: list[tuple[int, int, Image.Image]] = []

        # Top-Left Badge & Top-Right Phase Pill
        badge_txt = str(sc.get("badge", PILLAR_BADGES.get(pillar, "ZOOBEAT"))).upper()
        b_card = self._build_top_pill(badge_txt, (250, 204, 21), align_right=False)
        patches.append((56 - 10, 26 - 10, b_card))

        round_txt = str(sc.get("round_label") or "").strip().upper()
        if round_txt:
            r_card = self._build_top_pill(round_txt, (56, 189, 248), align_right=True)
            patches.append((1864 - (r_card.width - 20) - 10, 26 - 10, r_card))

        # Top-center alert bait ONLY in non-showdown modes (showdown places it cleanly inside the unified card header)
        if mode != "showdown" and sc.get("bait_banner"):
            bait_txt = str(sc["bait_banner"]).strip().upper()
            dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
            fb, bbb = _fit_text(dummy, bait_txt, "mono", 640, 18, 13)
            bw = max(220, (bbb[2] - bbb[0]) + 44)
            alert_c, ixa, iya = _make_glass_card(
                bw, 44, radius=10, fill_rgba=(15, 23, 42, 214), border_rgba=(244, 63, 94, 180), left_stripe=(244, 63, 94), stripe_px=5, shadow_pad=10
            )
            _draw_shadow_text(ImageDraw.Draw(alert_c), (ixa + 22 - bbb[0], iya + (44 - (bbb[3] - bbb[1])) // 2 - bbb[1]), bait_txt, fb, (253, 164, 175, 255))
            patches.append(((self.W - alert_c.width) // 2, 26 - 10, alert_c))

        # Mode-specific pre-baked frosted glass HUD plates
        if mode == "showdown":
            patches.extend(self._prepare_showdown_patches(sc, theme))
        elif mode == "scale_compare":
            patches.extend(self._prepare_scale_patches(sc, theme))
        elif mode == "quiz_guess":
            patches.extend(self._prepare_quiz_guess_patches(sc, theme))
        elif mode == "ranking_top5":
            patches.extend(self._prepare_ranking_patches(sc, theme))
        else:
            patches.extend(self._prepare_lower_third_patches(sc, mode, theme))

        sub_p = self._build_subtitle_patch(str(sc.get("caption_text") or ""))
        if sub_p:
            patches.append(sub_p)

        self._static_patches = patches

    def render_overlay(
        self,
        frame: Image.Image,
        sc_idx: int,
        sc: dict[str, Any],
        pillar: str,
        theme: dict[str, Any],
        *,
        prog: float,
        t_in_sc: float,
        global_prog: float,
        beat: float,
        bars_24: np.ndarray,
    ) -> Image.Image:
        """Composite pre-baked documentary glass HUD + slim per-frame animations onto RGB 1920x1080 frame."""
        self.prepare_scene(sc_idx, sc, pillar, theme)
        mode = sc.get("visual_mode", "animal_beats")
        draw = ImageDraw.Draw(frame)

        # Clean metallic center seam BEFORE pasting showdown glass cards over it
        if mode == "showdown":
            draw.line([(self.W // 2, 0), (self.W // 2, self.H)], fill=(226, 232, 240), width=4)
            draw.line([(self.W // 2, 240), (self.W // 2, 440)], fill=(250, 204, 21), width=4)

        # Paste pre-baked frosted glass patches via exact alpha mask directly onto RGB frame
        for px, py, rgba_im in self._static_patches:
            frame.paste(rgba_im, (px, py), rgba_im)

        draw = ImageDraw.Draw(frame)

        # Dynamic overlays per mode (all inside Y=92..912)
        if mode == "showdown":
            vcx, vcy = self.W // 2, 340
            vr = int(56 + beat * 7)
            draw.ellipse([vcx - vr, vcy - vr, vcx + vr, vcy + vr], fill=(10, 14, 24), outline=(250, 204, 21), width=4)
            fv = _doc_font("anton", 50)
            vbb = draw.textbbox((0, 0), "VS", font=fv)
            _draw_shadow_text(draw, (vcx - (vbb[2] + vbb[0]) // 2, vcy - (vbb[3] + vbb[1]) // 2), "VS", fv, (255, 255, 255))

            stats_rows = sc.get("stats_compare") or []
            bar_ease = 1.0 - (1.0 - max(0.0, min(1.0, prog * 1.8))) ** 3
            row_rel_ys = (84, 152, 220)
            for row, ry_rel in zip(stats_rows[:3], row_rel_ys):
                va, vb = max(0, min(100, int(row[1]))), max(0, min(100, int(row[2])))
                wy = 598 + ry_rel + 10
                wa = max(12, int(310 * (va / 100.0) * bar_ease))
                wb = max(12, int(310 * (vb / 100.0) * bar_ease))
                # Center-outward sleek bars inside pre-baked dark tracks
                draw.rounded_rectangle([250 + 580 - wa, wy, 250 + 580, wy + 22], radius=8, fill=(56, 189, 248))
                draw.rounded_rectangle([250 + 840, wy, 250 + 840 + wb, wy + 22], radius=8, fill=(244, 63, 94))

        elif mode == "scale_compare":
            fill_f = max(0.12, min(1.0, float(sc.get("scale_fill_frac", 0.5))))
            anim_f = 1.0 - (1.0 - max(0.0, min(1.0, prog * 2.2))) ** 3
            bar_len = max(24, int(1314 * fill_f * anim_f))
            bar_col = (244, 63, 94) if fill_f >= 0.85 else (250, 204, 21)
            draw.rounded_rectangle([160 + 32, 720 + 100, 160 + 32 + bar_len, 720 + 134], radius=10, fill=bar_col)

        elif mode == "quiz_guess":
            rem = max(0.0, float(sc["duration_sec"]) - t_in_sc)
            tot = max(0.1, float(sc["duration_sec"]))
            frac = max(0.0, min(1.0, rem / tot))
            cx, cy, r = self.W // 2, 186, 64
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(10, 14, 24), outline=(51, 65, 85), width=8)
            arc_col = (250, 204, 21) if rem > 1.2 else (244, 63, 94)
            draw.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + int(360 * frac), fill=arc_col, width=10)
            sec_s = str(max(1, int(math.ceil(rem))))
            f_cd = _doc_font("anton", 64)
            cbb = draw.textbbox((0, 0), sec_s, font=f_cd)
            _draw_shadow_text(draw, (cx - (cbb[2] + cbb[0]) // 2, cy - (cbb[3] + cbb[1]) // 2), sec_s, f_cd, (255, 255, 255))

            choices = sc.get("choices") or []
            if choices:
                active_ci = int(t_in_sc / 0.35) % len(choices)
                xs = (275, 745, 1215)
                ax = xs[active_ci]
                draw.rounded_rectangle([ax, 294, ax + 429, 294 + 373], radius=16, outline=(250, 204, 21), width=4)

            # Slim centered audio waveform (X=650..1270, Y_bot=874)
            n = len(bars_24)
            gap, bw = 10, 16
            bx0 = (self.W - (n * bw + (n - 1) * gap)) // 2
            for i, val in enumerate(bars_24):
                bh = max(6, int(float(val) * 66))
                col = (56, 189, 248) if i % 2 == 0 else (250, 204, 21)
                x0 = bx0 + i * (bw + gap)
                draw.rounded_rectangle([x0, 874 - bh, x0 + bw, 874], radius=6, fill=col)

        elif mode in ("quiz_reveal", "animal_beats"):
            # Compact 16-bar equalizer bottom-right cleanly above Y=912
            bars16 = bars_24[:16]
            gap, bw = 8, 12
            bx0 = 1864 - (16 * bw + 15 * gap)
            for i, val in enumerate(bars16):
                bh = max(6, int(float(val) * 58))
                col = (250, 204, 21) if mode == "quiz_reveal" else (56, 189, 248)
                x0 = bx0 + i * (bw + gap)
                draw.rounded_rectangle([x0, 882 - bh, x0 + bw, 882], radius=5, fill=col)

        elif mode == "spot_reveal":
            draw.ellipse([self.W // 2 - 170, 440 - 170, self.W // 2 + 170, 440 + 170], outline=(250, 204, 21), width=6)

        elif mode == "spot_guess":
            rem = max(0.0, float(sc["duration_sec"]) - t_in_sc)
            tot = max(0.1, float(sc["duration_sec"]))
            sx = int(self.W * (0.28 + 0.44 * (0.5 + 0.5 * math.sin(prog * math.pi * 2.5))))
            sy = int(self.H * (0.34 + 0.22 * math.cos(prog * math.pi * 2.0)))
            draw.ellipse([sx - 96, sy - 96, sx + 96, sy + 96], outline=(56, 189, 248), width=5)
            draw.line([(sx - 24, sy), (sx + 24, sy)], fill=(56, 189, 248), width=4)
            draw.line([(sx, sy - 24), (sx, sy + 24)], fill=(56, 189, 248), width=4)

        # Slim 5px single-accent progress hairline at Y=0..5
        draw.rectangle([0, 0, self.W, 5], fill=(14, 18, 30))
        fill_w = max(0, min(self.W, int(self.W * max(0.0, min(1.0, global_prog)))))
        if fill_w > 0:
            draw.rectangle([0, 0, fill_w, 5], fill=(250, 204, 21))

        return frame
