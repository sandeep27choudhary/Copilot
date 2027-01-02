"""Hinglish voiceover for oracle.yaml: speaks each line at its shot, mixes it over beat.wav, writes mix.wav.

Needs Python 3.12 with `pip install kokoro "misaki[en]" soundfile`, and a folder holding config.json,
kokoro-v1_0.pth and the voice .pt file from huggingface.co/hexgrad/Kokoro-82M (Apache 2.0).

    python voice.py MODEL_FOLDER [hf_alpha | hf_beta | hm_omega | hm_psi] [output.wav]
"""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from kokoro import KModel, KPipeline

LINES = [  # start, longest allowed, words
    (0, 2.9, "ओरेकल ने इक्कीस हज़ार जॉब्स उड़ा दीं!"),
    (3, 3.9, "हर सौ में से तेरह लोग, एक साल में बाहर!"),
    (7, 3.9, "और खर्चा? इक्कीस से सीधा, छप्पन बिलियन डॉलर!"),
    (11, 3.9, "एक साल में, तैंतालीस बिलियन डॉलर का नया कर्ज़ा!"),
    (15, 2.9, "फिर सितंबर में, और लेऑफ़्स शुरू।"),
    (18, 2.8, "ए आई का बिल कौन भरेगा? फ़ॉलो डूहॉप्स!"),
]
RATE = 24000
torch.set_num_threads(2)  # more threads stall when a render is using the CPU
here = Path(__file__).parent
models = Path(sys.argv[1])
voice = sys.argv[2] if len(sys.argv) > 2 else "hf_alpha"
out = sys.argv[3] if len(sys.argv) > 3 else str(here / "mix.wav")
repo = "hexgrad/Kokoro-82M"
model = KModel(repo_id=repo, config=str(models / "config.json"), model=str(models / "kokoro-v1_0.pth")).eval()
pipe = KPipeline(lang_code="h", repo_id=repo, model=model)


def speak(text, speed):
    sound = np.concatenate([r.audio.numpy() for r in pipe(text, voice=str(models / f"{voice}.pt"), speed=speed)])
    loud = np.flatnonzero(abs(sound) > 0.01)
    return sound[max(0, loud[0] - 400):loud[-1] + 1500]


beat, beat_rate = sf.read(here / "beat.wav")
speech = np.zeros(len(beat))
for start, longest, text in LINES:
    for speed in (1.0, 1.08, 1.16, 1.24):  # only as fast as the shot needs
        sound = speak(text, speed)
        if len(sound) / RATE <= longest:
            break
    else:
        sys.exit(f"too long for its shot, shorten it: {text}")
    print(f"{start}s: {len(sound) / RATE:.2f}s at speed {speed}")
    n = int(len(sound) * beat_rate / RATE)
    sound = np.interp(np.arange(n) * RATE / beat_rate, np.arange(len(sound)), sound)
    sound *= 0.8 / abs(sound).max()
    i = int((start + 0.08) * beat_rate)
    speech[i:i + n] = sound[:len(speech) - i]
# Turn the beat down whenever somebody is speaking.
window = int(0.15 * beat_rate)
level = np.convolve((abs(speech) > 0.02).astype(float), np.ones(window) / window, "same")
mix = speech + beat * (0.55 - 0.4 * np.clip(level * 3, 0, 1))
sf.write(out, mix / max(1, abs(mix).max() / 0.97), beat_rate, subtype="PCM_16")
