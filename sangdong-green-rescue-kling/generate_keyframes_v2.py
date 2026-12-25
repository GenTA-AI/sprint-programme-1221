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


def render_kf1_mission_hook(
    base_img: Path,
    mascot_img: Path,
    out_img: Path,
    scratch_html: Path,
) -> None:
    """Composite an authentic kindy.kr Bookscape mission-hook HUD onto the live-action discovery shot:
    - Subtle AR discovery ping (`발견 01 · 비닐 조각`) locking onto the spotted earthworm & plastic
    - Exact website bottom dialogue bar (`핸썹` + `어라? 여기에 무슨 일이? 새로운 토양 미션을 발견했어!` + `이 이야기로 출동! ↗`)
    """
    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: "Noto Sans CJK KR", sans-serif;
    position: relative; background: #102A24;
  }}
  /* Shift live-action photo gently upward so worm, plastic, and pointing hand sit cleanly above bottom bar */
  .bg {{
    position: absolute;
    left: 0; top: -112px;
    width: 1920px; height: 1080px;
    object-fit: cover;
  }}
  .vignette {{
    position: absolute; inset: 0;
    background: linear-gradient(180deg, rgba(8,28,22,0.16) 0%, transparent 25%, transparent 74%, rgba(8,28,22,0.28) 100%);
    pointer-events: none;
  }}

  /* Top-left subtle website mission breadcrumb (matches Screenshot 2 header) */
  .top-tag {{
    position: absolute;
    left: 48px; top: 38px;
    display: inline-flex; align-items: center; gap: 12px;
    padding: 10px 24px;
    border-radius: 14px;
    background: rgba(250, 248, 240, 0.90);
    border: 2.5px solid rgba(15, 61, 54, 0.25);
    box-shadow: 0 10px 26px rgba(10, 36, 30, 0.22);
    color: #0F3D36;
    font-size: 23px;
    font-weight: 900;
    letter-spacing: -0.02em;
  }}
  .top-dot {{
    width: 13px; height: 13px; border-radius: 50%;
    background: #F5A623;
    box-shadow: 0 0 0 4px rgba(245, 166, 35, 0.28);
  }}

  /* Glowing AR Discovery Target Reticle directly around the spotted earthworm & plastic in the soil */
  .target-ring-outer {{
    position: absolute;
    left: 775px; top: 806px;
    width: 330px; height: 126px;
    margin-left: -165px; margin-top: -63px;
    border-radius: 50%;
    border: 3.5px dashed rgba(255, 224, 84, 0.95);
    box-shadow: 0 0 30px rgba(255, 224, 84, 0.55), inset 0 0 22px rgba(255, 224, 84, 0.16);
    pointer-events: none;
  }}
  .target-ring-inner {{
    position: absolute;
    left: 775px; top: 806px;
    width: 244px; height: 84px;
    margin-left: -122px; margin-top: -42px;
    border-radius: 50%;
    border: 2.5px solid rgba(255, 255, 255, 0.85);
    pointer-events: none;
  }}
  .target-stem {{
    position: absolute;
    left: 650px; top: 616px;
    width: 120px; height: 140px;
    pointer-events: none;
  }}
  /* Crisp website-style Discovery Pin (`발견 01 · 비닐 조각`) modeled directly on Screenshot 2 */
  .discovery-pin {{
    position: absolute;
    left: 338px; top: 534px;
    display: flex; align-items: center; gap: 14px;
    padding: 13px 24px 13px 16px;
    border-radius: 16px;
    background: rgba(250, 248, 240, 0.95);
    border: 3px solid #0F3D36;
    box-shadow: 0 16px 36px rgba(8, 32, 26, 0.34);
  }}
  .pin-num {{
    padding: 6px 14px;
    border-radius: 10px;
    background: #FFFFFF;
    border: 2px solid #CBD5E1;
    color: #0F3D36;
    font-size: 21px;
    font-weight: 900;
    white-space: nowrap;
  }}
  .pin-text {{
    display: flex; flex-direction: column; gap: 2px;
  }}
  .pin-title {{
    font-size: 28px;
    font-weight: 900;
    color: #0F3D36;
    letter-spacing: -0.02em;
    line-height: 1.15;
  }}
  .pin-sub {{
    font-size: 19px;
    font-weight: 700;
    color: #3E635B;
  }}

  /* Exact authentic kindy.kr Bookscape bottom Handsup dialogue bar (from Screenshot 1) */
  .site-bar {{
    position: absolute;
    left: 0; right: 0; bottom: 0;
    height: 158px;
    background: #FFFFFF;
    border-top: 6px solid #0284C7;
    box-shadow: 0 -14px 40px rgba(8, 32, 26, 0.28);
    display: flex;
    align-items: center;
    padding: 0 56px 0 326px;
    gap: 28px;
    z-index: 20;
  }}
  .handsup-pop {{
    position: absolute;
    left: 52px;
    bottom: 6px;
    width: 248px;
    height: 248px;
    object-fit: contain;
    z-index: 25;
    filter: drop-shadow(0 6px 14px rgba(8, 32, 26, 0.18));
  }}
  .speaker-badge {{
    flex-shrink: 0;
    padding: 16px 28px;
    border-radius: 18px;
    background: #F5B700;
    color: #0F3D36;
    font-size: 36px;
    font-weight: 900;
    letter-spacing: -0.02em;
    box-shadow: 0 4px 12px rgba(245, 183, 0, 0.28);
  }}
  .dialogue-text {{
    flex: 1;
    font-size: 40px;
    font-weight: 800;
    color: #0F3D36;
    letter-spacing: -0.03em;
    line-height: 1.25;
  }}
  .dialogue-text .accent {{
    color: #0E7C5B;
    font-weight: 900;
  }}
  .mission-go {{
    flex-shrink: 0;
    padding: 20px 36px;
    border-radius: 18px;
    background: #F5B700;
    color: #0F3D36;
    font-size: 32px;
    font-weight: 900;
    letter-spacing: -0.02em;
    box-shadow: 0 8px 20px rgba(245, 183, 0, 0.35);
    white-space: nowrap;
  }}
