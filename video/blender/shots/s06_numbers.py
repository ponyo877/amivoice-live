"""S06（9.5 秒）: 模擬 LT での結果。値は docs/zenn/article.md の表と同じ。

- 技術用語の再現率: 辞書なし 26.7%（75 語中 20 語） → スライドから作った辞書 97.3%（75 語中 73 語）
- 文字誤り率（CER）: 14.1% → 3.1%
- 条件: 合成音声の模擬 LT 3 本、AmiVoice API 会話_汎用エンジン（-a-general）
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bpy  # noqa: E402

from lib import core, geo, mats, text, venue  # noqa: E402

args = core.parse_args()
DUR = 9.5
N = core.sec(DUR) + 12
scene = core.reset(N, "s06_numbers")
core.setup_render(scene, args, samples=96, look="AgX - High Contrast", exposure=0.0)
core.setup_post(scene, bloom=0.45, bloom_threshold=0.8, bloom_size=0.72, vignette=0.5, dispersion=0.006)
world = scene.world.node_tree.nodes["Background"]
world.inputs["Color"].default_value = core.hexc("#05070c")
world.inputs["Strength"].default_value = 1.0

WHITE = mats.principled("NWhite", core.hexc("#f4f5f7"), roughness=0.4, emission=core.hexc("#ffffff"),
                        emission_strength=1.3)
GREY = mats.principled("NGrey", core.hexc("#8a8f99"), roughness=0.5, emission=core.hexc("#9aa0aa"),
                       emission_strength=0.45)
YEL = mats.principled("NYellow", core.hexc("#ffd23f"), roughness=0.35, emission=core.hexc("#ffd23f"),
                      emission_strength=2.2)
BAR_GREY = mats.principled("BarGrey", core.hexc("#4a4f5a"), roughness=0.3, coat=0.6, coat_rough=0.15,
                           emission=core.hexc("#5a606c"), emission_strength=0.25)
BAR_YEL = mats.principled("BarYellow", core.hexc("#ffc81a"), roughness=0.3, coat=0.6, coat_rough=0.12,
                          emission=core.hexc("#ffb800"), emission_strength=0.55)
TRACK = mats.principled("Track", core.hexc("#15171c"), roughness=0.45, coat=0.3)

root = core.empty("Board")
root.rotation_euler = (math.radians(90), 0, 0)  # 局所 +Z をカメラ（-Y）へ
X0, L = -1.05, 2.0  # 棒の左端と、100% の長さ
BH = 0.085


def t(name, body, size, mat, x, y, bold=True, align="LEFT", extrude=0.003):
    o = text.text(name, body, size=size, bold=bold, mat=mat, align_x=align, extrude=extrude)
    o.parent = root
    o.location = (x, y, 0)
    return o


def appear(o, f, dur=12, axis="all"):
    end = tuple(o.scale)
    z = (0, 0, 0) if axis == "all" else (end[0], 0, end[2])
    core.animate(o, "scale", [(1, z), (f, z), (f + dur, end)], kind="outCubic")


def bar(name, frac, y, mat):
    track = geo.prism(f"{name}Track", L, BH, 0.012, BH / 2, z0=-0.012, bevel=0.002, bevel_seg=2)
    track.parent = root
    track.location = (X0 + L / 2, y, -0.004)
    mats.assign(track, TRACK)
    hold = core.empty(f"{name}Hold", parent=root)
    hold.location = (X0, y, 0)
    b = geo.prism(name, L * frac, BH, 0.02, BH / 2, z0=-0.01, bevel=0.003, bevel_seg=2)
    b.parent = hold
    b.location = (L * frac / 2, 0, 0)
    mats.assign(b, mat)
    return hold


def counter(name, final, y, size, mat, f0, f1, bar_len):
    """数字を 1 ずつ数え上げる。0..final の文字を作り、表示を切り替える。棒の先に付いて動く。"""
    holder = core.empty(f"{name}Hold", parent=root)
    holder.location = (X0 + 0.04, y, 0)
    objs = []
    for v in range(final + 1):
        o = text.text(f"{name}{v}", f"{v}%", size=size, mat=mat, extrude=0.003)
        o.parent = holder
        o.hide_render = True
        objs.append(o)
    fr = list(range(f0, f1 + 1))
    shown = {}
    for f in fr:
        tt = core.ease((f - f0) / max(1, f1 - f0), "outCubic")
        shown[f] = int(round(final * tt))
    for v, o in enumerate(objs):
        frames = [f for f in fr if shown[f] == v]
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=1)
        if v == final:
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=frames[0] if frames else f1)
            continue
        if not frames:
            continue
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=frames[0])
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=frames[-1] + 1)
    core.animate(holder, "location", [(1, (X0 + 0.05, y, 0)), (f0, (X0 + 0.05, y, 0)),
                                      (f1, (X0 + bar_len + 0.05, y, 0))], kind="outCubic")
    return holder


title = t("Title", "技術用語の再現率", 0.1, WHITE, X0, 0.66)
appear(title, 8)
sub = t("Sub", "AmiVoice API 会話_汎用エンジン", 0.042, GREY, X0, 0.52, bold=False)
appear(sub, 14)

# 辞書なし
l1 = t("L1", "辞書なし（75 語中 20 語）", 0.05, GREY, X0, 0.33, bold=False)
appear(l1, 70)
b1 = bar("Bar1", 0.267, 0.22, BAR_GREY)
F1A, F1B = 78, 108
core.animate(b1, "scale", [(1, (0, 0, 0)), (F1A - 1, (0, 0, 0)), (F1A, (0.01, 1, 1)), (F1B, (1, 1, 1))], kind="outCubic")
c1 = counter("V1_", 27, 0.22, 0.085, GREY, F1A, F1B, L * 0.267)

# スライドから作った辞書
l2 = t("L2", "スライドから作った辞書（75 語中 73 語）", 0.05, WHITE, X0, 0.03)
appear(l2, 124)
b2 = bar("Bar2", 0.973, -0.08, BAR_YEL)
F2A, F2B = 132, 178
core.animate(b2, "scale", [(1, (0, 0, 0)), (F2A - 1, (0, 0, 0)), (F2A, (0.01, 1, 1)), (F2B, (1, 1, 1))], kind="outCubic")
c2 = counter("V2_", 97, -0.08, 0.11, YEL, F2A, F2B, L * 0.973)

# 文字誤り率
cer = t("CER", "文字誤り率（CER）  14.1% → 3.1%", 0.056, WHITE, X0, -0.36, bold=False)
appear(cer, 200)
foot = t("Foot", "合成音声の模擬 LT 3 本で測った値。辞書は Claude がスライドから作ったもの", 0.034, GREY, X0, -0.5,
         bold=False)
appear(foot, 214)

# 背景: 会場の絵をぼかして奥へ
PLATE = os.path.join(core.VIDEO, "out", "plates", "venue_aud_blur.png")
if os.path.exists(PLATE):
    pm = bpy.data.materials.new("Plate")
    nt = pm.node_tree
    nt.nodes.clear()
    o_ = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(PLATE, check_existing=True)
    nt.links.new(tx.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 0.25
    nt.links.new(em.outputs["Emission"], o_.inputs["Surface"])
    pl = geo.plane("Plate", 16.0, 9.0)
    pl.rotation_euler = (math.radians(90), 0, 0)
    pl.location = (0.4, 7.0, 0.6)
    mats.assign(pl, pm)

venue.light("Key", "AREA", (-1.8, -2.4, 1.6), target=(0, 0, 0), power=60, color=(1.0, 0.95, 0.9), size=2.5)
venue.light("Rim", "AREA", (1.6, -0.6, 1.4), target=(0, 0, 0), power=50, color=(0.75, 0.85, 1.0), size=2.0)

cam = core.camera(lens=40, fstop=2.8)
focus = core.empty("Focus", location=(0.1, 0, 0.1))
cam.data.dof.focus_object = focus
look = core.empty("Look")
core.path_move(cam, [(-0.75, -3.25, 0.32), (-0.3, -3.05, 0.2), (0.12, -2.9, 0.12)], 1, N, kind="inOutSine")
core.animate(look, "location", [(1, (-0.05, 0, 0.12)), (N, (0.06, 0, 0.08))], kind="inOutSine")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.0012, scale=55.0, seed=6)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s06"))
