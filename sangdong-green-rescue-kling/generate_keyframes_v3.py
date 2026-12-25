"""Generate diegetic live-action keyframes without flat 2D UI boxes:
- KF1 (v4): Child reaches out to press a magical glowing 3D floating '이 이야기로 출동!' button hovering in front of her above the earthworm & buried plastic.
- KF3 (v2): Returning from the kiosk game with newfound environmental awareness, she gently lifts the plastic scrap out of the soil to clear the earthworm's path beside a park bin.
"""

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

FAL_EDIT_URL = "https://fal.run/fal-ai/nano-banana/edit"


def encode_data_uri(img_path: Path, max_width: int = 1280) -> str:
    im = Image.open(img_path).convert("RGB")
    if im.width > max_width:
        ratio = max_width / im.width
        im = im.resize((max_width, int(im.height * ratio)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=93)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def call_nano_banana_edit(api_key: str, prompt: str, image_paths: list[Path], out_path: Path) -> Path:
    t0 = time.time()
    payload = {
        "prompt": prompt,
        "image_urls": [encode_data_uri(p) for p in image_paths],
        "aspect_ratio": "16:9",
        "output_format": "jpeg",
    }
    headers = {
        "Authorization": f"Key {api_key}",
        "Content-Type": "application/json",
    }
    req = urllib.request.Request(
        FAL_EDIT_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"fal.ai edit HTTP {e.code}: {body[:500]}") from e

    images = data.get("images") or data.get("data", {}).get("images")
    if not images or "url" not in images[0]:
        raise RuntimeError(f"Unexpected fal.ai edit output: {json.dumps(data)[:500]}")

    img_req = urllib.request.Request(images[0]["url"], headers={"User-Agent": "sangdong-kling/1.0"})
    with urllib.request.urlopen(img_req, timeout=120) as resp:
        out_path.write_bytes(resp.read())

    print(f"Saved {out_path.name} ({out_path.stat().st_size // 1024} KB) in {time.time() - t0:.1f}s", flush=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate diegetic KF1 (floating button) and KF3 (awareness action).")
    parser.add_argument("--kf1-ref", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    api_key = (os.environ.get("FAL_API") or os.environ.get("FAL_KEY") or "").strip()
    if not api_key:
        print("Error: FAL_API / FAL_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    kf1_out = args.out_dir / "kf1_v4_floating_button.jpg"
    kf3_out = args.out_dir / "kf3_v2_awareness_action.jpg"

    prompt_kf1 = (
        "Edit this exact live-action 35mm commercial still keeping the exact same 8-year-old Korean girl "
        "(half-ponytail with small yellow hairclip, mint-green zip hoodie over white t-shirt, blue jeans) "
        "and the exact same modern curved-glass Korean public library and flowerbed with the reddish earthworm "
        "and crumpled clear plastic scrap in the dark soil. "
        "Make it a magical, immersive AR-in-real-life hook moment: floating right in mid-air in the open space "
        "between the girl and the earthworm in the flowerbed is a single luminous, translucent 3D holographic "
        "golden-yellow glowing button in perspective reading clearly in crisp dark-teal Korean lettering "
        "'이 이야기로 출동!' with a small upward-right arrow, surrounded by soft floating golden light dust and "
        "casting a subtle warm golden glow onto the girl's delighted curious face and outstretched right index finger "
        "as she reaches forward to press the floating button in mid-air. "
        "No flat 2D screen overlays, no top banners, no bottom bars, no extra UI boxes anywhere else—only that one "
        "magical glowing floating button integrated physically with real depth of field and light inside the 35mm live-action scene."
    )

    prompt_kf3 = (
        "Edit this exact live-action 35mm commercial still keeping the exact same 8-year-old Korean girl "
        "(half-ponytail with small yellow hairclip, mint-green zip hoodie over white t-shirt, blue jeans) "
        "at the exact same flowerbed outside the modern curved-glass public library, now bathed in brighter, "
        "warmer clearing afternoon sunlight showing real-world environmental awareness after playing the eco-game: "
        "With a warm, proud, caring smile of newfound understanding, she carefully lifts the crumpled clear plastic "
        "scrap up out of the flowerbed soil with her right hand to drop it neatly into a small clean park recycling "
        "bin placed right beside the flowerbed edge, freeing the dark rich soil where the tiny reddish earthworm "
        "now crawls safely beside a healthy sprouting green plant and fresh blooming yellow flowers. "
        "Warm golden sunbeams filtering through the library trees, shallow 35mm depth of field, authentic heartfelt "
        "child-led environmental care, absolutely no text, no UI boxes, no overlays, no watermarks."
    )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(call_nano_banana_edit, api_key, prompt_kf1, [args.kf1_ref], kf1_out)
        f3 = pool.submit(call_nano_banana_edit, api_key, prompt_kf3, [args.kf1_ref], kf3_out)
        f1.result()
        f3.result()


if __name__ == "__main__":
    main()
