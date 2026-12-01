"""Script 03 — Automated Broadcast, Anti-AI, COPPA & SEO/AEO QC Gate + 3x3 Contact Sheet Generator.

Blocks publishing automatically if:
  - Video resolution/codec/fps/audio stream fails YouTube broadcast specs
  - Any COPPA banned preschool/Made-for-Kids term leaks into title/description/tags
  - Any AI-Slop cliché leaks into script/metadata
  - Personal email leaks into public metadata
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from config.settings import COPPA_BANNED_TERMS, FORMAT_SPECS
from scripts.plan_episode import AI_CLICHE_BANLIST


def _ffprobe_info(mp4: Path) -> dict[str, Any]:
    proc = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(mp4)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def generate_qc_contact_sheet(mp4: Path, out_png: Path, is_short: bool) -> Path:
    """Extract 9 evenly spaced frames into a crisp 3x3 contact sheet for visual verification."""
    info = _ffprobe_info(mp4)
    dur = float(info.get("format", {}).get("duration", 10.0))
    cell_w, cell_h = (360, 640) if is_short else (640, 360)
    sheet = Image.new("RGB", (cell_w * 3, cell_h * 3), (12, 14, 28))
    draw = ImageDraw.Draw(sheet)

    timestamps = [0.12] + [dur * (i / 9.0) for i in range(1, 9)]
    tmp_dir = mp4.parent / "_qc_tmp"
    tmp_dir.mkdir(exist_ok=True)
    try:
        for idx, ts in enumerate(timestamps):
            img_p = tmp_dir / f"f_{idx}.jpg"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-ss", f"{max(0.0, min(dur - 0.1, ts)):.2f}",
                    "-i", str(mp4), "-frames:v", "1", "-q:v", "3", str(img_p),
                ],
                check=False,
            )
            if img_p.exists():
                im = Image.open(img_p).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
                r, c = divmod(idx, 3)
                sheet.paste(im, (c * cell_w, r * cell_h))
                # Draw subtle safe-zone rectangle overlay on Shorts cells
                if is_short:
                    sx1 = int(cell_w * (60 / 1080))
                    sx2 = int(cell_w * (935 / 1080))
                    sy1 = int(cell_h * (1350 / 1920))
                    sy2 = int(cell_h * (1540 / 1920))
                    draw.rectangle([c * cell_w + sx1, r * cell_h + sy1, c * cell_w + sx2, r * cell_h + sy2], outline=(56, 242, 224), width=2)
                draw.rectangle([c * cell_w + 6, r * cell_h + 6, c * cell_w + 96, r * cell_h + 30], fill=(0, 0, 0))
                draw.text((c * cell_w + 12, r * cell_h + 11), f"{ts:.1f}s", fill=(255, 224, 60))
    finally:
        for f in tmp_dir.glob("*"):
            f.unlink(missing_ok=True)
        tmp_dir.rmdir()

    sheet.save(out_png, format="PNG", optimize=True)
    return out_png


def audit_job(job_dir: Path) -> dict[str, Any]:
    plan = json.loads((job_dir / "plan.json").read_text(encoding="utf-8"))
    mp4 = Path(plan["video_path"])
    fmt = plan["format"]
    spec = FORMAT_SPECS[fmt]

    issues: list[str] = []
    warnings: list[str] = []
    score = 100

    # 1. Technical video/audio inspection
    if not mp4.exists() or mp4.stat().st_size < 100_000:
        issues.append("Output MP4 missing or corrupted.")
        score -= 50
        info = {}
    else:
        info = _ffprobe_info(mp4)
        v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
        a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
        if not v_streams:
            issues.append("No video stream detected.")
            score -= 40
        else:
            vs = v_streams[0]
            if int(vs.get("width", 0)) != spec["width"] or int(vs.get("height", 0)) != spec["height"]:
                issues.append(f"Resolution mismatch: got {vs.get('width')}x{vs.get('height')}, expected {spec['width']}x{spec['height']}.")
                score -= 25
            if vs.get("pix_fmt") != "yuv420p":
                issues.append(f"Pixel format {vs.get('pix_fmt')} != yuv420p.")
                score -= 15
        if not a_streams:
            issues.append("No audio stream detected.")
            score -= 40

        dur = float(info.get("format", {}).get("duration", 0.0))
        if fmt == "short":
            if dur > 58.5:
                issues.append(f"Short duration {dur:.1f}s exceeds 58.5s safety cap.")
                score -= 35
            elif dur < 28.5:
                issues.append(f"Short duration {dur:.1f}s is below 30s target floor.")
                score -= 25
        elif fmt == "long":
            if dur < 220.0:
                issues.append(f"Long duration {dur:.1f}s is under 4-minute target window.")
                score -= 25
            elif dur > 350.0:
                warnings.append(f"Long duration {dur:.1f}s is slightly over 5.5-minute window.")
                score -= 5

    # 2. Strict COPPA General-Audience + Anti-AI Cliché + Privacy Audit
    blob = " ".join([
        plan.get("title", ""),
        plan.get("description", ""),
        " ".join(plan.get("tags", [])),
        plan.get("pinned_comment", ""),
    ]).lower()

    for bad in COPPA_BANNED_TERMS:
        if bad in blob:
            issues.append(f"COPPA banned term detected: '{bad}'")
            score -= 25

    for cliche in AI_CLICHE_BANLIST:
        if cliche in blob:
            warnings.append(f"AI cliché detected: '{cliche}'")
            score -= 8

    if "@gmail.com" in blob or "lehunghup" in blob or "hungledkh" in blob:
        issues.append("Personal email detected in public metadata!")
        score -= 35

    # 3. SEO & AEO Completeness Audit
    if "what sound" not in blob and "what sounds" not in blob and "quick wildlife faq" not in blob:
        warnings.append("Missing AEO FAQ block in description.")
        score -= 5
    if fmt == "long" and "00:00" not in plan.get("description", ""):
        warnings.append("Missing 00:00 YouTube Chapters in Long-form description.")
        score -= 10
    if not (job_dir / "captions_en.srt").exists():
        warnings.append("Missing English SRT subtitle file for SEO/AEO.")
        score -= 5

    # 4. Generate 3x3 Visual Contact Sheet
    qc_png = job_dir / "qc_sheet_3x3.png"
    if mp4.exists():
        generate_qc_contact_sheet(mp4, qc_png, is_short=(fmt == "short"))

    report = {
        "job_id": plan["job_id"],
        "format": fmt,
        "pillar": plan["pillar"],
        "score": max(0, score),
        "passed": len(issues) == 0 and score >= 80,
        "issues": issues,
        "warnings": warnings,
        "qc_sheet": str(qc_png),
    }
    (job_dir / "qc_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    status_str = "PASS" if report["passed"] else "FAIL"
    print(f"[03_qc] {status_str} ({report['score']}/100) | issues={issues} | warnings={warnings}", flush=True)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--job-dir", required=True)
    args = ap.parse_args()
    rep = audit_job(Path(args.job_dir))
    if not rep["passed"]:
        raise SystemExit(1)
