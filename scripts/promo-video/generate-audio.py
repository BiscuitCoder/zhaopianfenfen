#!/usr/bin/env python3
"""Generate a deterministic 48kHz stereo electronic launch-film soundtrack & synced Foley SFX."""

import math
import os
import random
import struct
import wave

SAMPLE_RATE = 48000
DURATION = 22.0
NUM_SAMPLES = int(SAMPLE_RATE * DURATION)
BPM = 120.0
BEAT_SEC = 60.0 / BPM  # 0.5s

left = [0.0] * NUM_SAMPLES
right = [0.0] * NUM_SAMPLES


def clamp(v, lo=-1.0, hi=1.0):
    return lo if v < lo else (hi if v > hi else v)


def add_sample(idx, l_val, r_val):
    if 0 <= idx < NUM_SAMPLES:
        left[idx] += l_val
        right[idx] += r_val


def note_freq(midi):
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def add_tone_pad(start_s, dur_s, midi_notes, amp=0.14):
    """Warm detuned emerald synth pad with gentle attack/release."""
    i0 = int(start_s * SAMPLE_RATE)
    n = int(dur_s * SAMPLE_RATE)
    freqs = [note_freq(m) for m in midi_notes]
    inv_sr = 1.0 / SAMPLE_RATE
    for k in range(n):
        idx = i0 + k
        if idx >= NUM_SAMPLES:
            break
        t = k * inv_sr
        att = min(1.0, t / 0.28)
        rel = min(1.0, (dur_s - t) / 0.45)
        env = att * rel
        # Gentle sidechain breathing at 120 BPM
        beat_pos = ((start_s + t) / BEAT_SEC) % 1.0
        duck = 0.62 + 0.38 * min(1.0, beat_pos / 0.36)
        l_acc = 0.0
        r_acc = 0.0
        for fi, f in enumerate(freqs):
            det = 0.004 * (1 if fi % 2 == 0 else -1)
            s1 = math.sin(2.0 * math.pi * f * (1.0 + det) * t)
            s2 = 0.28 * math.sin(2.0 * math.pi * f * 2.0 * t + 0.4)
            s3 = math.sin(2.0 * math.pi * f * (1.0 - det) * t + 0.8)
            pan = (fi / max(1, len(freqs) - 1)) * 0.7 + 0.15
            l_acc += (s1 + s2) * (1.0 - pan * 0.5)
            r_acc += (s3 + s2) * (0.5 + pan * 0.5)
        scale = amp * env * duck / len(freqs)
        add_sample(idx, l_acc * scale, r_acc * scale)


def add_sub_kick(start_s, dur_s=0.38, amp=0.36, f_start=125.0, f_end=42.0):
    i0 = int(start_s * SAMPLE_RATE)
    n = int(dur_s * SAMPLE_RATE)
    phase = 0.0
    inv_sr = 1.0 / SAMPLE_RATE
    for k in range(n):
        idx = i0 + k
        if idx >= NUM_SAMPLES:
            break
        t = k * inv_sr
        p = t / dur_s
        freq = f_end + (f_start - f_end) * math.exp(-t * 16.0)
        phase += 2.0 * math.pi * freq * inv_sr
        env = math.exp(-t * 8.5) * (1.0 - p * 0.1)
        val = math.sin(phase) * env * amp
        add_sample(idx, val, val)


def add_chime(start_s, midi, dur_s=0.85, amp=0.14, pan=0.5):
    """Crystalline glassy pluck/chime for magnetic snaps and folder pops."""
    i0 = int(start_s * SAMPLE_RATE)
    n = int(dur_s * SAMPLE_RATE)
    f = note_freq(midi)
    inv_sr = 1.0 / SAMPLE_RATE
    for k in range(n):
        idx = i0 + k
        if idx >= NUM_SAMPLES:
            break
        t = k * inv_sr
        att = min(1.0, t / 0.008)
        env = att * math.exp(-t * 4.8)
        sig = (
            math.sin(2.0 * math.pi * f * t)
            + 0.35 * math.sin(2.0 * math.pi * f * 2.0 * t) * math.exp(-t * 7.5)
            + 0.12 * math.sin(2.0 * math.pi * f * 3.0 * t) * math.exp(-t * 12.0)
        ) * env * amp
        add_sample(idx, sig * (1.0 - pan * 0.45), sig * (0.55 + pan * 0.45))


