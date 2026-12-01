# Drop-in Original / Royalty-Free Background Music (`assets/bgm/`)

Drop 10 to 30 royalty-free `.mp3`, `.wav`, or `.ogg` tracks (for example, upbeat Marimba, Funk, Tropical, or Arcade tracks downloaded from **YouTube Audio Library**) into this folder.

- `engine/music_engine.py` automatically detects all tracks in `assets/bgm/`, rotates them deterministically by episode seed, ducks them smoothly behind narration & real animal vocalizations, and falls back to the built-in 8-preset procedural beat synthesizer when empty.
- `.gitignore` explicitly whitelists `!assets/bgm/*.mp3`, `!assets/bgm/*.wav`, and `!assets/bgm/*.ogg` so your curated BGM tracks sync to GitHub Actions automatically.
