# sprint-programme-1221

Code and prototypes built during Sprint Programme 1221.

## Projects

### `sangdong-green-rescue-ad/`
30-second Full HD (`1920×1080`, 30fps) Korean advertisement generator for **Sangdong Public Library — Bookscape: Handsup & the Green Rescue Squad (`북스케이프 · 핸썹과 초록 구조대`)** based on the **Touch to Bloom (`터치하면 피어나는 공원`)** concept.

#### Structure
- `build_audio.py`: Synthesizes a 30-second cheerful original BGM + playful SFX (`math`/`wave`) and mixes 6 timed Korean neural voiceover tracks (`edge-tts` `ko-KR-SunHiNeural`) via `ffmpeg`.
- `ad_renderer.html`: Deterministic 1080p HTML5 + CSS + Canvas animation template (`window.renderAt(t)`) featuring split-screen reveals, pixel-aligned before/after `clip-path` park wipes, floating particles, live badge/progress counters, and Korean subtitles.
- `render_video.py`: Drives headless Chromium via Playwright across 900 frames (`30fps × 30s`) and pipes JPEG frames directly into `ffmpeg` to encode an H.264/AAC MP4.

#### Quick Start
```bash
cd sangdong-green-rescue-ad
pip install -r requirements.txt
playwright install chromium

# 1. Generate Korean narration + synthesized BGM/SFX
python3 build_audio.py

# 2. Place scene images in ./assets/ (or pass --assets-dir) and render previews
python3 render_video.py preview --assets-dir ./assets

# 3. Render full 30-second 1080p MP4
python3 render_video.py full --assets-dir ./assets
```
