"""Generate a 20-second Korean voiceover, cheerful BGM, and playful SFX soundtrack."""

import asyncio
import math
import struct
import subprocess
import wave
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
AUDIO_DIR = BASE_DIR / "output" / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

VO_LINES = [
    # (filename, start_sec, voice, rate, pitch, text)
    ("vo_1_hook.mp3", 0.10, "ko-KR-SunHiNeural", "+14%", "+2Hz", "도서관 앞 공원, 작은 문제가 숨어 있어."),
    ("vo_2_play.mp3", 3.60, "ko-KR-SunHiNeural", "+12%", "+4Hz", "직접 게임에 도전하며 원인을 깨달아요!"),
    ("vo_3_learn.mp3", 8.40, "ko-KR-SunHiNeural", "+12%", "+4Hz", "흙·물·공기·자원순환까지, 놀이가 습관으로!"),
    ("vo_4_climax.mp3", 13.30, "ko-KR-SunHiNeural", "+10%", "+5Hz", "우리 손으로 되살린 초록 공원!"),
    ("vo_5_cta.mp3", 16.20, "ko-KR-SunHiNeural", "+18%", "+11Hz", "다음 구조대원은 너야! 상동도서관 앞에서 같이 게임하자!"),
]


async def gen_tts() -> None:
    import edge_tts

    for fname, _start_s, voice, rate, pitch, text in VO_LINES:
        out_path = AUDIO_DIR / fname
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
        await comm.save(str(out_path))