def add_key_click(start_s, amp=0.22, pitch=1850.0, seed=1):
    """Tactile mechanical keycap switch click."""
    rng = random.Random(seed)
    i0 = int(start_s * SAMPLE_RATE)
    dur_s = 0.045
    n = int(dur_s * SAMPLE_RATE)
    inv_sr = 1.0 / SAMPLE_RATE
    for k in range(n):
        idx = i0 + k
        if idx >= NUM_SAMPLES:
            break
        t = k * inv_sr
        body = math.sin(2.0 * math.pi * pitch * math.exp(-t * 55.0) * t) * math.exp(-t * 150.0)
        noise = (rng.random() * 2.0 - 1.0) * math.exp(-t * 210.0) * 0.65
        val = (body * 0.75 + noise) * amp
        add_sample(idx, val * 0.92, val)


def add_whoosh(start_s, dur_s=0.55, amp=0.18, reverse=False, seed=42):
    """Filtered stereo airy whoosh."""
    rng = random.Random(seed)
    i0 = int(start_s * SAMPLE_RATE)
    n = int(dur_s * SAMPLE_RATE)
    lp_l = 0.0
    lp_r = 0.0
    for k in range(n):
        idx = i0 + k
        if idx >= NUM_SAMPLES:
            break
        p = k / max(1, n - 1)
        env = (p ** 2.1 * (1.0 - p) * 2.6) if reverse else (math.sin(p * math.pi) ** 1.6)
        cutoff = 0.03 + 0.34 * (p if reverse else math.sin(p * math.pi))
        wn_l = rng.random() * 2.0 - 1.0
        wn_r = rng.random() * 2.0 - 1.0
        lp_l += cutoff * (wn_l - lp_l)
        lp_r += cutoff * (wn_r - lp_r)
        add_sample(idx, lp_l * env * amp, lp_r * env * amp)


def add_hat(start_s, amp=0.055, seed=7):
    rng = random.Random(seed)
    i0 = int(start_s * SAMPLE_RATE)
    dur_s = 0.05
    n = int(dur_s * SAMPLE_RATE)
    prev = 0.0
    for k in range(n):
        idx = i0 + k
        if idx >= NUM_SAMPLES:
            break
        t = k / SAMPLE_RATE
        wn = rng.random() * 2.0 - 1.0
        hp = wn - prev * 0.92
        prev = wn
        val = hp * math.exp(-t * 95.0) * amp
        add_sample(idx, val * 0.85, val * 1.0)


