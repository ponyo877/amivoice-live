"""紹介動画の編集と音の仕上げ。Blender で書き出したショットの連番、ナレーション、BGM、効果音から、完成版を作る。

  ~/…/local-ai-works/tools/venv-tools/bin/python video/edit/build.py [--draft | --yt]

--draft は 960×540 で速く作る（つなぎと音の位置を確かめる用）。
--yt は YouTube に上げる版（2560×1440）を作る。
出力: video/out/amivoice-live-intro.mp4（--draft なら video/out/draft.mp4、--yt なら video/out/amivoice-live-intro-yt1440.mp4）
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
V = ROOT / "video"
FR = Path(os.environ.get("FRAMES_DIR", V / "out" / "frames"))
OUT = V / "out"
TMP = V / ".cache" / "edit"
TMP.mkdir(parents=True, exist_ok=True)
FPS = 30
SR = 48000
DRAFT = "--draft" in sys.argv
# --yt: YouTube に渡す版。2560×1440 に拡大し（YouTube は 1440p 以上の動画を高いビットレートで配信する）、
# 暗い場面のグラデーションが段にならないよう、粒状感を残す設定で書き出す
YT = "--yt" in sys.argv
FONT = V / "assets" / "fonts" / "BIZUDPGothic-Regular.ttf"

# ---- ショットの並び（名前, 長さ秒）。各ショットは 1 コマ目から使う ----
SHOTS = [("s01", 5.0), ("s02", 5.5), ("s03", 8.5), ("s04", 12.4), ("s05b", 6.0), ("s06", 9.3), ("s07", 9.2),
         ("s08", 6.8), ("s09", 11.8), ("s10", 5.2), ("s11", 8.3), ("s12", 9.0)]
XFADE = {("s01", "s02"): 0.5}  # ディゾルブでつなぐ所。他はカット
starts, t = {}, 0.0
for i, (name, dur) in enumerate(SHOTS):
    starts[name] = t
    nxt = SHOTS[i + 1][0] if i + 1 < len(SHOTS) else None
    t += dur - XFADE.get((name, nxt), 0.0)
TOTAL = t
FADE_OUT = 1.2
# BGM は bgm_s23（seed 23）。曲の最後の一打（曲の 90.5 秒）が、締めの題名（S12 の 4.6 秒）に重なるように遅らせて置く
BGM_FILE = "bgm_s23.wav"
BGM_LAST_HIT = 90.5

# ---- ナレーション（行, ショット内の開始秒） ----
NARR = [("N01", "s02", 0.6), ("N02", "s03", 0.8), ("N03", "s04", 0.8), ("N04", "s04", 7.6), ("N05", "s06", 0.4),
        ("N06", "s07", 0.5), ("N07", "s08", 0.5), ("N08", "s09", 0.5), ("N09", "s09", 7.4), ("N10", "s10", 0.5),
        ("N11", "s11", 0.5), ("N12", "s12", 0.6), ("N13", "s12", 4.6)]

# ---- 効果音（ファイル, ショット, ショット内の秒, 音量 dB） ----
SFX = [("whoosh_soft", "s02", -0.9, -14), ("glitch", "s03", 3.3, -12), ("glitch", "s03", 4.6, -16),
       *[("tick", "s04", 82 / 30 + i * 7 / 30, -17) for i in range(9)],
       ("whoosh_up", "s04", 8.6, -14), ("swell", "s04", 8.9, -15),
       ("glitch", "s05b", 1.55, -16), ("fix_chime", "s05b", 2.25, -9),
       ("tick", "s06", 78 / 30, -15), ("tick", "s06", 132 / 30, -13),
       ("click", "s07", 3.05, -10), ("click", "s07", 5.43, -8),
       ("whoosh_soft", "s08", 1.7, -18), ("whoosh_soft", "s10", 0.0, -20),
       ("lights_down", "s12", 2.1, -11), ("fix_chime", "s12", 4.55, -17)]

# 会場の空気を流す区間（ショット名）。区間の端は 0.4 秒でなじませる
ROOM = ["s01", "s02", "s07", "s08", "s10", "s12"]

# 画面の左下に小さく出す収録の条件（ショット, 秒数, 文）
NOTES = [
    ("s04", 4.5, "語と読みは、Claude がこのスライドから実際に作った辞書（23 語のうち 9 語）"),
    ("s07", 4.0, "実際のアプリの画面。音声は合成音声の模擬 LT、字幕は AmiVoice API の認識結果を記録して流し直したもの"),
    ("s08", 4.0, "札の QR コードは見本（読むとリポジトリが開きます）"),
    ("s09", 4.0, "まとめの図は、本物の Claude が字幕から作ったもの"),
    ("s11", 4.0, "実際のアプリの振り返りの画面"),
]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(" ".join(map(str, cmd)))
        print(r.stderr[-3000:])
        raise SystemExit(1)
    return r


def load(path):
    """どんな音声でも 48 kHz ステレオの float32 にして読む。"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).astype(np.float64)


