"""Generate a 30-second Korean voiceover, original cheerful BGM, and playful SFX soundtrack."""

import asyncio
import math
import os
import struct
import subprocess
import wave
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
AUDIO_DIR = BASE_DIR / "output" / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

VO_LINES = [
    # (filename, start_sec, voice, rate, pitch, text)
    ("vo_1.mp3", 0.15, "ko-KR-SunHiNeural", "+10%", "+2Hz", "색을 잃은 우리 공원, 초록을 돌려줄 수 있을까?"),
    ("vo_2.mp3", 5.20, "ko-KR-SunHiNeural", "+10%", "+4Hz", "작은 터치 하나로, 핸썹과 모험이 시작돼요!"),
    ("vo_3.mp3", 10.25, "ko-KR-SunHiNeural", "+8%", "+4Hz", "하늘은 더 맑게, 연못은 더 깨끗하게!"),
    ("vo_4.mp3", 15.20, "ko-KR-SunHiNeural", "+10%", "+4Hz", "물과 흙, 나무와 자원까지 우리 손으로 지켜요!"),
    ("vo_5.mp3", 20.20, "ko-KR-SunHiNeural", "+12%", "+3Hz", "모두의 참여가 모여, 초록 공원이 완성돼요."),
    ("vo_6.mp3", 25.15, "ko-KR-SunHiNeural", "+14%", "+9Hz", "상동도서관 앞 핸썹과 초록 구조대, 지금 터치해 보세요!"),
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
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def midi_to_hz(midi_note: int) -> float:
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def synthesize_bgm_and_sfx(out_wav: Path) -> None:
    sr = 44100
    dur = 30.0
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
        two_pi_f = 2.0 * math.pi * freq
        for i in range(i0, i1):
            t = (i - i0) / sr
            if instrument == "marimba":
                env = min(1.0, t / 0.006) * math.exp(-t * 6.5)
                val = math.sin(two_pi_f * t) + 0.28 * math.sin(4.0 * two_pi_f * t) * math.exp(-t * 16.0)
            elif instrument == "celesta":
                env = min(1.0, t / 0.008) * math.exp(-t * 3.8)
                val = (
                    math.sin(two_pi_f * t)
                    + 0.35 * math.sin(2.0 * two_pi_f * t) * math.exp(-t * 6.0)
                    + 0.15 * math.sin(3.0 * two_pi_f * t) * math.exp(-t * 10.0)
                )
            elif instrument == "bass":
                env = min(1.0, t / 0.015) * math.exp(-t * 3.5)
                val = math.sin(two_pi_f * t) + 0.3 * math.sin(2.0 * two_pi_f * t) * math.exp(-t * 6.0)
            elif instrument == "pad":
                attack = min(1.0, t / 0.35)
                rel = min(1.0, (length - t) / 0.35) if t > length - 0.35 else 1.0
                env = attack * max(0.0, rel)
                val = 0.65 * math.sin(two_pi_f * t) + 0.25 * math.sin(2.0 * two_pi_f * t) + 0.1 * math.sin(3.0 * two_pi_f * t)
            elif instrument == "chime":
                env = min(1.0, t / 0.004) * math.exp(-t * 3.0)
                val = (
                    math.sin(two_pi_f * t)
                    + 0.4 * math.sin(2.0 * two_pi_f * t)
                    + 0.2 * math.sin(2.76 * two_pi_f * t) * math.exp(-t * 9.0)
                )
            else:
                env = min(1.0, t / 0.01) * math.exp(-t * 5.0)
                val = math.sin(two_pi_f * t)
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

    def add_shaker(start, amp=0.035, pan=0.25):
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

    def add_kick(start, amp=0.14):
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

    # Section 1 (0.0 - 5.0s): Quiet celesta arpeggio + water drops
    intro_notes = [
        (0.0, 72), (0.5, 76), (1.0, 79), (1.5, 76),
        (2.0, 69), (2.5, 72), (3.0, 76), (3.5, 72),
        (4.0, 74), (4.5, 79),
    ]
    for st, midi in intro_notes:
        add_tone(st, 0.9, midi_to_hz(midi), 0.10, pan=-0.2 if st % 1.0 == 0 else 0.2, instrument="celesta")
    add_pop(1.35, 650, 1350, 0.085, 0.12, pan=-0.35)
    add_pop(3.15, 720, 1480, 0.085, 0.12, pan=-0.25)

    # Transition at 5.0s: Magical Tap Chime + rising glissando
    add_tone(5.00, 0.9, midi_to_hz(84), 0.22, pan=0.0, instrument="chime")
    add_tone(5.12, 1.1, midi_to_hz(91), 0.20, pan=0.15, instrument="chime")
    for k, m in enumerate([72, 74, 76, 79, 81, 84, 88, 91]):
        add_tone(5.05 + k * 0.055, 0.55, midi_to_hz(m), 0.10, pan=-0.4 + k * 0.11, instrument="celesta")

    # Section 2-4 (5.0 - 25.0s): Sunny 120 BPM Groove
    chords = [
        (5.0, [60, 64, 67], 48),
        (7.0, [59, 62, 67], 43),
        (9.0, [60, 64, 69], 45),
        (11.0, [60, 65, 69], 41),
        (13.0, [60, 64, 67], 48),
        (15.0, [59, 62, 67], 43),
        (17.0, [60, 65, 69], 41),
        (19.0, [59, 62, 67], 43),
        (20.0, [60, 64, 67, 72], 48),
        (22.0, [60, 65, 69, 72], 41),
        (24.0, [59, 62, 67, 71], 43),
    ]
    for idx, (st, notes, bass_m) in enumerate(chords):
        bar_len = (chords[idx + 1][0] - st) if idx + 1 < len(chords) else 1.0
        pad_amp = 0.055 if st < 20.0 else 0.075
        for nm in notes:
            add_tone(st, bar_len + 0.15, midi_to_hz(nm), pad_amp, pan=0.0, instrument="pad")
        add_tone(st, 0.5, midi_to_hz(bass_m), 0.16, pan=0.0, instrument="bass")
        if bar_len >= 1.5:
            add_tone(st + 1.0, 0.5, midi_to_hz(bass_m + 7), 0.12, pan=0.0, instrument="bass")

    melody = [
        (5.5, 76), (6.0, 79), (6.5, 84), (7.0, 83), (7.5, 79), (8.0, 74), (8.5, 79),
        (9.0, 81), (9.5, 76), (10.0, 72), (10.5, 76),
        (11.0, 77), (11.5, 81), (12.0, 84), (12.5, 81),
        (13.0, 79), (13.5, 76), (14.0, 79), (14.5, 84),
        (15.0, 83), (15.5, 79), (16.0, 74), (16.5, 79),
        (17.0, 81), (17.5, 77), (18.0, 72), (18.5, 77),
        (19.0, 79), (19.5, 83),
        (20.0, 84), (20.5, 88), (21.0, 84), (21.5, 79),
        (22.0, 81), (22.5, 84), (23.0, 89), (23.5, 84),
        (24.0, 83), (24.5, 86),
    ]
    for st, midi in melody:
        add_tone(st, 0.45, midi_to_hz(midi), 0.13, pan=0.25 if int(st * 2) % 2 == 0 else -0.25, instrument="marimba")

    t = 5.0
    while t < 25.0:
        add_kick(t, 0.11 if t < 20.0 else 0.14)
        add_shaker(t + 0.25, 0.032, pan=0.3)
        add_shaker(t + 0.50, 0.048, pan=-0.3)
        add_shaker(t + 0.75, 0.032, pan=0.3)
        t += 1.0

    # Section 5 (25.0 - 30.0s): Bright finale resolution
    for nm in [60, 64, 67, 74, 76]:
        add_tone(25.0, 4.6, midi_to_hz(nm), 0.065, pan=0.0, instrument="pad")
    add_tone(25.0, 1.0, midi_to_hz(48), 0.16, pan=0.0, instrument="bass")
    for st, midi in [(25.0, 84), (25.25, 88), (25.5, 91), (26.0, 96), (27.5, 88), (28.0, 91), (28.5, 96)]:
        add_tone(st, 1.2, midi_to_hz(midi), 0.14, pan=0.0, instrument="chime")

    # Scene SFX
    for k, m in enumerate([76, 79, 83, 88, 91]):
        add_tone(10.05 + k * 0.05, 0.4, midi_to_hz(m), 0.11, pan=-0.5 + k * 0.25, instrument="celesta")
    add_pop(10.55, 2200, 3400, 0.09, 0.09, pan=0.4)
    add_pop(10.72, 2400, 3700, 0.10, 0.09, pan=0.45)

    add_pop(15.10, 500, 1250, 0.09, 0.15, pan=-0.3)
    add_pop(15.95, 620, 1480, 0.09, 0.15, pan=0.3)
    add_pop(16.85, 740, 1720, 0.09, 0.15, pan=0.0)

    for k, m in enumerate([72, 76, 79, 84, 88, 96]):
        add_tone(20.02 + k * 0.06, 1.1, midi_to_hz(m), 0.15, pan=-0.35 + k * 0.14, instrument="chime")

    fade_start = int(28.8 * sr)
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
        + "alimiter=limit=0.92,atrim=0:30.0[out]"
    )
    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[out]", "-ar", "44100", "-ac", "2", str(out_wav),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


if __name__ == "__main__":
    print("1. Generating Korean neural voiceover...")
    asyncio.run(gen_tts())
    print("2. Synthesizing 30s cheerful BGM + SFX...")
    bgm_path = AUDIO_DIR / "bgm_sfx.wav"
    synthesize_bgm_and_sfx(bgm_path)
    print("3. Mixing final 30.0s soundtrack...")
    final_wav = AUDIO_DIR / "soundtrack_30s.wav"
    mix_final_audio(bgm_path, final_wav)
    print(f"DONE! Final audio duration: {get_duration(final_wav):.2f}s ({final_wav})")
