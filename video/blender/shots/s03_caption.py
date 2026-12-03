"""S03（崩れた字幕）と S05（辞書で直った字幕）。

--mode broken: 辞書なしの実際の認識結果が、ライブ字幕のように区切りごとに現れ、崩れた語が赤く揺れる。
--mode fixed : 同じ行から崩れた語が抜け、辞書で直った語（blockConcurrencyWhile、fetch）が黄色の下線とともに入る。

文はどちらも記録した実際の認識結果（docs/zenn/article.md の表と同じ）。
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import core, geo, mats, text, venue  # noqa: E402

args = core.parse_args()
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = argv[argv.index("--mode") + 1] if "--mode" in argv else "broken"
DUR = 9.5 if MODE == "broken" else 9.0
N = core.sec(DUR) + 12
scene = core.reset(N, f"s_caption_{MODE}")
core.setup_render(scene, args, samples=96, look="AgX - High Contrast", exposure=0.0)
core.setup_post(scene, bloom=0.55, bloom_threshold=0.75, bloom_size=0.75, vignette=0.5, dispersion=0.008)
world = scene.world.node_tree.nodes["Background"]
world.inputs["Color"].default_value = core.hexc("#05070c")
world.inputs["Strength"].default_value = 1.0

WHITE = mats.principled("CapWhite", core.hexc("#f4f5f7"), roughness=0.35, emission=core.hexc("#ffffff"),
                        emission_strength=1.6)
RED = mats.principled("CapRed", core.hexc("#ff6a5c"), roughness=0.35, emission=core.hexc("#ff4b3e"),
                      emission_strength=2.2)
YEL = mats.emission("CapYellow", core.hexc("#ffd23f"), 6.0)
GREY = mats.principled("CapGrey", core.hexc("#8a8f99"), roughness=0.5, emission=core.hexc("#9aa0aa"),
                       emission_strength=0.5)

root = core.empty("CaptionRoot")
root.rotation_euler = (math.radians(90), 0, 0)  # 文字の面を -Y（カメラ）へ向ける
K = 0.3125  # 文字は 0.16 の単位で組み、親ごと縮める（一番長い行が 1.44 m）
root.scale = (K, K, K)
SIZE = 0.16
L1_Y, L2_Y = 0.13, -0.13

# 1 行目: 崩れた語を区切って並べる。2 行目は直す必要がない
broken = [("bcw", "ブロック今かれん氏while", RED), ("a", "の中で、外部への", WHITE), ("fetch", "設置", RED),
          ("b", "を待つと、", WHITE)]
fixed = [("bcw", "blockConcurrencyWhile", WHITE), ("a", "の中で、外部への", WHITE), ("fetch", "fetch", WHITE),
         ("b", "を待つと、", WHITE)]
line2 = [("c", "その間、他のリクエストが全部止まってしまいます。", WHITE)]

objs_b, spans_b, tot_b = text.line(broken, size=SIZE, origin=(0, L1_Y, 0), extrude=0.012, bevel=0.0015)
objs_2, spans_2, tot_2 = text.line(line2, size=SIZE, origin=(0, L2_Y, 0), extrude=0.012, bevel=0.0015)
for o in list(objs_b.values()) + list(objs_2.values()):
    o.parent = root

# 2 行のどちらも左端をそろえる（字幕と同じ左寄せ）
left = -max(tot_b, tot_2) / 2
for key, o in objs_b.items():
    o.location.x = left + (spans_b[key][0] + tot_b / 2)
for key, o in objs_2.items():
    o.location.x = left + (spans_2[key][0] + tot_2 / 2)

# 辞書なしであることの注記（小さく、下に）
note = text.text("Note", "辞書なし / AmiVoice API 会話_汎用エンジンの実際の認識結果", size=0.07, bold=False, mat=GREY)
note.parent = root
note.location = (left, -0.42, 0)
note_f = text.text("NoteF", "スライドから作った辞書 / 同じ音声の実際の認識結果", size=0.07, bold=False, mat=GREY)
note_f.parent = root
note_f.location = (left, -0.42, 0)
note_f.scale = (0, 0, 0) if MODE == "fixed" else (0, 0, 0)


def reveal(o, f, dur=6):
    """区切りがライブ字幕のように現れる（下からわずかに上がりながら、拡大）。"""
    end = o.location.copy()
    core.animate(o, "location", [(1, tuple(end - Vector((0, 0.03, 0)))), (f, tuple(end - Vector((0, 0.03, 0)))),
                                 (f + dur, tuple(end))], kind="outCubic")
    core.animate(o, "scale", [(1, (0, 0, 0)), (f, (0.0, 0.0, 0.0)), (f + 1, (0.9, 0.9, 0.9)), (f + dur, (1, 1, 1))],
                 kind="outCubic")


rng = random.Random(4)


def jitter(o, f0, f1, amp=0.006):
    """崩れた語を小刻みに揺らす（拍ごとに位置を跳ばす、CONSTANT）。"""
    base = o.location.copy()
    for f in range(f0, f1, 3):
        o.location = base + Vector((rng.uniform(-amp, amp), rng.uniform(-amp, amp) * 0.6, 0))
        o.keyframe_insert("location", frame=f)
    o.location = base
    o.keyframe_insert("location", frame=f1)


if MODE == "broken":
    # 1.0 秒から区切りごとに現れる（ナレーションは 1 秒後に始まる）
    t = 18
    for key in ("bcw", "a", "fetch", "b"):
        reveal(objs_b[key], t)
        t += 9
    reveal(objs_2["c"], t + 4)
    reveal(note, t + 22, dur=10)
    # 赤い波線（崩れた語の下）
    for key in ("bcw", "fetch"):
        x0, w = spans_b[key]
        ul = text.underline(f"UL_{key}", 0, w, L1_Y - 0.105, 0.006, RED)
        ul.parent = root
        ul.location.x = objs_b[key].location.x
        core.animate(ul, "scale", [(1, (0, 1, 1)), (core.sec(3.2), (0, 1, 1)), (core.sec(4.0), (1, 1, 1))],
                     kind="outCubic")
    # 揺れは、スケールのアニメーションと別に、親の Empty を揺らして付ける
    for key in ("bcw", "fetch"):
        o = objs_b[key]
        holder = core.empty(f"J_{key}")
        holder.parent = root
        holder.location = (0, 0, 0)
        o.parent = holder
        jitter(holder, core.sec(3.6), N, amp=0.005)
else:
    # 最初は崩れた行が全部出ている。1.2 秒で崩れた語が砕けて消え、直った語が入り、黄色の下線が引かれる
    objs_f, spans_f, tot_f = text.line(fixed, size=SIZE, origin=(0, L1_Y, 0), extrude=0.012, bevel=0.0015)
    for o in objs_f.values():
        o.parent = root
    for key, o in objs_f.items():
        o.location.x = left + (spans_f[key][0] + tot_f / 2)
    f_break, f_in = core.sec(1.6), core.sec(2.3)
    core.animate(note, "scale", [(1, (1, 1, 1)), (f_break, (1, 1, 1)), (f_break + 6, (1, 0, 1))], kind="inCubic")
    core.animate(note_f, "scale", [(1, (1, 0, 1)), (f_in + 16, (1, 0, 1)), (f_in + 24, (1, 1, 1))], kind="outCubic")
    for key in ("bcw", "fetch"):
        o = objs_b[key]
        core.animate(o, "scale", [(1, (1, 1, 1)), (f_break, (1, 1, 1)), (f_break + 8, (1.15, 0.0, 1.0))],
                     kind="inCubic")
        core.animate(o, "location", [(1, tuple(o.location)), (f_break, tuple(o.location)),
                                     (f_break + 8, tuple(o.location + Vector((0, 0.05, 0.25))))], kind="inCubic")
        x0, w = spans_b[key]
        ulr = text.underline(f"ULR_{key}", 0, w, L1_Y - 0.105, 0.006, RED)
        ulr.parent = root
        ulr.location.x = o.location.x
        core.animate(ulr, "scale", [(1, (1, 1, 1)), (f_break - 4, (1, 1, 1)), (f_break + 2, (0, 1, 1))], kind="inCubic")
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=f_break + 7)
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=f_break + 8)
    # 崩れていない区切りは、新しい並びの位置へ滑る
    for key in ("a", "b"):
        o = objs_b[key]
        dst = objs_f[key].location.copy()
        core.animate(o, "location", [(1, tuple(o.location)), (f_break + 2, tuple(o.location)),
                                     (f_in + 10, tuple(dst))], kind="inOutCubic")
        objs_f[key].hide_render = True
        objs_f[key].hide_viewport = True
    for i, key in enumerate(("bcw", "fetch")):
        o = objs_f[key]
        end = o.location.copy()
        f = f_in + i * 6
        core.animate(o, "scale", [(1, (0, 0, 0)), (f, (0, 0, 0)), (f + 10, (1, 1, 1))], kind="outBack")
        core.animate(o, "location", [(1, tuple(end + Vector((0, -0.04, 0.2)))), (f, tuple(end + Vector((0, -0.04, 0.2)))),
                                     (f + 10, tuple(end))], kind="outCubic")
        x0, w = spans_f[key]
        ul = text.underline(f"ULY_{key}", 0, w, L1_Y - 0.105, 0.009, YEL)
        ul.parent = root
        ul.location.x = o.location.x
        core.animate(ul, "scale", [(1, (0, 1, 1)), (f + 8, (0, 1, 1)), (f + 22, (1, 1, 1))], kind="outCubic")

# 背景: 会場の絵（S02 の 1 コマ）を奥に大きく置く。被写界深度で溶け、字幕が会場に浮かんでいるように見せる
PLATE = os.path.join(core.VIDEO, "out", "plates", "venue_aud_blur.png")  # 先にぼかした絵（文字を読めなくする）
if os.path.exists(PLATE):
    pm = bpy.data.materials.new("Plate")
    nt = pm.node_tree
    nt.nodes.clear()
    o_ = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(PLATE, check_existing=True)
    nt.links.new(tx.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 0.4
    nt.links.new(em.outputs["Emission"], o_.inputs["Surface"])
    pl = geo.plane("Plate", 16.0, 9.0)
    pl.rotation_euler = (math.radians(90), 0, 0)
    pl.location = (0.6, 7.0, 0.9)
    mats.assign(pl, pm)

# 文字の縁を拾う光（上から冷たいリム、手前の下から弱い暖色）
venue.light("TextRim", "AREA", (0.0, 0.8, 1.0), target=(0, 0, 0), power=40, color=(0.8, 0.88, 1.0), size=2, size_y=0.4)
venue.light("TextKey", "AREA", (-1.0, -1.5, 0.5), target=(0, 0, 0), power=20, color=(1.0, 0.92, 0.85), size=1.5)

# カメラ: 崩れた語の斜め前から始め、引きながら正面へ回る（broken）。fixed は全体から直った語へ寄る
W = lambda x, y: (x * K, 0.0, y * K)  # 文字の局所座標（0.16 単位）から世界座標へ
bcw_x = objs_b["bcw"].location.x + spans_b["bcw"][1] / 2
mid_x = left + max(tot_b, tot_2) / 2
cam = core.camera(lens=50, fstop=2.0)
focus = core.empty("Focus", location=W(bcw_x, L1_Y))
cam.data.dof.focus_object = focus
look = core.empty("Look")
if MODE == "broken":
    core.path_move(cam, [(bcw_x * K - 0.55, -1.25, 0.16), (bcw_x * K - 0.25, -1.9, 0.08), (mid_x * K, -2.55, 0.03)],
                   1, N, kind="inOutSine")
    core.animate(look, "location", [(1, W(bcw_x, L1_Y)), (N, W(mid_x, 0.0))], kind="inOutSine")
    core.animate(focus, "location", [(1, W(bcw_x, L1_Y)), (N, W(bcw_x + 0.6, L1_Y))], kind="inOutSine")
else:
    fx = left + tot_f / 2
    bx = objs_f["bcw"].location.x + spans_f["bcw"][1] / 2
    # 崩れた語の寄りから始め、直った文の全体が入るまで引く（S03 の終わりと逆の動き）
    core.path_move(cam, [(bx * K - 0.15, -1.6, 0.1), (fx * K - 0.1, -2.05, 0.06), (fx * K + 0.05, -2.5, 0.03)],
                   1, N, kind="inOutSine")
    core.animate(look, "location", [(1, W(bx, L1_Y)), (N, W(fx, 0.0))], kind="inOutSine")
    core.animate(focus, "location", [(1, W(bx, L1_Y)), (N, W(fx - 0.4, L1_Y))], kind="inOutSine")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.0012, scale=55.0, seed=3)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s03" if MODE == "broken" else "s05b"))