VOICE_LUFS = -17.0


def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind("Integrated loudness"):]
    return float(tail.split("I:")[1].split("LUFS")[0])


def db(x):
    return 10 ** (x / 20)


def pick_takes():
    """候補の選び方（聞く前に決めた規則）: Whisper の採点が最小のもの。並んだら、声の高さの中央値が、
    全候補の中央値に近いもの（行ごとに声の高さが揺れないように）。"""
    sc = json.loads((V / "assets" / "voice" / "takes2" / "scores.json").read_text())
    mid = float(np.median([t["f0_med"] for v in sc.values() for t in v["takes"]]))
    out = {}
    for lid, v in sc.items():
        takes = v["takes"]
        m = min(t["score"] for t in takes)
        best = sorted([t for t in takes if t["score"] == m], key=lambda t: abs(t["f0_med"] - mid))[0]
        out[lid] = V / "assets" / "voice" / "takes2" / best["file"]
    print(f"[voice] 声の高さの中央値 {mid:.0f} Hz:", " ".join(f"{k}={p.stem[-2:]}" for k, p in out.items()))
    return out


# ---------------------------------------------------------------- 音
def voiced(x, floor_db=-42.0):
    """声のある区間（秒）。20 ms ごとの音量が floor_db を超える最初と最後。"""
    m = np.abs(x).max(axis=1)
    w = int(0.02 * SR)
    lv = 20 * np.log10(np.array([m[i:i + w].max() for i in range(0, len(m) - w, w)]) + 1e-9)
    on = np.where(lv > floor_db)[0]
    return on[0] * w / SR, (on[-1] + 1) * w / SR


