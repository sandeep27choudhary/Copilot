"""Original soundtrack for oracle.yaml: writes beat.wav (pulse, bass, hits on every cut)."""
import wave
from pathlib import Path

import numpy as np

RATE, LENGTH, CUTS = 44100, 21, (0, 3, 7, 11, 15, 18)
t = np.arange(RATE * LENGTH) / RATE
rng = np.random.default_rng(1)
mix = np.zeros_like(t)


def add(start, sound, gain):
    i = int(start * RATE)
    part = sound[:len(mix) - i]
    mix[i:i + len(part)] += gain * part


s = np.arange(RATE * 2) / RATE
kick = np.sin(2 * np.pi * (45 * s + 9 * (1 - np.exp(-s * 30)))) * np.exp(-s * 9)
hat = np.diff(rng.normal(size=RATE // 8), prepend=0) * np.exp(-np.arange(RATE // 8) / RATE * 70)
boom = np.sin(2 * np.pi * (38 * s + 14 * (1 - np.exp(-s * 8)))) * np.exp(-s * 2.2)
for beat in np.arange(0, LENGTH, 0.5):  # 120 bpm, so every cut lands on a beat
    add(beat, kick, 0.5)
    add(beat + 0.25, hat, 0.05)
for i, note in enumerate(np.resize([55, 55, 65.41, 49], LENGTH * 4)):
    n = s[:RATE // 4]
    add(i * 0.25, np.tanh(2 * np.sin(2 * np.pi * note * (1 + (i // 16 % 2) * 0.122) * n)) * np.exp(-n * 9), 0.16)
for cut in CUTS:
    add(cut, boom, 0.6)
    if cut:  # rising noise into the cut
        r = np.linspace(0, 1, RATE // 2)
        add(cut - 0.5, rng.normal(size=len(r)) * r ** 3, 0.07)
mix = np.tanh(mix) * 0.85
with wave.open(str(Path(__file__).with_name("beat.wav")), "wb") as f:
    f.setparams((1, 2, RATE, 0, "NONE", ""))
    f.writeframes((mix * 32767).astype("<i2").tobytes())