def main():
    # 1. Chord Progression (C#m9 -> A maj7 -> E maj7 -> B add9) tailored to 22s launch arc
    chords = [
        (0.0, 3.6, [49, 56, 61, 64, 68], 0.13),   # Act 1 tense minor
        (3.5, 3.2, [45, 52, 57, 61, 64], 0.18),   # Act 2 lift A maj7
        (6.5, 2.6, [40, 47, 52, 56, 59], 0.17),   # Act 3 E maj7
        (9.0, 2.6, [47, 54, 59, 61, 66], 0.18),   # Act 3 B add9
        (11.5, 2.1, [45, 52, 57, 61, 64], 0.19),  # Act 4 A maj7
        (13.5, 2.1, [40, 47, 52, 56, 63], 0.20),  # Act 4 E maj7
        (15.5, 3.1, [49, 56, 61, 64, 68], 0.19),  # Act 5 driving C#m9
        (18.5, 3.5, [45, 52, 57, 61, 64, 68, 76], 0.24),  # Act 6 lush finale A maj9
    ]
    for s, d, notes, a in chords:
        add_tone_pad(s, d, notes, a)

    # 2. Kick pulse (subtle in Act 1, energetic in Acts 2-5, warm drop at Finale)
    for b in range(44):
        t = b * BEAT_SEC
        if t < 3.4:
            if b % 2 == 0:
                add_sub_kick(t, 0.36, 0.22, 110.0, 44.0)
        elif t < 18.4:
            add_sub_kick(t, 0.34, 0.30 if t >= 6.5 else 0.26, 128.0, 42.0)
    add_sub_kick(3.5, 0.72, 0.44, 140.0, 38.0)   # Act 2 impact
    add_sub_kick(18.5, 0.95, 0.48, 132.0, 36.0)  # Act 6 finale bloom

    # 3. Crisp off-beat hi-hats starting at Act 3 (6.5s–18.4s)
    for b in range(13, 37):
        t = b * BEAT_SEC + 0.25
        add_hat(t, 0.052 if b % 2 == 0 else 0.04, seed=100 + b)

    # 4. Synced Foley SFX matching exact scene.html cues
    # 0.0s laser slice + intro sub
    add_whoosh(0.0, 0.45, 0.24, reverse=False, seed=11)
    add_sub_kick(0.0, 0.55, 0.36, 150.0, 40.0)
    add_chime(0.05, 85, 0.55, 0.08, 0.5)

    # 1.4s & 1.65s headline slams
    add_sub_kick(1.38, 0.26, 0.22, 105.0, 48.0)
    add_sub_kick(1.62, 0.32, 0.26, 110.0, 44.0)

    # 3.15s->3.5s magnetic collapse reverse whoosh
    add_whoosh(2.95, 0.56, 0.28, reverse=True, seed=21)
    add_chime(3.52, 69, 1.35, 0.14, 0.35)
    add_chime(3.55, 76, 1.35, 0.12, 0.65)

    # 6.45s glassy UI sweep
    add_whoosh(6.42, 0.72, 0.22, reverse=False, seed=31)

    # 8.6s, 9.1s, 9.45s, 9.65s mechanical keycap clicks
    add_key_click(8.60, 0.24, 1750.0, seed=41)
    add_key_click(9.10, 0.26, 1520.0, seed=42)
    add_key_click(9.45, 0.22, 2050.0, seed=43)
    add_key_click(9.65, 0.22, 2200.0, seed=44)

    # 9.9s, 10.2s, 10.5s ascending pentatonic magnetic tag snaps
    add_chime(9.90, 76, 0.72, 0.16, 0.30)   # E5
    add_chime(10.20, 80, 0.76, 0.17, 0.50)  # G#5
    add_chime(10.50, 83, 0.90, 0.18, 0.70)  # B5

    # 11.8s energy ribbon airy whoosh
    add_whoosh(11.80, 0.85, 0.22, reverse=False, seed=51)

    # 12.8s, 13.06s, 13.32s glassy folder pop chimes
    add_chime(12.80, 73, 0.68, 0.16, 0.72)  # C#5
    add_chime(13.06, 76, 0.72, 0.17, 0.72)  # E5
    add_chime(13.32, 81, 0.88, 0.18, 0.72)  # A5

    # 15.6s, 15.75s, 15.9s bento card enters
    add_sub_kick(15.60, 0.22, 0.20, 120.0, 52.0)
    add_sub_kick(15.75, 0.22, 0.19, 125.0, 55.0)
    add_sub_kick(15.90, 0.22, 0.20, 130.0, 58.0)

    # 16.4s–17.8s shimmer scanner sweep (watermark erase)
    add_whoosh(16.38, 1.35, 0.16, reverse=False, seed=61)
    add_chime(17.72, 88, 0.95, 0.13, 0.78)

    # 18.5s finale chord sparkles
    add_whoosh(18.05, 0.50, 0.22, reverse=True, seed=71)
    for idx, midi in enumerate([69, 73, 76, 81, 85]):
        add_chime(18.55 + idx * 0.08, midi, 2.2, 0.095, 0.2 + idx * 0.15)

    # Smooth tail fade-out (21.1s -> 22.0s) & soft tanh limiter normalized to -1.5 dBFS
    peak = 0.0
    for i in range(NUM_SAMPLES):
        t = i / SAMPLE_RATE
        if t > 21.1:
            fade = max(0.0, (DURATION - t) / 0.9) ** 1.6
            left[i] *= fade
            right[i] *= fade
        # Soft saturation
        left[i] = math.tanh(left[i] * 1.15)
        right[i] = math.tanh(right[i] * 1.15)
        ap = max(abs(left[i]), abs(right[i]))
        if ap > peak:
            peak = ap

    target_peak = 10.0 ** (-1.5 / 20.0)  # ~0.841
    norm = (target_peak / peak) if peak > 1e-6 else 1.0

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "soundtrack.wav")
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for i in range(NUM_SAMPLES):
            lv = int(clamp(left[i] * norm, -1.0, 1.0) * 32767)
            rv = int(clamp(right[i] * norm, -1.0, 1.0) * 32767)
            frames += struct.pack("<hh", lv, rv)
        wf.writeframes(frames)

    print(f"Generated {out_path} ({DURATION:.1f}s, 48kHz stereo, peak={peak:.3f} -> normalized -1.5 dBFS)")


if __name__ == "__main__":
    main()
