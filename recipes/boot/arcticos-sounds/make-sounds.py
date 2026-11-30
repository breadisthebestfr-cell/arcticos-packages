#!/usr/bin/env python3
"""ArcticOS's sound theme: soft ice chimes (docs/06-aesthetics.md: "Custom
sound theme: soft ice chimes for login, notifications and errors").

  make-sounds.py <out folder>

Every sound is synthesized here (Python standard library only), so there are
no recordings and no licences to track: a glass-chime tone is a few
inharmonic partials (ratios like a small glass bar's, 1 : 2.76 : 5.40 : 8.93)
with a very quick start and a long, soft fade, plus a faint shimmer
(two copies a hair apart in pitch) and a little stereo width.
Writes 48 kHz 16-bit stereo WAV files; the recipe encodes them to Ogg Vorbis.
"""
import math
import os
import random
import struct
import sys
import wave

RATE = 48000
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
random.seed(1)

# note names -> Hz (A4 = 440)
NAMES = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}


# The owner (2026-11-29): the first version was too high-pitched, so every
# note below sounds one octave lower than written, and the bright upper
# overtones are softer.
TRANSPOSE = -12


def hz(note):
    name, octave = note[:-1], int(note[-1])
    return 440 * 2 ** ((NAMES[name] + 12 * (octave - 4) + TRANSPOSE) / 12)


PARTIALS = [(1.0, 1.0, 1.0), (2.76, 0.36, 1.9), (5.40, 0.09, 3.2), (8.93, 0.025, 4.8)]   # ratio, level, faster fade


def chime(buf, start, note, level=1.0, decay=1.1, pan=0.0, length=None):
    """Add one chime to buf (a list of [left, right] floats) at start seconds."""
    f0 = hz(note)
    length = length or decay * 4
    n0, n = int(start * RATE), int(length * RATE)
    need = n0 + n
    while len(buf) < need:
        buf.append([0.0, 0.0])
    gl = math.cos((pan + 1) * math.pi / 4)        # equal-power pan
    gr = math.sin((pan + 1) * math.pi / 4)
    phases = [random.random() * 2 * math.pi for _ in PARTIALS]
    for i in range(n):
        t = i / RATE
        attack = min(1.0, t / 0.004)              # 4 ms: soft, not clicky
        attack *= min(1.0, (n - i) / (0.3 * n))   # and a fade at the very end
        v = 0.0
        for (ratio, lvl, fast), ph in zip(PARTIALS, phases):
            f = f0 * ratio
            if f > RATE / 2.2:
                continue
            env = math.exp(-t * fast / decay)
            # the shimmer: a second copy 0.7 Hz higher
            v += lvl * env * (math.sin(2 * math.pi * f * t + ph) + 0.5 * math.sin(2 * math.pi * (f + 0.7) * t + ph))
        v *= attack * level / 1.5
        s = buf[n0 + i]
        s[0] += v * gl
        s[1] += v * gr


def save(name, buf, peak_db=-7.0):
    """Normalise to a gentle peak, fade out the last 30 ms, write WAV."""
    peak = max(max(abs(l), abs(r)) for l, r in buf) or 1
    gain = 10 ** (peak_db / 20) / peak
    fade = int(0.03 * RATE)
    frames = bytearray()
    for i, (l, r) in enumerate(buf):
        g = gain * min(1.0, (len(buf) - i) / fade)
        frames += struct.pack("<hh", int(max(-1, min(1, l * g)) * 32767), int(max(-1, min(1, r * g)) * 32767))
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))


def sound(name, notes, peak_db=-7.0, decay=1.1, tail=0.0):
    """notes: [(start s, note, level, pan), ...]"""
    buf = []
    for start, note, level, pan in notes:
        chime(buf, start, note, level, decay, pan)
    if tail:
        buf += [[0.0, 0.0] for _ in range(int(tail * RATE))]
    save(name, buf, peak_db)


