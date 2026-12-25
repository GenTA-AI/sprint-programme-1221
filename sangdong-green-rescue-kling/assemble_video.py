"""Assemble 4 Kling clips + animated high-five CTA overlay + 20s Korean soundtrack into a 1080p MP4."""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
CLIPS_DIR = OUTPUT_DIR / "clips"
AUDIO_WAV = OUTPUT_DIR / "audio" / "soundtrack_20s.wav"
OVERLAY_TEMPLATE = BASE_DIR / "cta_overlay.html"
OVERLAY_RESOLVED = OUTPUT_DIR / "cta_overlay_resolved.html"
DEFAULT_OUT_MP4 = OUTPUT_DIR / "sangdong_green_rescue_kling_20s.mp4"


def render_transparent_overlay(mascot_path: Path, overlay_mov: Path, fps: int = 30, duration: float = 20.0) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    html = OVERLAY_TEMPLATE.read_text(encoding="utf-8").replace("IMG_MASCOT", mascot_path.resolve().as_uri())
    OVERLAY_RESOLVED.write_text(html, encoding="utf-8")

    total_frames = int(fps * duration)
    print(f"Rendering transparent 1080p overlay ({total_frames} frames @ {fps}fps)...", flush=True)
    t0 = time.time()

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe",
        "-vcodec", "png",
        "-framerate", str(fps),
        "-i", "-",
        "-c:v", "png",
        "-pix_fmt", "rgba",
        str(overlay_mov),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(OVERLAY_RESOLVED.as_uri(), wait_until="load")
        page.wait_for_timeout(200)

        for i in range(total_frames):
            t = i / fps
            page.evaluate(f"window.renderAt({t:.5f})")
            png_bytes = page.screenshot(type="png", omit_background=True)
            assert proc.stdin is not None
            proc.stdin.write(png_bytes)
            if (i + 1) % 150 == 0 or i == total_frames - 1:
                print(f"  Overlay frame {i + 1}/{total_frames} ({time.time() - t0:.1f}s)", flush=True)

        browser.close()

    assert proc.stdin is not None and proc.stderr is not None
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace")
    if proc.wait() != 0:
        raise RuntimeError(f"Overlay encode failed: {err[-800:]}")


def stitch_and_mux(clips_dir: Path, overlay_mov: Path, audio_wav: Path, out_mp4: Path, fps: int = 30) -> None:
    c1 = clips_dir / "clip1_hook.mp4"
    c2 = clips_dir / "clip2_gameplay.mp4"
    c3 = clips_dir / "clip3_mastery.mp4"
    c4 = clips_dir / "clip4_climax.mp4"
    for p in (c1, c2, c3, c4):
        if not p.exists():
            raise FileNotFoundError(f"Missing Kling clip: {p}")

    # Normalize every clip to 1920x1080 30fps, crossfade smoothly across 20.0s:
    # clip1: 3.85s (0.0 -> 3.5 + 0.35 overlap)
    # clip2: 5.00s (offset 3.50 -> ends 8.50)
    # clip3: 5.00s (offset 8.15 -> ends 13.15)
    # clip4: stretched gently from 5.0s -> 7.2s (setpts=1.44*PTS) so 12.80 -> 20.00s stays lush and alive!
    vf = (
        f"[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps={fps},settb=AVTB,trim=0:3.85,setpts=PTS-STARTPTS[v0];"
        f"[1:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps={fps},settb=AVTB,trim=0:5.00,setpts=PTS-STARTPTS[v1];"
        f"[2:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps={fps},settb=AVTB,trim=0:5.00,setpts=PTS-STARTPTS[v2];"
        f"[3:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps={fps},settb=AVTB,setpts=1.45*PTS,trim=0:7.20,setpts=PTS-STARTPTS[v3];"
        "[v0][v1]xfade=transition=fade:duration=0.35:offset=3.50[x01];"
        "[x01][v2]xfade=transition=fade:duration=0.35:offset=8.15[x02];"
        "[x02][v3]xfade=transition=fade:duration=0.35:offset=12.80[base];"
        "[base][4:v]overlay=0:0:shortest=1,trim=0:20.0,setpts=PTS-STARTPTS,fade=t=out:st=19.65:d=0.35[vout]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(c1),
        "-i", str(c2),
        "-i", str(c3),
        "-i", str(c4),
        "-i", str(overlay_mov),
        "-i", str(audio_wav),
        "-filter_complex", vf,
        "-map", "[vout]",
        "-map", "5:a",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-t", "20.0",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    print("Compositing final 20-second Kling 1080p MP4...", flush=True)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg assembly failed:\n{res.stderr[-1500:]}")
    mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"DONE! Saved {out_mp4} ({mb:.2f} MB)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble Kling clips + CTA high-five + audio into 20s MP4.")
    parser.add_argument("--clips-dir", type=Path, default=CLIPS_DIR)
    parser.add_argument("--mascot", type=Path, required=True)
    parser.add_argument("--audio", type=Path, default=AUDIO_WAV)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT_MP4)
    args = parser.parse_args()

    overlay_mov = OUTPUT_DIR / "cta_overlay_alpha.mov"
    render_transparent_overlay(args.mascot, overlay_mov)
    stitch_and_mux(args.clips_dir, overlay_mov, args.audio, args.output)


if __name__ == "__main__":
    main()
