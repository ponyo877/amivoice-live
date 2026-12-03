"""紹介動画の効果音を合成する（numpy のみ。local-ai-works の tools/sfx/sfx.py の部品を使う）。

  ~/…/local-ai-works/tools/venv-tools/bin/python video/music/sfx_make.py video/assets/sfx
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path.home() / "Documents/workspace/github.com/ponyo877/local-ai-works/tools/sfx"))
import sfx as S  # noqa: E402

SR = S.SR
out = Path(sys.argv[1])
rng = np.random.default_rng(3)


def room_tone(sec=110.0):
    """会場の空気: 低い空調の音と、遠いざわめき（声にはしない。帯域を絞ったノイズの揺れ）。"""
    hum = S.fft_filter(S.noise(sec, "brown", rng), lo=40, hi=320) * 0.6
    air = S.fft_filter(S.noise(sec, "pink", rng), lo=200, hi=2500) * 0.18
    n = len(hum)
    murmur = S.fft_filter(rng.standard_normal(n), lo=250, hi=1400)
    am = np.abs(S.onepole_lp(rng.standard_normal(n), 2.5))
    murmur *= am / (am.max() + 1e-9) * 0.35
    x = hum + air + murmur
    return S.norm(S.stereo(x, width=1.0), 0.5)


def whoosh(sec=0.9, up=True):
    """カメラが動く場面の、柔らかい風切り（帯域が上がっていくノイズ）。"""
    n = int(sec * SR)
    t = np.linspace(0, 1, n)
    x = rng.standard_normal(n)
    f = 300 + 3200 * (t if up else 1 - t) ** 1.6
    y = S.onepole_lp(x, f) - S.onepole_lp(x, f * 0.35)
    env = np.sin(np.pi * t) ** 1.6
    return S.norm(S.reverb(y * env, 0.8, 0.25, 6000), 0.55)


def glitch():
    """字幕が崩れる場面: 短いデジタルのかすれ（ビットを落としたノイズの断片）を 3 つ。"""
    o = np.zeros(int(0.6 * SR))
    for at, L in ((0.0, 0.05), (0.13, 0.035), (0.21, 0.07)):
        n = int(L * SR)
        x = rng.standard_normal(n)
        x = np.round(x * 3) / 3
        x = S.fft_filter(x, lo=900, hi=6000) * np.hanning(n)
        S._place(o, x, at, 0.5)
    return S.norm(S.reverb(o, 0.4, 0.15, 7000), 0.4)


def fix_chime():
    """字幕が直る場面: 明るい 2 音（D と A）の鐘。"""
    o = np.zeros(int(2.2 * SR))
    S._place(o, S.fade(S.bell(1174.7, 2.0, 0.8), 0.0, 0.6), 0.0, 0.55)
    S._place(o, S.fade(S.bell(1760.0, 1.8, 0.8), 0.0, 0.6), 0.09, 0.45)
    return S.norm(S.reverb(o, 1.8, 0.35, 7000), 0.45)


def tick():
    return S.norm(S.reverb(S.ui_tick(), 0.3, 0.2, 8000), 0.3)


def click():
    """トラックパッドのクリック。"""
    t = S.t_axis(0.03)
    x = np.sin(2 * np.pi * 2400 * t) * np.exp(-t / 0.002) + np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.006) * 0.6
    return S.norm(S.reverb(x, 0.25, 0.1, 6000), 0.35)


def swell(sec=3.0):
    """音の帯が黄色に変わる場面: ゆっくり膨らむ和音のパッド（D、A、F#）。"""
    t = S.t_axis(sec)
    x = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in (293.7, 440.0, 587.3, 740.0))
    x = S.fft_filter(x + S.noise(sec, "pink", rng) * 0.3, lo=150, hi=3000)
    env = np.clip(t / (sec * 0.6), 0, 1) ** 2 * np.clip((sec - t) / (sec * 0.4), 0, 1)
    return S.norm(S.reverb(x * env, 2.0, 0.4, 5000), 0.4)


def lights_down(sec=2.5):
    """会場の明かりが落ちる: 低い音が沈んでいく。"""
    t = S.t_axis(sec)
    f = 110 * (1 - 0.35 * t / sec)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.4 * np.sin(2 * ph)
    env = np.exp(-t / (sec * 0.45)) * (1 - np.exp(-t / 0.05))
    return S.norm(S.reverb(x * env, 1.5, 0.3, 2500), 0.45)


lib = {
    "room_tone": room_tone(), "whoosh_up": whoosh(0.9, True), "whoosh_soft": whoosh(1.4, True),
    "glitch": glitch(), "fix_chime": fix_chime(), "tick": tick(), "click": click(), "swell": swell(),
    "lights_down": lights_down(),
}
for k, v in lib.items():
    S.write_wav(out / f"{k}.wav", v)
    print(k, round(len(v) / SR, 2), "s")
