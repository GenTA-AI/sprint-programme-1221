# Sangdong Library Green Rescue — 20s Kling AI Video Pipeline (via fal.ai)

Generates a 20-second Full HD (`1920×1080`, 30fps) children's experiential advertisement for **Sangdong Public Library (`상동도서관 · 북스케이프 초록 구조대`)** following the **Hook → Rising Action → Climax → Child-First CTA** arc:

1. **Keyframe 1 (`00–03.5s` Hook):** Child protagonist spots buried plastic stopping an earthworm outside the library (`토양 · 비닐 조각`).
2. **Keyframe 2 (`03.5–08.5s` Rising Action 1):** Child plays the interactive 3D eco-rescue games at the library-front kiosk (`발견 → 도전`).
3. **Keyframe 3 (`08.5–13.5s` Rising Action 2):** Child applies what she learned—peeling a PET bottle label at the recycling station (`자원순환`) as eco-badges float around her.
4. **Keyframe 4 (`13.5–17.0s` Climax):** Park blooms back to lush green under a sunny sky with soaring songbirds (`3 회복`).
5. **Keyframe 5 (`17.0–20.0s` Child-First CTA):** Official 2D blue mascot (**Handsup**) leaps into the live Kling footage to high-five the child protagonist with box-free kid-directed CTA copy.

## Pipeline Files
- `generate_kling_clips.py`: Calls `fal-ai/kling-video/v2.5-turbo/pro/image-to-video` via the fal.ai Queue REST API using `FAL_KEY` to animate all 4 live-action keyframes in parallel.
- `build_audio_20s.py`: Synthesizes a 20-second cheerful original BGM + SFX track and mixes 5 timed Korean neural voiceover clips (`edge-tts`).
- `cta_overlay.html`: Deterministic 1080p transparent overlay animating the official 2D blue mascot high-five, golden sparkle burst, and box-free child-first CTA & subtitles.
- `assemble_video.py`: Stitches the 4 Kling clips with smooth transitions, composites the animated high-five CTA & subtitles, and muxes the 20-second stereo AAC soundtrack via `ffmpeg`.

## Quick Start
```bash
export FAL_KEY="your-fal-api-key"
pip install -r requirements.txt

# 1. Generate 4 live-action 5s clips via Kling 2.5 Turbo Pro on fal.ai
python3 generate_kling_clips.py --assets-dir ./assets

# 2. Generate 20s Korean narration + music + SFX
python3 build_audio_20s.py

# 3. Assemble final 20s 1080p MP4 with live high-five CTA overlay
python3 assemble_video.py --mascot ./assets/image_2.png
```