# E major pentatonic, high and airy (E B C# F# G#)
# login: a rising sparkle of four chimes; logout: three falling
sound("desktop-login", [(0.00, "E5", .8, -.4), (0.13, "B5", .75, -.15), (0.26, "C#6", .7, .15), (0.42, "G#6", .9, .4)], decay=1.3)
sound("desktop-logout", [(0.00, "G#6", .8, .3), (0.15, "C#6", .75, 0), (0.32, "E5", .85, -.3)], decay=1.2)
# notifications: two quick soft chimes, up
sound("message-new-instant", [(0.00, "B5", .7, -.15), (0.09, "E6", .8, .15)], peak_db=-9, decay=0.8)
sound("message-new-email", [(0.00, "C#6", .7, -.15), (0.09, "F#6", .8, .15)], peak_db=-9, decay=0.8)
sound("dialog-information", [(0.00, "E6", .9, 0)], peak_db=-9, decay=0.9)
sound("dialog-question", [(0.00, "B5", .8, -.1), (0.12, "F#6", .8, .1)], peak_db=-9, decay=0.9)
# warnings: the same note twice; errors: lower, falling a semitone
sound("dialog-warning", [(0.00, "C#6", .9, -.1), (0.16, "C#6", .8, .1)], peak_db=-8, decay=0.8)
sound("dialog-warning-auth", [(0.00, "F#5", .9, -.1), (0.16, "F#5", .8, .1)], peak_db=-8, decay=0.8)
sound("dialog-error", [(0.00, "C5", .9, -.1), (0.14, "B4", .9, .1)], peak_db=-7, decay=0.9)
sound("dialog-error-serious", [(0.00, "C5", .9, -.1), (0.14, "B4", .9, .1)], peak_db=-6, decay=1.0)
sound("dialog-error-critical", [(0.00, "C5", .9, -.2), (0.14, "B4", .9, 0), (0.28, "A#4", .9, .2)], peak_db=-6, decay=1.0)
# done / failed
sound("completion-success", [(0.00, "E6", .7, -.2), (0.08, "G#6", .7, 0), (0.16, "B6", .8, .2)], peak_db=-9, decay=0.8)
sound("completion-partial", [(0.00, "E6", .7, -.1), (0.08, "G#6", .7, .1)], peak_db=-9, decay=0.8)
sound("completion-fail", [(0.00, "C#6", .8, .1), (0.12, "G#5", .8, -.1)], peak_db=-8, decay=0.8)
sound("completion-rotation", [(0.00, "B6", .6, 0)], peak_db=-12, decay=0.4)
# devices: up when plugged in, down when removed
sound("device-added", [(0.00, "E6", .8, -.2), (0.10, "B6", .8, .2)], peak_db=-9, decay=0.7)
sound("device-removed", [(0.00, "B6", .8, .2), (0.10, "E6", .8, -.2)], peak_db=-9, decay=0.7)
sound("power-plug", [(0.00, "E5", .8, -.2), (0.10, "B5", .8, .2)], peak_db=-9, decay=0.8)
sound("power-unplug", [(0.00, "B5", .8, .2), (0.10, "E5", .8, -.2)], peak_db=-9, decay=0.8)
sound("battery-full", [(0.00, "B5", .7, -.2), (0.10, "E6", .7, 0), (0.20, "G#6", .8, .2)], peak_db=-9, decay=0.9)
sound("battery-low", [(0.00, "G#5", .8, 0), (0.18, "E5", .8, 0)], peak_db=-8, decay=0.9)
sound("battery-caution", [(0.00, "G#5", .9, -.1), (0.16, "E5", .9, 0), (0.32, "C#5", .9, .1)], peak_db=-7, decay=0.9)
# small ones: the volume tick and the system bell are very short and quiet
sound("audio-volume-change", [(0.00, "E7", .8, 0)], peak_db=-14, decay=0.12)
sound("bell", [(0.00, "B6", .8, 0)], peak_db=-12, decay=0.3)
sound("bell-window-system", [(0.00, "B6", .8, 0)], peak_db=-12, decay=0.3)
sound("button-pressed", [(0.00, "E7", .7, 0)], peak_db=-16, decay=0.08)
# (no sound for emptying the bin: the owner, 2026-11-29)
# the timer: three bright rings, twice
sound("alarm-clock-elapsed", [(s0 + 0.18 * k, "E6", .85, (k - 1) * .3) for s0 in (0, 0.9) for k in range(3)], peak_db=-6, decay=0.8)
# the screenshot sound
sound("camera-shutter", [(0.00, "G#7", .7, -.2), (0.05, "E7", .7, .2)], peak_db=-12, decay=0.15)
print(len(os.listdir(OUT)), "sounds")