def get_duration(path: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


def midi_to_hz(m: int) -> float:
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synthesize_bgm_and_sfx(out_wav: Path) -> None:
    sr = 44100
    dur = 20.0
    n = int(sr * dur)
    left = [0.0] * n
    right = [0.0] * n

    def add_tone(start, length, freq, amp, pan=0.0, instrument="marimba"):
        i0 = max(0, int(start * sr))
        i1 = min(n, int((start + length) * sr))
        if i1 <= i0:
            return
        g_l = amp * math.cos((pan + 1.0) * math.pi * 0.25)
        g_r = amp * math.sin((pan + 1.0) * math.pi * 0.25)
        w = 2.0 * math.pi * freq
        for i in range(i0, i1):
            t = (i - i0) / sr
            if instrument == "marimba":
                env = min(1.0, t / 0.006) * math.exp(-t * 6.5)
                val = math.sin(w * t) + 0.28 * math.sin(4.0 * w * t) * math.exp(-t * 16.0)
            elif instrument == "celesta":
                env = min(1.0, t / 0.008) * math.exp(-t * 3.8)
                val = math.sin(w * t) + 0.35 * math.sin(2.0 * w * t) * math.exp(-t * 6.0) + 0.15 * math.sin(3.0 * w * t) * math.exp(-t * 10.0)
            elif instrument == "bass":
                env = min(1.0, t / 0.015) * math.exp(-t * 3.5)
                val = math.sin(w * t) + 0.3 * math.sin(2.0 * w * t) * math.exp(-t * 6.0)
            elif instrument == "pad":
                attack = min(1.0, t / 0.30)
                rel = min(1.0, (length - t) / 0.30) if t > length - 0.30 else 1.0
                env = attack * max(0.0, rel)
                val = 0.65 * math.sin(w * t) + 0.25 * math.sin(2.0 * w * t) + 0.1 * math.sin(3.0 * w * t)
            else:  # chime
                env = min(1.0, t / 0.004) * math.exp(-t * 3.0)
                val = math.sin(w * t) + 0.4 * math.sin(2.0 * w * t) + 0.2 * math.sin(2.76 * w * t) * math.exp(-t * 9.0)
            s = val * env
            left[i] += s * g_l
            right[i] += s * g_r

    def add_pop(start, f0, f1, length, amp, pan=0.0):
        i0 = max(0, int(start * sr))
        i1 = min(n, int((start + length) * sr))
        g_l = amp * math.cos((pan + 1.0) * math.pi * 0.25)
        g_r = amp * math.sin((pan + 1.0) * math.pi * 0.25)
        phase = 0.0
        for i in range(i0, i1):
            u = (i - i0) / max(1, (i1 - i0))
            f = f0 + (f1 - f0) * (u ** 0.7)
            phase += 2.0 * math.pi * f / sr
            env = math.sin(math.pi * u) * (1.0 - 0.4 * u)
            s = math.sin(phase) * env
            left[i] += s * g_l
            right[i] += s * g_r

    def add_shaker(start, amp=0.034, pan=0.25):
        i0 = max(0, int(start * sr))
        i1 = min(n, int((start + 0.045) * sr))
        g_l = amp * math.cos((pan + 1.0) * math.pi * 0.25)
        g_r = amp * math.sin((pan + 1.0) * math.pi * 0.25)
        seed = int(start * 10000) + 12345
        for i in range(i0, i1):
            t = (i - i0) / sr
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            noise = (seed / 0x3FFFFFFF) - 1.0
            env = min(1.0, t / 0.005) * math.exp(-t * 70.0)
            s = noise * env
            left[i] += s * g_l
            right[i] += s * g_r

    def add_kick(start, amp=0.12):
        i0 = max(0, int(start * sr))
        i1 = min(n, int((start + 0.14) * sr))
        phase = 0.0
        for i in range(i0, i1):
            t = (i - i0) / sr
            f = 130.0 * math.exp(-t * 28.0) + 48.0
            phase += 2.0 * math.pi * f / sr
            env = math.exp(-t * 18.0)
            s = math.sin(phase) * env * amp
            left[i] += s
            right[i] += s

    # 0.0 - 3.5s Hook: gentle curious celesta
    for st, midi in [(0.0, 72), (0.5, 76), (1.0, 79), (1.5, 76), (2.0, 69), (2.5, 72), (3.0, 74)]:
        add_tone(st, 0.85, midi_to_hz(midi), 0.10, pan=-0.2 if st % 1.0 == 0 else 0.2, instrument="celesta")

    # 3.5s Transition chime into Rising Action
    add_tone(3.45, 0.7, midi_to_hz(84), 0.18, pan=0.0, instrument="chime")
    for k, m in enumerate([72, 76, 79, 84]):
        add_tone(3.45 + k * 0.05, 0.45, midi_to_hz(m), 0.10, pan=-0.3 + k * 0.2, instrument="celesta")

    # 3.5 - 16.5s Rising Action + Climax groove (120 BPM)
    chords = [
        (3.5, [60, 64, 67], 48),       # C
        (5.5, [59, 62, 67], 43),       # G
        (7.5, [60, 64, 69], 45),       # Am
        (9.5, [60, 65, 69], 41),       # F
        (11.5, [59, 62, 67], 43),      # G
        (13.5, [60, 64, 67, 72], 48),  # C! (Climax lift)
        (15.0, [60, 65, 69, 72], 41),  # F
    ]
    for idx, (st, notes, bass_m) in enumerate(chords):
        bar_len = (chords[idx + 1][0] - st) if idx + 1 < len(chords) else 1.5
        pad_amp = 0.055 if st < 13.5 else 0.08
        for nm in notes:
            add_tone(st, bar_len + 0.15, midi_to_hz(nm), pad_amp, pan=0.0, instrument="pad")
        add_tone(st, 0.5, midi_to_hz(bass_m), 0.15, pan=0.0, instrument="bass")
        if bar_len >= 1.5:
            add_tone(st + 1.0, 0.5, midi_to_hz(bass_m + 7), 0.12, pan=0.0, instrument="bass")

    melody = [
        (4.0, 76), (4.5, 79), (5.0, 84), (5.5, 83), (6.0, 79), (6.5, 74), (7.0, 79),
        (7.5, 81), (8.0, 76), (8.5, 72), (9.0, 76),
        (9.5, 77), (10.0, 81), (10.5, 84), (11.0, 81),
        (11.5, 79), (12.0, 83), (12.5, 86), (13.0, 83),
        (13.5, 84), (14.0, 88), (14.5, 91), (15.0, 89), (15.5, 84), (16.0, 88),
    ]
    for st, midi in melody:
        add_tone(st, 0.45, midi_to_hz(midi), 0.13, pan=0.25 if int(st * 2) % 2 == 0 else -0.25, instrument="marimba")

    t = 3.5
    while t < 16.5:
        add_kick(t, 0.11 if t < 13.5 else 0.14)
        add_shaker(t + 0.25, 0.032, pan=0.3)
        add_shaker(t + 0.50, 0.048, pan=-0.3)
        add_shaker(t + 0.75, 0.032, pan=0.3)
        t += 1.0

    # Badge unlock pops in Rising Action 2 (9.0 - 11.5s)
    add_pop(9.2, 620, 1480, 0.09, 0.14, pan=-0.25)
    add_pop(10.4, 740, 1720, 0.09, 0.14, pan=0.25)

    # Climax birdsong & sparkle at 13.5s
    for k, m in enumerate([72, 76, 79, 84, 88, 96]):
        add_tone(13.50 + k * 0.055, 0.9, midi_to_hz(m), 0.14, pan=-0.35 + k * 0.14, instrument="chime")
    add_pop(14.15, 2200, 3400, 0.09, 0.09, pan=0.4)
    add_pop(14.32, 2400, 3750, 0.10, 0.09, pan=0.45)

    # 16.5s HIGH-FIVE SPARKLE BURST + Bright Finale (16.5 - 20.0s)
    add_pop(16.50, 480, 1800, 0.11, 0.18, pan=0.15)
    for k, m in enumerate([84, 88, 91, 96]):
        add_tone(16.52 + k * 0.05, 1.3, midi_to_hz(m), 0.16, pan=-0.2 + k * 0.15, instrument="chime")
    for nm in [60, 64, 67, 74, 76]:
        add_tone(16.5, 3.3, midi_to_hz(nm), 0.068, pan=0.0, instrument="pad")
    add_tone(16.5, 0.9, midi_to_hz(48), 0.16, pan=0.0, instrument="bass")

    # Gentle fade out 19.0 -> 20.0s
    fade_start = int(19.0 * sr)
    for i in range(fade_start, n):
        f = max(0.0, (n - i) / (n - fade_start))
        left[i] *= f
        right[i] *= f

    peak = max(max(abs(x) for x in left), max(abs(x) for x in right), 1e-6)
    scale = 0.78 / peak

    with wave.open(str(out_wav), "w") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        buf = bytearray()
        for l_val, r_val in zip(left, right):
            il = max(-32767, min(32767, int(l_val * scale * 32767)))
            ir = max(-32767, min(32767, int(r_val * scale * 32767)))
            buf.extend(struct.pack("<hh", il, ir))
        wf.writeframes(buf)


def mix_final_audio(bgm_wav: Path, out_wav: Path) -> None:
    inputs = ["-i", str(bgm_wav)]
    filter_parts = ["[0:a]volume=0.44[bgm]"]
    mix_labels = ["[bgm]"]
    for idx, (fname, start_s, *_rest) in enumerate(VO_LINES, start=1):
        p = AUDIO_DIR / fname
        d = get_duration(p)
        print(f"  {fname}: start={start_s:.2f}s, dur={d:.2f}s, end={start_s + d:.2f}s")
        inputs.extend(["-i", str(p)])
        ms = int(start_s * 1000)
        filter_parts.append(
            f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.55,adelay={ms}|{ms}[v{idx}]"
        )
        mix_labels.append(f"[v{idx}]")
    filter_parts.append(
        "".join(mix_labels)
        + f"amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
        + "alimiter=limit=0.92,atrim=0:20.0[out]"
    )
    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[out]", "-ar", "44100", "-ac", "2", str(out_wav),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


if __name__ == "__main__":
    print("1. Generating 20s Korean neural voiceover...")
    asyncio.run(gen_tts())
    print("2. Synthesizing 20s cheerful BGM + SFX...")
    bgm_path = AUDIO_DIR / "bgm_sfx_20s.wav"
    synthesize_bgm_and_sfx(bgm_path)
    print("3. Mixing final 20.0s soundtrack...")
    final_wav = AUDIO_DIR / "soundtrack_20s.wav"
    mix_final_audio(bgm_path, final_wav)
    print(f"DONE! Final audio duration: {get_duration(final_wav):.2f}s ({final_wav})")
