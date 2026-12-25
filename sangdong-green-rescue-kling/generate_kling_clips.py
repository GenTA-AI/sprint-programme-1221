"""Generate 4 live-action 5-second video clips via Kling 2.5 Turbo Pro on fal.ai."""

import argparse
import base64
import concurrent.futures
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_OUT_DIR = BASE_DIR / "output" / "clips"
FAL_MODEL = "fal-ai/kling-video/v2.5-turbo/pro/image-to-video"
FAL_QUEUE_URL = f"https://queue.fal.run/{FAL_MODEL}"

COMMON_NEGATIVE = (
    "blur, distort, low quality, text, letters, subtitles, watermark, logo, "
    "deformed hands, extra fingers, scary, dark horror, flicker, morphing face"
)

SCENES = [
    {
        "name": "clip1_hook",
        "prefix": "kf1_v4_floating_button_clean",
        "prompt": (
            "Cinematic 35mm live-action children's commercial shot. Crouched beside the library flowerbed, "
            "the 8-year-old Korean girl smiles with bright curiosity and reaches her right index finger gently "
            "forward to press the luminous translucent 3D golden floating button hovering in mid-air above the "
            "wiggling earthworm and clear plastic in the soil. As her fingertip touches the glowing golden button, "
            "warm golden sparkles ripple softly outward while the text stays crisp and steady; gentle breeze in the trees."
        ),
    },
    {
        "name": "clip2_gameplay",
        "prefix": "kf2_v2_kiosk_fighting",
        "prompt": (
            "Cinematic 35mm live-action children's commercial shot from the close over-the-shoulder angle behind "
            "the 8-year-old Korean girl at the outdoor library kiosk. Her left fingers actively steer the bottom-left "
            "teal virtual joystick while her right hand enthusiastically taps the bottom-right red attack button. "
            "On the large bright kiosk screen, the cute blue character dashes inside the underground battle arena "
            "unleashing vivid golden combo hit sparks against the gray rock soil monsters; steady natural camera hold."
        ),
    },
    {
        "name": "clip3_mastery",
        "prefix": "kf3_v2_awareness_action",
        "prompt": (
            "Heartwarming cinematic 35mm live-action children's commercial shot bathed in warm afternoon sunlight. "
            "Smiling with proud, caring environmental awareness after playing the game, the 8-year-old Korean girl "
            "gently lifts the crumpled clear plastic scrap completely up out of the flowerbed soil and moves it "
            "neatly toward the gray park recycling bin beside her, leaving the rich flowerbed clean and healthy. "
            "Soft golden sunbeams sway across the curved-glass library and park trees behind her."
        ),
    },
    {
        "name": "clip4_climax",
        "prefix": "kf4_climax_saved",
        "prompt": (
            "Triumphant cinematic 35mm live-action commercial hero shot. Standing in front of the "
            "sunlit curved glass library, the 8-year-old Korean girl beams with joy, holding her "
            "arms raised wide open toward the sky as cheerful songbirds glide gracefully across the "
            "radiant blue sky. Vibrant yellow and pink flowers sway in the golden breeze, sunlight "
            "shimmers across the clear turquoise pond, gentle uplifting camera pull-back."
        ),
    },
]


def image_to_data_uri(img_path: Path, max_width: int = 1280) -> str:
    im = Image.open(img_path).convert("RGB")
    if im.width > max_width:
        ratio = max_width / im.width
        im = im.resize((max_width, int(im.height * ratio)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def fal_request(url: str, api_key: str, payload: dict | None = None, timeout: int = 120) -> dict:
    headers = {
        "Authorization": f"Key {api_key}",
        "Content-Type": "application/json",
    }
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"fal.ai HTTP {e.code} on {url}: {body[:500]}") from e


def download_file(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "sangdong-kling-pipeline/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        dest.write_bytes(resp.read())


def generate_single_clip(scene: dict, assets_dir: Path, out_dir: Path, api_key: str, skip_existing: bool) -> Path:
    name = scene["name"]
    out_mp4 = out_dir / f"{name}.mp4"
    if skip_existing and out_mp4.exists() and out_mp4.stat().st_size > 100_000:
        print(f"[{name}] Skipping (already exists: {out_mp4.name})", flush=True)
        return out_mp4

    matches = sorted(assets_dir.glob(f"{scene['prefix']}*.*"))
    if not matches:
        raise FileNotFoundError(f"Missing keyframe matching '{scene['prefix']}*.*' in {assets_dir}")

    t0 = time.time()
    print(f"[{name}] Encoding {matches[0].name} and submitting to {FAL_MODEL}...", flush=True)
    payload = {
        "prompt": scene["prompt"],
        "image_url": image_to_data_uri(matches[0]),
        "duration": "5",
        "negative_prompt": COMMON_NEGATIVE,
        "cfg_scale": 0.5,
    }
    queued = fal_request(FAL_QUEUE_URL, api_key, payload=payload)
    req_id = queued.get("request_id", "unknown")
    status_url = queued["status_url"]
    response_url = queued["response_url"]
    print(f"[{name}] Queued (request_id={req_id})", flush=True)

    last_status = None
    while True:
        time.sleep(6)
        st = fal_request(status_url, api_key)
        cur = st.get("status")
        if cur != last_status:
            print(f"[{name}] Status: {cur} ({time.time() - t0:.0f}s)", flush=True)
            last_status = cur
        if cur == "COMPLETED":
            break
        if cur in ("FAILED", "CANCELLED"):
            raise RuntimeError(f"[{name}] Kling job failed: {st}")
        if time.time() - t0 > 600:
            raise TimeoutError(f"[{name}] Timed out waiting for Kling clip after 600s")

    result = fal_request(response_url, api_key)
    video_info = result.get("video") or result.get("data", {}).get("video")
    if not video_info or "url" not in video_info:
        raise RuntimeError(f"[{name}] Unexpected result payload: {json.dumps(result)[:500]}")

    download_file(video_info["url"], out_mp4)
    mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"[{name}] Downloaded {out_mp4.name} ({mb:.2f} MB) in {time.time() - t0:.1f}s", flush=True)
    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 4 Kling AI video clips via fal.ai.")
    parser.add_argument("--assets-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    api_key = (os.environ.get("FAL_API") or os.environ.get("FAL_KEY") or "").strip()
    if not api_key:
        print("Error: FAL_API / FAL_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [
            pool.submit(generate_single_clip, scene, args.assets_dir, args.out_dir, api_key, args.skip_existing)
            for scene in SCENES
        ]
        for fut in concurrent.futures.as_completed(futures):
            fut.result()

    print(f"All 4 Kling clips generated successfully in {time.time() - t_start:.1f}s -> {args.out_dir}")


if __name__ == "__main__":
    main()
