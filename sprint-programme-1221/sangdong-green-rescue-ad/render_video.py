"""Render the 30-second 1080p 30fps Korean advertisement using Playwright + FFmpeg."""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_HTML = BASE_DIR / "ad_renderer.html"
OUTPUT_DIR = BASE_DIR / "output"
RESOLVED_HTML = OUTPUT_DIR / "ad_renderer_resolved.html"
DEFAULT_AUDIO = OUTPUT_DIR / "audio" / "soundtrack_30s.wav"
DEFAULT_OUT_MP4 = OUTPUT_DIR / "sangdong_green_rescue_ad_30s.mp4"

ASSET_PREFIXES = {
    "IMG_PARK_BEFORE": "park_before",
    "IMG_PARK_AFTER": "park_after",
    "IMG_CHILD_KIOSK": "child_kiosk_touch",
    "IMG_MASCOT_HERO": "mascot_hero_scene",
    "IMG_AIR_POND": "scene_air_pond",
    "IMG_GARDEN_BLOOM": "scene_garden_bloom",
    "IMG_KIDS_CELEBRATE": "kids_library_celebrate",
}


def resolve_assets(assets_dir: Path) -> dict[str, str]:
    img_map: dict[str, str] = {}
    for token, prefix in ASSET_PREFIXES.items():
        matches = sorted(assets_dir.glob(f"{prefix}*.*"))
        if not matches:
            raise FileNotFoundError(f"Missing scene asset matching '{prefix}*.*' in {assets_dir}")
        img_map[token] = matches[0].resolve().as_uri()
    return img_map


def build_resolved_html(assets_dir: Path) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE_HTML.read_text(encoding="utf-8")
    for token, uri in resolve_assets(assets_dir).items():
        html = html.replace(token, uri)
    RESOLVED_HTML.write_text(html, encoding="utf-8")
    return RESOLVED_HTML


def render_previews(assets_dir: Path) -> None:
    resolved = build_resolved_html(assets_dir)
    preview_dir = OUTPUT_DIR / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    times = [2.0, 6.5, 12.2, 17.8, 21.2, 23.6, 27.2]
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(resolved.as_uri(), wait_until="load")
        page.wait_for_timeout(300)
        for t in times:
            page.evaluate(f"window.renderAt({t})")
            out_jpg = preview_dir / f"preview_{t:04.1f}s.jpg"
            page.screenshot(path=str(out_jpg), type="jpeg", quality=90)
            print("Saved preview:", out_jpg)
        browser.close()


def render_full_video(assets_dir: Path, audio_wav: Path, out_mp4: Path, fps: int = 30, duration: float = 30.0) -> None:
    resolved = build_resolved_html(assets_dir)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    total_frames = int(fps * duration)
    print(f"Rendering {total_frames} frames at {fps}fps (1920x1080) -> {out_mp4}")
    t0 = time.time()

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(fps),
        "-i", "-",
        "-i", str(audio_wav),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(resolved.as_uri(), wait_until="load")
        page.wait_for_timeout(300)

        for i in range(total_frames):
            t = i / fps
            page.evaluate(f"window.renderAt({t:.5f})")
            jpg_bytes = page.screenshot(type="jpeg", quality=93)
            assert proc.stdin is not None
            proc.stdin.write(jpg_bytes)
            if (i + 1) % 150 == 0 or i == total_frames - 1:
                elapsed = time.time() - t0
                print(f"  Frame {i + 1}/{total_frames} ({(i + 1) / total_frames * 100:.0f}%) - {elapsed:.1f}s elapsed", flush=True)

        browser.close()

    assert proc.stdin is not None and proc.stderr is not None
    proc.stdin.close()
    stderr_out = proc.stderr.read().decode("utf-8", errors="replace")
    ret = proc.wait()
    if ret != 0:
        print("FFmpeg error:", stderr_out[-1200:])
        sys.exit(ret)

    size_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"DONE! Video rendered in {time.time() - t0:.1f}s ({size_mb:.2f} MB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Sangdong Green Rescue 30s Korean video ad.")
    parser.add_argument("mode", choices=["preview", "full"], default="full", nargs="?")
    parser.add_argument("--assets-dir", type=Path, default=BASE_DIR / "assets")
    parser.add_argument("--audio", type=Path, default=DEFAULT_AUDIO)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT_MP4)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--duration", type=float, default=30.0)
    args = parser.parse_args()

    if args.mode == "preview":
        render_previews(args.assets_dir)
    else:
        render_full_video(args.assets_dir, args.audio, args.output, fps=args.fps, duration=args.duration)


if __name__ == "__main__":
    main()
