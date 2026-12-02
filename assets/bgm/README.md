# Mood-Matched 100% CC0 Studio Background Music (`assets/bgm/`)

Curated 100% Public Domain (CC0) HQ studio tracks verified for zero Content ID / copyright risk and synced automatically to GitHub Actions (`.gitignore` whitelists `!assets/bgm/*.mp3`):

- `quiz_gameshow_cc0.mp3` — Game-show quiz groove (`sound_quiz`, `mega_mix`)
- `quiz_energy_cc0.mp3` — High-energy upbeat orchestral loop (`sound_quiz`, `mega_mix`)
- `story_bop_cc0.mp3` — 140 BPM punchy electronic loop (`animal_beats` Wild Secret stories)
- `story_hiphop_cc0.mp3` — 160 BPM rhythmic beat loop (`animal_beats` Wild Secret stories)
- `vs_action_cc0.mp3` — High-impact action fight score (`showdown` Real Fights)
- `vs_dark_action_cc0.mp3` — Cinematic tension percussion loop (`showdown` Real Fights)
- `spot_suspense_cc0.mp3` — Dark suspense camouflage pulse (`hidden_spot`)
- `spot_orchestral_cc0.mp3` — Dramatic wildlife reveal score (`hidden_spot`)

`engine/music_engine.py` automatically matches the track prefix to each video's pillar, loops smoothly via 0.8s overlap-add crossfades, and ducks behind narration and authentic animal calls.