def write_srt(speech):
    """YouTube に載せる日本語字幕。文は lines.json の表記（読みではなく書き言葉）を使う。"""
    lines = {ln["id"]: ln["text"] for ln in json.loads((V / "voice" / "lines.json").read_text())["lines"]}

    def ts(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    out = []
    for i, (a, b, lid) in enumerate(speech, 1):
        out.append(f"{i}\n{ts(max(0, a - 0.1))} --> {ts(b + 0.25)}\n{lines[lid]}\n")
    path = OUT / "amivoice-live-intro.ja.srt"
    path.write_text("\n".join(out), encoding="utf-8")
    print("[srt]", path, len(out), "行")


def build_audio():
    n = int((TOTAL + 0.5) * SR)
    voice = np.zeros((n, 2))
    takes = pick_takes()
    spans, speech = [], []
    for lid, shot, at in NARR:
        x = load(takes[lid])
        x = x * db(VOICE_LUFS - lufs(takes[lid]))  # 行ごとの音量をそろえる
        p = int((starts[shot] + at) * SR)
        voice[p:p + len(x)] += x[: n - p]
        spans.append((starts[shot] + at, starts[shot] + at + len(x) / SR, lid))
        speech.append((starts[shot] + at + voiced(x)[0], starts[shot] + at + voiced(x)[1], lid))
    spans.sort()
    write_srt(sorted(speech))
    for (a0, a1, l0), (b0, b1, l1) in zip(spans, spans[1:]):
        if b0 < a1 + 0.25:
            print(f"[warn] ナレーションが近すぎる: {l0} が {a1:.2f} 秒に終わり、{l1} が {b0:.2f} 秒に始まる")
    print("[narr]", " ".join(f"{l}:{a:.1f}-{b:.1f}" for a, b, l in spans))

    # BGM: ナレーションの間は 7 dB 下げる（前後 0.35 秒かけて）
    bgm_at = starts["s12"] + 138 / FPS - BGM_LAST_HIT
    src = load(V / "assets" / "music" / BGM_FILE)
    if bgm_at >= 0:
        src = np.pad(src, ((int(bgm_at * SR), 0), (0, 0)))
    else:
        src = src[int(-bgm_at * SR):]
    bgm = np.pad(src, ((0, max(0, n - len(src))), (0, 0)))[:n]
    print(f"[bgm] {BGM_FILE} を {bgm_at:+.2f} 秒に置く")
    gate = np.zeros(n)
    for a, b, _ in spans:
        gate[int(a * SR):int(b * SR)] = 1.0
    k = int(0.35 * SR)
    ker = np.ones(k) / k
    duck = np.convolve(np.convolve(gate, ker, mode="same"), ker, mode="same")
    # BGM の音量: ナレーションの無い所は声より 7 dB 下、ナレーションの間は 14 dB 下
    g_open = db(VOICE_LUFS - 7 - lufs(V / "assets" / "music" / BGM_FILE))
    bgm_gain = g_open * (1 - duck * (1 - db(-7)))
    tt = np.arange(n) / SR
    bgm_gain *= np.clip((tt - max(0.0, bgm_at)) / 2.5, 0, 1) * np.clip((TOTAL - tt) / FADE_OUT, 0, 1)
    music = bgm * bgm_gain[:, None]

    # 効果音
    fx = np.zeros((n, 2))
    cache = {}
    for name, shot, at, g in SFX:
        if name not in cache:
            cache[name] = load(V / "assets" / "sfx" / f"{name}.wav")
        x = cache[name] * db(g)
        p = max(0, int((starts[shot] + at) * SR))
        m = min(len(x), n - p)
        fx[p:p + m] += x[:m]

    # 会場の空気
    room = load(V / "assets" / "sfx" / "room_tone.wav")
    room = np.tile(room, (int(np.ceil(n / len(room))), 1))[:n]
    env = np.zeros(n)
    durs = dict(SHOTS)
    for s in ROOM:
        a, b = starts[s], starts[s] + durs[s]
        env[int(a * SR):int(b * SR)] = 1.0
    k = int(0.4 * SR)
    env = np.convolve(env, np.ones(k) / k, mode="same")
    room *= (env * db(-27))[:, None]

    mix = voice + music + fx + room
    mix *= np.clip((TOTAL - tt) / FADE_OUT, 0, 1)[:, None]  # 映像のフェードアウトに合わせる
    raw = TMP / "mix_raw.wav"
    write_wav(raw, mix)
    # 2 回で -14 LUFS、ピーク -1 dBTP に合わせる
    r = run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f",
             "null", "-"])
    js = r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1]
    m = json.loads(js)
    out = TMP / "mix.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af",
         f"loudnorm=I=-14:TP=-1:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
         f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true",
         "-ar", str(SR), str(out)])
    print(f"[audio] input {m['input_i']} LUFS -> -14 LUFS")
    return out


