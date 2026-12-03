"""S04（スライドから用語と読みを抜き出す）と S05 の前半（辞書を AmiVoice API の単語登録へ渡す）を、1 本の続いたショットで。

- 模擬 LT「Cloudflare Workers で勉強会のリアルタイムチャットを作って分かったこと」の実際のスライド 9 枚が、弧を描いて浮かぶ。
- スライドの中の用語に黄色の印が走り、そこから語と読みのカードが浮き上がって手前に表を作る。
  語、読み、ページは、Claude がこのスライドから実際に作った辞書（eval/data/workers.slides.dict.json）の値。
  語の位置は PDF の文字の座標（pdftotext -bbox）から取った。
- 表が束になり、右の音の帯（AmiVoice API の単語登録）へ流れ込み、帯が黄色に変わる。
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

from lib import core, geo, mats, text, venue  # noqa: E402

args = core.parse_args()
DUR = 12.5
N = core.sec(DUR) + 12
scene = core.reset(N, "s04_dict")
core.setup_render(scene, args, samples=96, look="AgX - High Contrast", exposure=0.0)
core.setup_post(scene, bloom=0.4, bloom_threshold=0.85, bloom_size=0.72, vignette=0.5, dispersion=0.006)
world = scene.world.node_tree.nodes["Background"]
world.inputs["Color"].default_value = core.hexc("#05070c")
world.inputs["Strength"].default_value = 1.0
rng = random.Random(11)

SLIDES = os.path.join(core.ASSETS, "slides")
DICT = json.load(open(os.path.join(core.ROOT, "eval", "data", "workers.slides.dict.json")))
READING = {t["written"]: t["readings"][0] for t in DICT["terms"]}
SOURCE = {t["written"]: t["source"] for t in DICT["terms"]}

# 用語と、スライドの中の位置（ページ, x0, x1, y の中心。PDF の座標を 0..1 にした値）
TERMS = [
    ("blockConcurrencyWhile", 6, 0.105, 0.406, 0.302),
    ("fetch", 6, 0.498, 0.564, 0.302),
    ("setAlarm", 6, 0.530, 0.644, 0.378),
    ("Cron Triggers", 6, 0.238, 0.413, 0.378),
    ("Durable Objects", 3, 0.075, 0.386, 0.140),
    ("WebSocket", 3, 0.188, 0.333, 0.454),
    ("Hibernation API", 4, 0.075, 0.377, 0.140),
    ("SQLite", 5, 0.258, 0.384, 0.140),
    ("Wrangler", 7, 0.105, 0.221, 0.302),
]

# ---- スライド（弧に並べる。原点を向く） ----
SW, SH, R = 1.6, 0.9, 5.0


def slide_mat(i):
    m = bpy.data.materials.new(f"Slide{i}")
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(SLIDES, f"workers-{i}.png"), check_existing=True)
    tex.extension = "EXTEND"
    # 後半（音の帯の場面）でスライドを暗くするための掛け算。Factor を 0 から 1 へ動かす
    dim = nt.nodes.new("ShaderNodeMix")
    dim.name = "Dim"
    dim.data_type = "RGBA"
    dim.blend_type = "MULTIPLY"
    dim.inputs[0].default_value = 0.0
    dim.inputs[7].default_value = (0.07, 0.07, 0.08, 1.0)
    nt.links.new(tex.outputs["Color"], dim.inputs[6])
    nt.links.new(dim.outputs[2], p.inputs["Base Color"])
    nt.links.new(dim.outputs[2], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.5
    p.inputs["Roughness"].default_value = 0.35
    p.inputs["Coat Weight"].default_value = 0.4
    return m


slides = {}
for i in range(1, 10):
    th = math.radians((i - 5) * 21)
    root = core.empty(f"SlideRoot{i}")
    root.location = (R * math.sin(th), R * math.cos(th) + rng.uniform(-0.25, 0.25), rng.uniform(-0.18, 0.22))
    root.rotation_euler = (math.radians(90), 0, -th)
    pl = geo.plane(f"Slide{i}", SW, SH)
    pl.parent = root
    mats.assign(pl, slide_mat(i))
    # 縁（薄い黒の額）
    fr = geo.prism(f"SlideFrame{i}", SW + 0.03, SH + 0.03, 0.012, 0.012, z0=-0.0125)
    fr.parent = root
    mats.assign(fr, mats.principled(f"Frame{i}", core.hexc("#0b0c0f"), roughness=0.4, coat=0.5))
    slides[i] = root
bpy.context.view_layer.update()


def on_slide(page, u, v, lift=0.004):
    """スライドの UV（左上が 0,0）から世界座標へ。"""
    root = slides[page]
    local = Vector(((u - 0.5) * SW, (0.5 - v) * SH, lift))
    return root.matrix_world @ local


# ---- 材質 ----
WHITE = mats.principled("CardWhite", core.hexc("#f4f5f7"), roughness=0.4, emission=core.hexc("#ffffff"),
                        emission_strength=1.2)
YEL_T = mats.principled("CardYellow", core.hexc("#ffd23f"), roughness=0.4, emission=core.hexc("#ffd23f"),
                        emission_strength=1.6)
GREY = mats.principled("CardGrey", core.hexc("#8a8f99"), roughness=0.5, emission=core.hexc("#9aa0aa"),
                       emission_strength=0.4)
PLATE = mats.principled("CardPlate", core.hexc("#14161b"), roughness=0.32, coat=0.35, coat_rough=0.18)
ACCENT = mats.emission("CardAccent", core.hexc("#ffd23f"), 5.0)
HL = mats.emission("Highlight", core.hexc("#ffd23f"), 3.0)

# ---- カード（語、読み、ページ。アプリの辞書の表と同じ並び） ----
CW, CH = 1.34, 0.118
S_W, S_R, S_P = 0.042, 0.033, 0.026
X_W, X_R = 0.06, 0.66


def make_card(i, written):
    root = core.empty(f"Card{i}")
    parts = []
    plate = geo.prism(f"CardPlate{i}", CW, CH, 0.01, 0.018, z0=-0.01, bevel=0.002, bevel_seg=2)
    plate.parent = root
    plate.location.x = CW / 2
    mats.assign(plate, PLATE)
    parts.append(plate)
    acc = geo.box(f"CardAcc{i}", 0.006, CH * 0.62, 0.004, location=(0.026, 0, 0.001))
    acc.parent = root
    mats.assign(acc, ACCENT)
    parts.append(acc)
    tw = text.text(f"CardW{i}", written, size=S_W, extrude=0.0012, mat=WHITE)
    tw.parent = root
    tw.location = (X_W, 0, 0.0005)
    tr = text.text(f"CardR{i}", READING[written], size=S_R, extrude=0.0008, bold=False, mat=YEL_T)
    tr.parent = root
    tr.location = (X_R, 0, 0.0005)
    parts.append(tr)
    tp = text.text(f"CardP{i}", SOURCE[written], size=S_P, bold=False, mat=GREY, align_x="RIGHT")
    tp.parent = root
    tp.location = (CW - 0.03, 0, 0.0005)
    parts.append(tp)
    return root, text.advance(written, S_W), parts


# 表の位置: カメラの最後の位置（y=-4.4）の手前に、原点の側（-Y 向き）を向けて置く
LIST_C = Vector((-0.15, -1.3, 0.02))
ROW = 0.138
F_LIFT0, F_STAG, F_FLY = 82, 7, 42
cards = []
for i, (w, page, u0, u1, v) in enumerate(TERMS):
    root, ww, parts = make_card(i, w)
    # 始まり: 語の左端に合わせ、語の幅に合うよう縮める
    start = on_slide(page, u0, v, lift=0.01) - (slides[page].matrix_world.to_3x3() @ Vector((X_W, 0, 0))) * (
        (u1 - u0) * SW / ww)
    s0 = (u1 - u0) * SW / ww
    rot0 = slides[page].rotation_euler.copy()
    end = LIST_C + Vector((-CW / 2, 0, (len(TERMS) / 2 - 0.5 - i) * ROW))
    rot1 = Euler((math.radians(90), 0, 0))
    f0 = F_LIFT0 + i * F_STAG
    f1 = f0 + F_FLY
    mid = start.lerp(end, 0.45) + Vector((0, -0.2, 0.08 + 0.03 * i))
    core.animate(root, "location", [(1, tuple(start)), (f0, tuple(start))], kind="linear")
    core.path_move(root, [start, mid, end], f0, f1, kind="inOutCubic")
    core.animate(root, "rotation_euler", [(1, tuple(rot0)), (f0, tuple(rot0)), (f1, tuple(rot1))], kind="inOutCubic")
    core.animate(root, "scale", [(1, (0, 0, 0)), (f0 - 1, (0, 0, 0)), (f0, (s0, s0, s0)), (f1, (1, 1, 1))],
                 kind="inOutCubic")
    cards.append(dict(root=root, end=end, page=page))
    # 語だけが先に剥がれ、飛びながら板と読みが育つ
    for k, o in enumerate(parts):
        fa = f0 + 8 + 3 * k
        core.animate(o, "scale", [(1, (0, 0, 0)), (fa, (0, 0, 0)), (fa + 16, (1, 1, 1))], kind="outCubic")

    # 黄色の印: スライドの語の上を左から走る（カードが浮く少し前）
    hl = text.underline(f"HL{i}", 0, (u1 - u0) * SW + 0.01, 0, 0.008, HL, depth=0.002)
    hl.parent = slides[page]
    hl.location = ((u0 - 0.5) * SW - 0.005, (0.5 - v) * SH - 0.034, 0.003)
    hf = f0 - 26
    core.animate(hl, "scale", [(1, (0, 1, 1)), (hf, (0, 1, 1)), (hf + 12, (1, 1, 1)), (f0 + 4, (1, 1, 1)),
                               (f0 + 16, (1, 0.0, 1))], kind="outCubic")

# ---- 音の帯（AmiVoice API の単語登録） ----
WAVE_X0, WAVE_X1 = 1.05, 3.45
WAVE_Y, WAVE_Z = LIST_C.y, LIST_C.z
NB = 96
F_STACK, F_SEND, F_GLOW = 232, 262, 296
for m in bpy.data.materials:
    if m.name.startswith("Slide") and "Dim" in m.node_tree.nodes:
        core.animate(m.node_tree, 'nodes["Dim"].inputs[0].default_value', [(1, 0.0), (F_STACK, 0.0), (F_SEND + 24, 1.0)],
                     kind="inOutSine")
bar_mat = bpy.data.materials.new("WaveBar")
nt = bar_mat.node_tree
nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputMaterial")
emi = nt.nodes.new("ShaderNodeEmission")
info = nt.nodes.new("ShaderNodeObjectInfo")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
thr = nt.nodes.new("ShaderNodeValue")
thr.name = "GlowX"
cmp = nt.nodes.new("ShaderNodeMath")
cmp.operation = "LESS_THAN"
mix = nt.nodes.new("ShaderNodeMix")
mix.data_type = "RGBA"
strength = nt.nodes.new("ShaderNodeMix")
strength.data_type = "FLOAT"
nt.links.new(info.outputs["Location"], sep.inputs["Vector"])
nt.links.new(sep.outputs["X"], cmp.inputs[0])
nt.links.new(thr.outputs["Value"], cmp.inputs[1])
nt.links.new(cmp.outputs["Value"], mix.inputs["Factor"])
mix.inputs["A"].default_value = core.hexc("#9fb3cc")
mix.inputs["B"].default_value = core.hexc("#ffd23f")
nt.links.new(cmp.outputs["Value"], strength.inputs["Factor"])
strength.inputs["A"].default_value = 1.4
strength.inputs["B"].default_value = 6.0
nt.links.new(mix.outputs["Result"], emi.inputs["Color"])
nt.links.new(strength.outputs["Result"], emi.inputs["Strength"])
nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
thr.outputs["Value"].default_value = WAVE_X0 - 0.2
core.animate(nt, 'nodes["GlowX"].outputs[0].default_value',
             [(1, WAVE_X0 - 0.2), (F_GLOW, WAVE_X0 - 0.2), (F_GLOW + 40, WAVE_X1 + 0.2)], kind="inOutSine")

bar_me = geo.box("BarProto", 0.011, 0.011, 1.0).data
wave_root = core.empty("Wave", location=(0, WAVE_Y, WAVE_Z))
bars = []
for b in range(NB):
    x = WAVE_X0 + (WAVE_X1 - WAVE_X0) * b / (NB - 1)
    ob = core.link(bpy.data.objects.new(f"Bar{b}", bar_me))
    ob.parent = wave_root
    ob.location = (x, 0, 0)
    bars.append((ob, x))
bar_me.materials.append(bar_mat)
bpy.data.objects.remove(bpy.data.objects["BarProto"])
# 帯の高さ: 話し声のような包絡（ゆっくりした山と、細かい揺れ）。帯が光ってからは山が少し高くなる
for b, (ob, x) in enumerate(bars):
    ph = rng.uniform(0, math.tau)
    keys = []
    for f in range(1, N + 1, 2):
        t = f / core.FPS
        env = 0.5 + 0.5 * math.sin(t * 2.1 + x * 3.0) * math.sin(t * 0.7 + x * 1.3)
        h = 0.03 + 0.20 * abs(math.sin(t * 9.0 + ph)) * (0.35 + 0.65 * env)
        edge = min(1.0, (x - WAVE_X0) / 0.35, (WAVE_X1 - x) / 0.35)
        h *= max(0.0, edge)
        boost = 1.0 + 0.6 * core.ease(min(1.0, max(0.0, (f - F_GLOW) / 30)), "inOutSine")
        keys.append((f, (1.0, 1.0, h * boost + 0.006)))
    for f, v in keys:
        ob.scale = v
        ob.keyframe_insert("scale", frame=f)
    core.set_interp(ob, "BEZIER")

lab = text.text("WaveLabel", "AmiVoice API", size=0.085, extrude=0.002, mat=WHITE)
lab.rotation_euler = (math.radians(90), 0, 0)
lab.location = (WAVE_X0, WAVE_Y, WAVE_Z + 0.33)
lab2 = text.text("WaveLabel2", "単語登録（profileWords）", size=0.045, bold=False, mat=GREY)
lab2.rotation_euler = (math.radians(90), 0, 0)
lab2.location = (WAVE_X0, WAVE_Y, WAVE_Z + 0.24)
for o, f in ((wave_root, 222), (lab, 230), (lab2, 236)):
    core.animate(o, "scale", [(1, (0, 0, 0)), (f, (0, 0, 0)), (f + 14, (1, 1, 1))], kind="outCubic")

# 表が束になり、帯の左端へ飛び込む
stack_c = LIST_C + Vector((-CW / 2, 0, 0))
for i, c in enumerate(cards):
    r = c["root"]
    s_end = stack_c + Vector((0, -0.004 * i, 0.012 * (len(cards) / 2 - i)))
    f_a = F_STACK + i * 2
    send = Vector((WAVE_X0 - 0.02, WAVE_Y, WAVE_Z))
    core.animate(r, "location", [(f_a, tuple(c["end"])), (f_a + 22, tuple(s_end)), (F_SEND + i, tuple(s_end)),
                                 (F_SEND + 26 + i, tuple(send))], kind="inOutCubic")
    core.animate(r, "scale", [(F_SEND + i, (1, 1, 1)), (F_SEND + 26 + i, (0.0, 0.0, 0.0))], kind="inCubic")

# ---- 光 ----
venue.light("CardKey", "AREA", (-1.6, -3.6, 1.4), target=tuple(LIST_C), power=55, color=(1.0, 0.95, 0.9), size=2.5)
venue.light("CardRim", "AREA", (1.2, -1.2, 1.6), target=tuple(LIST_C), power=60, color=(0.75, 0.85, 1.0), size=2.0)

# ---- カメラ ----
cam = core.camera(lens=70, fstop=2.2)
focus = core.empty("Focus")
cam.data.dof.focus_object = focus
look = core.empty("Look")
s34 = slides[3].location.lerp(slides[4].location, 0.5)
hero = on_slide(6, 0.25, 0.3)
# カメラは表の面（y=-1.3）より後ろにとどまる。前半は長いレンズでスライドを、後半は短いレンズで表と帯を
core.path_move(cam, [(-0.4, -3.2, 0.1), (0.0, -2.9, 0.1), (0.3, -2.7, 0.1)], 1, 95, kind="inOutSine")
core.path_move(cam, [(0.3, -2.7, 0.1), (0.15, -3.4, 0.09), (0.0, -3.95, 0.08)], 95, 205, kind="inOutSine")
core.path_move(cam, [(0.0, -3.95, 0.08), (0.8, -4.05, 0.07), (1.45, -4.15, 0.08)], 228, N, kind="inOutSine")
core.animate(cam.data, "lens", [(1, 70), (95, 70), (205, 35)], kind="inOutSine")
core.animate(look, "location", [(1, tuple(s34)), (95, tuple(hero)), (185, tuple(LIST_C)), (228, tuple(LIST_C)),
                                (300, (1.6, LIST_C.y, LIST_C.z + 0.05)), (N, (1.75, LIST_C.y, LIST_C.z + 0.05))],
             kind="inOutSine")
core.animate(focus, "location", [(1, tuple(s34)), (95, tuple(hero)), (130, tuple(hero)), (185, tuple(LIST_C)),
                                 (240, tuple(LIST_C)), (300, (1.6, LIST_C.y, LIST_C.z)),
                                 (N, (1.75, LIST_C.y, LIST_C.z))], kind="inOutSine")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.0015, scale=55.0, seed=4)
if os.environ.get("DBG"):
    exec(open(os.environ["DBG"]).read())
    sys.exit(0)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s04"))
