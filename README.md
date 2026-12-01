# ZooBeat Studio — Automated Family-Friendly Animal & Music YouTube Pipeline

Global English / Universal Visual-Music YouTube automation studio (`@ZooBeatStudio` — Channel ID `UClngFMCvLQPuiIOjZ5HGO8A`) producing **4 Daily Shorts (9:16) + 1 Daily Full Episode (16:9)** with **100% real wildlife photography, authentic field animal sounds, original royalty-free procedural beats, SEO/AEO metadata, and strict Anti-AI / COPPA General-Audience compliance**.

---

## 1. Core Positioning & Compliance Architecture

- **Audience (COPPA-Safe):** Strictly **General Audience / Family-Friendly** (`selfDeclaredMadeForKids: false`). Content is crafted for animal lovers of all ages (interactive sound quizzes, beat-synced wildlife reels, playful stat showdowns, camouflage challenges). All preschool / nursery buzzwords are blocked automatically by `scripts/qc_gate.py`.
- **Anti-AI & Authenticity Doctrine (`containsSyntheticMedia: false`):**
  1. **100% Real Wildlife Photography:** Fetched dynamically via free CC0/CC-BY commercial APIs (`iNaturalist Research-Grade`, `Openverse Commercial`, `Wikimedia Commons`) and filtered by a NumPy aesthetic quality gate.
  2. **100% Authentic Animal Sounds:** Real animal vocalizations fetched from `Openverse Commercial Audio (Freesound/Wikimedia)` & `iNaturalist Field Recordings`, RMS-sliced to the clearest call peak.
  3. **100% Original Royalty-Free Music:** 5 custom multi-instrument procedural grooves (`Marimba`, `Kalimba`, `Tropical Bounce`, `Arcade Groove`, `Festival Pop`) synthesized in Python/NumPy with micro-humanized swing + broadcast ducking — zero Content ID risk.
  4. **Zero AI-Slop Clichés & Clean Broadcast Encoding:** Strips LLM fingerprint phrases, adds analog room tone (`-54 dB`), removes metadata tags (`-map_metadata -1`), and enforces `H.264 High / 30fps CFR / yuv420p / AAC 192k / +faststart`.
- **SEO & AEO (Answer Engine Optimization):**
  - Every video description starts with an **AEO Direct Answer Block** answering real search queries (*"What sound does a ... make?"*).
  - Includes structured **Featured Animal Entity & Key Facts**, **Mini Wildlife FAQ**, automatic **YouTube Chapters (`00:00 ...`)** for Long-form, **English `.srt` captions**, and **Short → Long funnel links**.

---

## 2. Daily Schedule & Quota Math (8,300–8,700 / 10,000 API Units)

| Slot | UTC Time | VN Time (GMT+7) | Format | Pillar / Playlist |
| :--- | :---: | :---: | :---: | :--- |
| **Slot 1** | `13:00` | `20:00` | Short 9:16 | `Guess The Animal Sound & Shadow Quiz` |
| **Slot 2** | `16:30` | `23:30` | Short 9:16 | `Animal Beat & Rhythm Remix` |
| **Slot 5** | `18:30` | `01:30` | Long 16:9 | `Mega Animal Mixes & Wildlife Journeys (Full Episodes)` |
| **Slot 3** | `20:30` | `03:30` | Short 9:16 | `Funny & Cute Animal Showdowns` |
| **Slot 4** | `00:30` | `07:30` | Short 9:16 | `Spot The Hidden Animal Challenges` |

### Warm-up Ramp (Controlled via Repository Variable `ZOOBEAT_WARMUP_STAGE`)
- `warmup1` *(Days 1–7)*: 2 Shorts/day (Slots 1 & 3) + 1 Long every 2 days.
- `warmup2` *(Days 8–14)*: 3 Shorts/day (Slots 1, 2, 4) + 1 Long/day.
- `full` *(Day 15+)*: Full 4 Shorts + 1 Long/day (`8,300–8,700 / 10,000` units on 1 free GCP project).

---

## 3. Quick Commands

```bash
# 1. Dry-run single Short (renders video + 3x3 QC sheet locally)
python -m scripts.run_pipeline --slot 1 --format short --pillar sound_quiz --backend dry-run

# 2. Dry-run Full 16:9 Long Episode (10-Round Mega Sound Challenge)
python -m scripts.run_pipeline --slot 5 --format long --backend dry-run

# 3. Authorize dedicated YouTube Data API v3 OAuth (creates state/yt_oauth_token.json + .b64)
python -m scripts.publish_youtube --auth-api

# 4. Apply Banner (2560x1440) & Video Watermark (150x150) directly via YouTube API
python -m scripts.publish_youtube --upload-brand
```

---

## 4. Required GitHub Actions Secrets (`lehunghup6-lang/zoobeat-studio`)
- `GEMINI_API_KEYS`: Comma-separated Gemini API keys (dedicated pool).
- `YT_OAUTH_TOKEN_B64`: Base64 contents of `state/yt_oauth_token.json` from the channel's dedicated GCP project.
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` *(optional)*: Live upload & daily analytics notifications.
- Repository Variable `ZOOBEAT_WARMUP_STAGE`: `warmup1` → `warmup2` → `full`.