def write_wav(path, x):
    import wave
    x = np.clip(x, -1, 1)
    pcm = (x * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- 映像
def note_png(i, text_):
    """注記の文字の画像（半透明の黒い帯に白い文字）。"""
    path = TMP / f"note{i}.png"
    scale = 0.5 if DRAFT else (4 / 3 if YT else 1.0)
    pt = int(26 * scale)
    run(["magick", "-background", "none", "-fill", "#e8e9ec", "-font", str(FONT), "-pointsize", str(pt),
         f"label:{text_}", "(", "+clone", "-background", "#000000a0", "-flatten", ")", "-delete", "0",
         "-bordercolor", "#000000a0", "-border", f"{int(14 * scale)}x{int(8 * scale)}", str(path)])
    return path


# 合成（ディゾルブ、注記の重ね合わせ、フェード）は RGB のまま行い、最後に BT.709 の係数で YUV にする。
# 途中で YUV にすると ffmpeg の既定（BT.601）の係数が使われ、BT.709 と書いたファイルの色が緑寄りにずれた
def build_video(audio):
    w, h = (960, 540) if DRAFT else ((2560, 1440) if YT else (1920, 1080))
    inputs, filt = [], []
    for i, (name, dur) in enumerate(SHOTS):
        nfr = int(round(dur * FPS))
        inputs += ["-framerate", str(FPS), "-start_number", "1", "-i", str(FR / name / "f_%04d.png")]
        filt.append(f"[{i}:v]trim=end_frame={nfr},setpts=PTS-STARTPTS,scale={w}:{h}:flags=lanczos,format=gbrp[v{i}]")
    # つなぐ
    cur, cur_len = "v0", SHOTS[0][1]
    for i in range(1, len(SHOTS)):
        a, b = SHOTS[i - 1][0], SHOTS[i][0]
        xf = XFADE.get((a, b))
        if xf:
            filt.append(f"[{cur}][v{i}]xfade=transition=fade:duration={xf}:offset={cur_len - xf:.3f}[c{i}]")
            cur_len += SHOTS[i][1] - xf
        else:
            filt.append(f"[{cur}][v{i}]concat=n=2:v=1:a=0[c{i}]")
            cur_len += SHOTS[i][1]
        cur = f"c{i}"
    # 注記
    base = len(SHOTS)
    for j, (shot, secs, txt) in enumerate(NOTES):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-i", str(note_png(j, txt))]
        a = starts[shot] + 0.6
        b = a + secs
        m = 14 if DRAFT else (37 if YT else 28)
        filt.append(f"[{base + j}:v]format=rgba,fade=t=in:st={a}:d=0.4:alpha=1,fade=t=out:st={b - 0.4}:d=0.4:alpha=1[n{j}]")
        filt.append(f"[{cur}][n{j}]overlay=x={m}:y=H-h-{m}:enable='between(t,{a},{b})':shortest=1:format=gbrp[o{j}]")
        cur = f"o{j}"
    filt.append(f"[{cur}]fade=t=out:st={TOTAL - FADE_OUT:.3f}:d={FADE_OUT},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[vout]")
    inputs += ["-i", str(audio)]
    out = OUT / ("draft.mp4" if DRAFT else ("amivoice-live-intro-yt1440.mp4" if YT else "amivoice-live-intro.mp4"))
    enc = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "24"] if DRAFT else
           ["-c:v", "libx264", "-preset", "slow", "-crf", "14", "-profile:v", "high", "-tune", "grain",
            "-x264-params", "aq-mode=3"] if YT else
           ["-c:v", "libx264", "-preset", "slow", "-crf", "15", "-profile:v", "high", "-tune", "film"])
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[vout]",
         "-map", f"{base + len(NOTES)}:a", *enc, "-color_primaries", "bt709", "-color_trc", "bt709",
         "-colorspace", "bt709", "-r", str(FPS), "-t", f"{TOTAL:.3f}", "-c:a", "aac", "-b:a", "320k",
         "-movflags", "+faststart", str(out)])
    print("[video]", out, f"{TOTAL:.2f} s")


if __name__ == "__main__":
    print("[timeline]", " ".join(f"{k}@{v:.1f}" for k, v in starts.items()), f"total {TOTAL:.2f}")
    a = build_audio()
    if "--audio-only" not in sys.argv:
        build_video(a)