</style>
</head>
<body>
  <img class="bg" src="{base_img.resolve().as_uri()}" />
  <div class="vignette"></div>

  <!-- Subtle top website mission label -->
  <div class="top-tag">
    <div class="top-dot"></div>
    <span>토양 미션 · 흙 속 오염 물리치기</span>
  </div>

  <!-- AR target reticle on the spotted earthworm & buried plastic -->
  <div class="target-ring-outer"></div>
  <div class="target-ring-inner"></div>
  <svg class="target-stem" viewBox="0 0 110 145" fill="none">
    <path d="M 10 10 L 62 72 L 94 128" stroke="#FFE054" stroke-width="4" stroke-linecap="round" stroke-dasharray="8 7" />
    <circle cx="94" cy="128" r="7" fill="#FFE054" />
  </svg>
  <div class="discovery-pin">
    <div class="pin-num">발견 01</div>
    <div class="pin-text">
      <div class="pin-title">비닐 조각</div>
      <div class="pin-sub">지렁이의 돌아가는 길</div>
    </div>
  </div>

  <!-- Exact kindy.kr Handsup bottom mission dialogue bar -->
  <img class="handsup-pop" src="{mascot_img.resolve().as_uri()}" />
  <div class="site-bar">
    <div class="speaker-badge">핸썹</div>
    <div class="dialogue-text">어라? 여기에 무슨 일이? <span class="accent">새 토양 미션</span>을 발견했어!</div>
    <div class="mission-go">이 이야기로 출동! ↗</div>
  </div>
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
    parser = argparse.ArgumentParser(description="Generate revised Keyframe 1 (mission hook) & Keyframe 2 (kiosk fighting game).")
    parser.add_argument("--kf1-ref", type=Path, required=True)
    parser.add_argument("--kf2-ref", type=Path, required=True)
    parser.add_argument("--game-screenshot", type=Path, required=True)
    parser.add_argument("--mascot", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--skip-kf1-base", action="store_true")
    parser.add_argument("--skip-kf2", action="store_true")
    args = parser.parse_args()

    api_key = (os.environ.get("FAL_API") or os.environ.get("FAL_KEY") or "").strip()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    kf1_base = args.out_dir / "kf1_v2_pointing_base.jpg"
    kf1_final = args.out_dir / "kf1_v3_mission_hook.jpg"
    kf2_final = args.out_dir / "kf2_v2_kiosk_fighting.jpg"

    prompt_kf1 = (
        "Edit this exact photo keeping the exact same 8-year-old Korean girl (half-ponytail with yellow hairclip, "
        "mint-green zip hoodie over white t-shirt, blue jeans) and the exact same modern curved-glass public library "
        "and flowerbed setting, but make her pose much more lively, expressive, and dynamic: she leans forward excitedly "
        "on the right side of the frame with an animated curious 'aha!' smile, extending her right hand to point clearly "
        "down at the wiggling reddish earthworm turning around the crumpled piece of clear plastic in the dark flowerbed soil. "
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
            if not api_key:
                raise RuntimeError("FAL_API / FAL_KEY is required when generating kf1_base")
            futures.append(pool.submit(call_nano_banana_edit, api_key, prompt_kf1, [args.kf1_ref], kf1_base))
        if not (args.skip_kf2 and kf2_final.exists()):
            if not api_key:
                raise RuntimeError("FAL_API / FAL_KEY is required when generating kf2")
            futures.append(pool.submit(call_nano_banana_edit, api_key, prompt_kf2, [args.kf1_ref, args.game_screenshot], kf2_final))
        for fut in futures:
            fut.result()

    scratch_html = args.out_dir / "scratch" / "kf1_v3_mission_hook.html"
    scratch_html.parent.mkdir(parents=True, exist_ok=True)
    render_kf1_mission_hook(kf1_base, args.mascot, kf1_final, scratch_html)


if __name__ == "__main__":
    main()
