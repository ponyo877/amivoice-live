"""S12（9 秒）: 締め。S01 のマイクへ戻り、会場の明かりが落ちる。手前に、ライブ字幕のように一文字ずつ
「技術の話を、誰にでも届く字幕に。」が出て、題名「amivoice-live」と黄色の下線、使っている技術とリポジトリが続く。
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import core, mats, scenes, text  # noqa: E402

args = core.parse_args()
DUR = 9.0
N = core.sec(DUR) + 12
scene = core.reset(N, "s12_end")
core.setup_render(scene, args, samples=160, volumes=True, look="AgX - High Contrast", exposure=0.2)
core.setup_post(scene, bloom=0.45, bloom_threshold=0.85, vignette=0.5)
s = scenes.venue_scene(present_at=200.0, haze=0.010)
head = s["mic"].head_world()

P = head + Vector((0.62, -1.05, 0.03))
L = head + Vector((0.27, 0.0, 0.0))
d = (L - P).normalized()
cam = core.camera(lens=50, fstop=2.0)
cam.location = P
look = core.empty("Look", location=L)
core.track_to(cam, look)
core.animate(cam, "location", [(1, tuple(P)), (N, tuple(P + d * 0.08))], kind="inOutSine")
core.drift_noise(cam, strength=0.0008, scale=60.0, seed=15)

# 文字の板（カメラから 0.8 m。面をカメラへ向ける）
card = core.empty("EndCard", location=P + d * 0.8)
card.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
card.scale = (0.7, 0.7, 0.7)
focus = core.empty("Focus", location=card.location)
cam.data.dof.focus_object = focus

WHITE = mats.principled("EWhite", core.hexc("#f4f5f7"), roughness=0.4, emission=core.hexc("#ffffff"),
                        emission_strength=1.4)
GREY = mats.principled("EGrey", core.hexc("#8a8f99"), roughness=0.5, emission=core.hexc("#a0a6b0"),
                       emission_strength=0.6)
YEL = mats.emission("EYellow", core.hexc("#ffd23f"), 5.0)


def show_between(o, f_on, f_off=None):
    o.hide_render = True
    o.keyframe_insert("hide_render", frame=1)
    o.hide_render = False
    o.keyframe_insert("hide_render", frame=f_on)
    if f_off is not None:
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=f_off)


# キャッチコピー: 字幕のように左から一文字ずつ。打っている間は末尾にカーソル
TAG = "技術の話を、誰にでも届く字幕に。"
TS = 0.022
tw = text.advance(TAG, TS)
F_T0, F_T1 = 20, 118  # ナレーション（3.8 秒）に合わせて打つ
steps = len(TAG)
for k in range(1, steps + 1):
    body = TAG[:k] + ("|" if k < steps else "")
    o = text.text(f"Tag{k}", body, size=TS, mat=WHITE, extrude=0.0006)
    o.parent = card
    o.location = (-tw / 2, -0.03, 0)
    f_on = F_T0 + int((F_T1 - F_T0) * (k - 1) / steps)
    f_off = F_T0 + int((F_T1 - F_T0) * k / steps) if k < steps else None
    show_between(o, f_on, f_off)

# 題名と下線
F_TITLE = 138
title = text.text("Title", "amivoice-live", size=0.055, mat=WHITE, extrude=0.0012, align_x="CENTER")
title.parent = card
title.location = (0, 0.035, 0)
core.animate(title, "location", [(1, (0, 0.02, 0)), (F_TITLE, (0, 0.02, 0)), (F_TITLE + 18, (0, 0.035, 0))],
             kind="outCubic")
core.animate(title, "scale", [(1, (0, 0, 0)), (F_TITLE - 1, (0, 0, 0)), (F_TITLE, (0.92, 0.92, 0.92)),
                              (F_TITLE + 18, (1, 1, 1))], kind="outCubic")
tlw = text.advance("amivoice-live", 0.055)
ul = text.underline("TitleUL", 0, tlw, 0, 0.0028, YEL, depth=0.0008)
ul.parent = card
ul.location = (-tlw / 2, 0.035 - 0.036, 0)
core.animate(ul, "scale", [(1, (0, 1, 1)), (F_TITLE + 10, (0, 1, 1)), (F_TITLE + 34, (1, 1, 1))], kind="outCubic")

tech = text.text("Tech", "AmiVoice API / Claude / Cloudflare Workers", size=0.0125, bold=False, mat=GREY,
                 align_x="CENTER")
tech.parent = card
tech.location = (0, -0.072, 0)
url = text.text("Url", "github.com/ponyo877/amivoice-live", size=0.0125, bold=False, mat=GREY, align_x="CENTER")
url.parent = card
url.location = (0, -0.092, 0)
for o, f in ((tech, F_TITLE + 30), (url, F_TITLE + 38)):
    core.animate(o, "scale", [(1, (0, 0, 0)), (f - 1, (0, 0, 0)), (f, (1, 0.2, 1)), (f + 12, (1, 1, 1))],
                 kind="outCubic")

# 会場の明かりが落ちる（題名が出る前に）。スクリーンの映像も暗くする
F_DIM0, F_DIM1 = 64, 140
for ob in list(bpy.data.objects):
    if ob.type == "LIGHT":
        e = ob.data.energy
        core.animate(ob.data, "energy", [(1, e), (F_DIM0, e), (F_DIM1, e * 0.18)], kind="inOutSine")
for m in bpy.data.materials:
    if "strength_socket" in m.keys():
        sock = mats.screen_strength(m)
        v = sock.default_value
        path = f'nodes["{m["strength_socket"]}"].inputs[1].default_value'
        core.animate(m.node_tree, path, [(1, v), (F_DIM0, v), (F_DIM1, v * 0.06)], kind="inOutSine")
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s12"))
