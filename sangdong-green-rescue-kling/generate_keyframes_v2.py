"""Generate revised Keyframe 1 (dynamic pointing + website educational bubbles) and
Keyframe 2 (shifted kiosk camera showing real website fighting game + active two-hand controls).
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
from playwright.sync_api import sync_playwright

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


def render_kf1_with_website_bubbles(base_img: Path, out_img: Path, scratch_html: Path) -> None:
    """Overlay crisp, website-authentic Korean educational discovery bubbles popping up from the soil."""
    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: "Noto Sans CJK KR", sans-serif;
    position: relative; background: #1A241E;
  }}
  .bg {{
    position: absolute; inset: 0;
    width: 1920px; height: 1080px;
    object-fit: cover;
  }}
  /* Subtle warm sunlight & depth polish */
  .vignette {{
    position: absolute; inset: 0;
    background: radial-gradient(ellipse 85% 85% at 50% 50%, transparent 62%, rgba(12, 24, 18, 0.28) 100%);
    pointer-events: none;
  }}
  /* Website-styled Bookscape educational discovery bubbles popping up from the worm/soil */
  .bubble {{
    position: absolute;
    background: rgba(250, 248, 240, 0.96);
    border: 4px solid #147D56;
    border-radius: 30px;
    padding: 20px 30px;
    box-shadow: 0 18px 40px rgba(10, 38, 30, 0.28), 0 0 0 5px rgba(255, 255, 255, 0.45);
    color: #0F3D36;
  }}
  .bubble-1 {{
    left: 118px;
    top: 418px;
    max-width: 650px;
    transform: rotate(-1.5deg);
  }}
  .bubble-1::after {{
    content: "";
    position: absolute;
    left: 245px;
    bottom: -24px;
    width: 0; height: 0;
    border-left: 18px solid transparent;
    border-right: 18px solid transparent;
    border-top: 24px solid #147D56;
  }}
  .bubble-1::before {{
    content: "";
    position: absolute;
    left: 249px;
    bottom: -18px;
    width: 0; height: 0;
    border-left: 14px solid transparent;
    border-right: 14px solid transparent;
    border-top: 19px solid rgba(250, 248, 240, 0.96);
    z-index: 2;
  }}
  .tag-amber {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 16px;
    border-radius: 999px;
    background: #FFF0C2;
    border: 2px solid #E5A100;
    color: #8A5B00;
    font-size: 21px;
    font-weight: 900;
    margin-bottom: 10px;
  }}
  .b-title {{
    font-size: 36px;
    font-weight: 900;
    line-height: 1.25;
    letter-spacing: -0.02em;
    color: #0F3D36;
  }}
  .b-title .em {{ color: #D97706; }}

  .bubble-2 {{
    left: 68px;
    top: 174px;
    max-width: 620px;
    border-color: #E5A100;
    background: rgba(255, 251, 236, 0.96);
    transform: rotate(1.4deg);
  }}
  .b2-text {{
    font-size: 31px;
    font-weight: 900;
    line-height: 1.32;
    letter-spacing: -0.02em;
    color: #163B34;
  }}
  .b2-sub {{
    margin-top: 6px;
    font-size: 22px;
    font-weight: 700;
    color: #2B6B58;
  }}

  .bubble-3 {{
    position: absolute;
    left: 468px;
    top: 636px;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 13px 26px;
    border-radius: 26px;
    border: 3.5px solid #22A861;
    background: rgba(236, 253, 243, 0.96);
    color: #0F4D34;
    font-size: 25px;
    font-weight: 900;
    box-shadow: 0 14px 30px rgba(10, 48, 34, 0.25);
    transform: rotate(2deg);
  }}
  /* Small rising sparkle dots linking soil -> educational bubbles */
  .sparkle {{
    position: absolute;
    border-radius: 50%;
    background: #FFE26A;
    box-shadow: 0 0 18px rgba(255, 226, 106, 0.95);
  }}
</style>
</head>
<body>
  <img class="bg" src="{base_img.resolve().as_uri()}" />
  <div class="vignette"></div>

  <!-- Rising dots from soil to bubbles -->
  <div class="sparkle" style="left:450px; top:760px; width:16px; height:16px;"></div>
  <div class="sparkle" style="left:415px; top:712px; width:20px; height:20px; background:#6EE7B7;"></div>
  <div class="sparkle" style="left:386px; top:662px; width:14px; height:14px;"></div>

  <!-- Website Educational Bubble 2 (Why it matters — directly from site's 발견 01) -->
  <div class="bubble bubble-2">
    <div class="b2-text">💡 비닐은 흙에 묻어도 금방 없어지지 않아!</div>
    <div class="b2-sub">눈에 안 보여도 흙 속에 그대로 남아 있어요</div>
  </div>

  <!-- Website Educational Bubble 1 (Direct site question over earthworm) -->
  <div class="bubble bubble-1">
    <div class="tag-amber">🌱 토양 · 발견 01 · 비닐 조각</div>
    <div class="b-title">“어? 지렁이가 왜 자꾸 <span class="em">돌아갈까?</span>”</div>
  </div>

  <!-- Curiosity prompt bubble -->
  <div class="bubble-3">❓ 왜 문제가 될까?</div>
</body>
</html>"""
    scratch_html.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        page = b.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(scratch_html.resolve().as_uri(), wait_until="load")
        page.wait_for_timeout(200)
        page.screenshot(path=str(out_img), type="jpeg", quality=95)
        b.close()
    print(f"Saved {out_img.name} ({out_img.stat().st_size // 1024} KB)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate revised Keyframe 1 & Keyframe 2.")
    parser.add_argument("--kf1-ref", type=Path, required=True)
    parser.add_argument("--kf2-ref", type=Path, required=True)
    parser.add_argument("--game-screenshot", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--skip-kf1-base", action="store_true")
    args = parser.parse_args()

    api_key = (os.environ.get("FAL_API") or os.environ.get("FAL_KEY") or "").strip()
    if not api_key:
        print("Error: FAL_API / FAL_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    kf1_base = args.out_dir / "kf1_v2_pointing_base.jpg"
    kf1_final = args.out_dir / "kf1_v2_worm_bubbles.jpg"
    kf2_final = args.out_dir / "kf2_v2_kiosk_fighting.jpg"

    prompt_kf1 = (
        "Edit this exact photo keeping the exact same 8-year-old Korean girl (half-ponytail with yellow hairclip, "
        "mint-green zip hoodie over white t-shirt, blue jeans) and the exact same modern curved-glass public library "
        "and flowerbed setting, but make her pose much more lively, expressive, and dynamic: she leans forward excitedly "
        "on the right side of the frame with an animated curious 'aha!' smile, extending her right hand to point clearly "
        "down at the wiggling reddish earthworm turning around the crumpled piece of clear plastic in the dark flowerbed soil. "
        "Keep clean open space on the upper-left and mid-left area above the soil and worm for floating educational bubbles. "
        "Natural 35mm cinema live-action photo, crisp shallow depth of field, absolutely no text, no watermarks."
    )

    prompt_kf2 = (
        "Cinematic 35mm live-action commercial shot from a close over-the-shoulder angle looking past the left shoulder "
        "of the exact same 8-year-old Korean girl from the first image (dark half-ponytail with yellow hairclip, "
        "mint-green zip hoodie, joyful focused cheek visible in three-quarter profile on the left third of the frame) "
        "directly toward a large modern outdoor touchscreen kiosk in front of the curved-glass public library. "
        "The angled touchscreen kiosk fills 65 percent of the center-right frame and clearly faces the camera, displaying "
        "the EXACT 3D fighting game from the second reference image: dark octagonal underground soil battle arena, cute "
        "blue hand-hooded character in yellow shirt fighting three gray rock toxic monsters inside a glowing orange ring "
        "with bright golden impact sparks bursting from a combo hit, the teal virtual joystick panel with yellow circle "
        "at the bottom-left of the screen, and the red, yellow, and blue combat buttons at the bottom-right of the screen. "
        "Her hands are purposefully playing the game: her left thumb presses directly on the bottom-left yellow joystick "
        "circle to steer, while her right index finger taps directly on the bottom-right red attack button. "
        "Warm afternoon sunlight, curved-glass library and lush park softly blurred in the upper background, photorealistic cinema look."
    )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = []
        if not (args.skip_kf1_base and kf1_base.exists()):
            futures.append(pool.submit(call_nano_banana_edit, api_key, prompt_kf1, [args.kf1_ref], kf1_base))
        # Pass kf1_ref (protagonist + library identity without locking to old wide side-angle kiosk framing) + game_screenshot
        futures.append(pool.submit(call_nano_banana_edit, api_key, prompt_kf2, [args.kf1_ref, args.game_screenshot], kf2_final))
        for fut in futures:
            fut.result()

    scratch_html = args.out_dir / "scratch" / "kf1_v2_bubbles.html"
    scratch_html.parent.mkdir(parents=True, exist_ok=True)
    render_kf1_with_website_bubbles(kf1_base, kf1_final, scratch_html)


if __name__ == "__main__":
    main()
