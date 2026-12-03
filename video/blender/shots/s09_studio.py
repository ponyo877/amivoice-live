"""S09（参加者の PC、まとめ）と S11（振り返り）: 撮影台の上のノート PC。

--mode viewer: 参加者の画面の実際の収録（take3 の viewer-pc.mp4）。字幕の横の「ここまでのまとめ」が更新される所へ寄る。
--mode report: 振り返りの画面の実際の収録（take3 の report.mp4）。
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import core, mats, props, scenes, venue  # noqa: E402

args = core.parse_args()
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = argv[argv.index("--mode") + 1] if "--mode" in argv else "viewer"
DUR = 12.0 if MODE == "viewer" else 8.5
N = core.sec(DUR) + 12
scene = core.reset(N, f"s09_{MODE}")
core.setup_render(scene, args, samples=128, look="AgX - High Contrast", exposure=0.0, motion_blur=False)
# カメラがゆっくり寄るだけなので、モーションブラーとレイトレースは見た目にほぼ効かない。切ると 1 コマが約半分になる
# （64 サンプルで 28 秒 → 14 秒、絵の差は PSNR 44 dB。video/findings.md）
scene.eevee.use_raytracing = False
core.setup_post(scene, bloom=0.3, bloom_threshold=1.0, vignette=0.45)

# ホリゾント（床から壁へ丸く立ち上がる背景）
me = bpy.data.meshes.new("Cyc")
bm = bmesh.new()
prof = [(-4, -4, 0), (-4, 1.2, 0)]
for i in range(1, 17):
    a = math.radians(90 * i / 16)
    prof.append((-4, 1.2 + 0.9 * math.sin(a), 0.9 - 0.9 * math.cos(a)))
prof.append((-4, 2.1, 4))
vl = [bm.verts.new(p) for p in prof]
vr = [bm.verts.new((4, p[1], p[2])) for p in prof]
for i in range(len(prof) - 1):
    bm.faces.new((vl[i], vr[i], vr[i + 1], vl[i + 1]))
bm.to_mesh(me)
bm.free()
me.shade_smooth()
cyc = core.link(bpy.data.objects.new("Cyc", me))
mats.assign(cyc, mats.principled("CycMat", core.hexc("#121317"), roughness=0.34, coat=0.25, coat_rough=0.2))

clip = scenes.VIEWER_PC if MODE == "viewer" else scenes.REPORT
offset = 96.0 if MODE == "viewer" else 3.0
lp = props.Laptop(screen_path=clip, open_deg=108, frame_offset=scenes.offset_frames(offset),
                  screen_strength=1.35 if MODE == "viewer" else 1.05)
lp.root.rotation_euler.z = math.radians(-24 if MODE == "viewer" else 18)
# 寄ったときに主光の映り込みが文字にかぶらないよう、画面のガラスの反射を弱める
for nd in lp.screen_mat.node_tree.nodes:
    if nd.type == "BSDF_PRINCIPLED":
        nd.inputs["Specular IOR Level"].default_value = 0.08
        nd.inputs["Roughness"].default_value = 0.38  # 映り込みを面でぼかす（低反射の画面のように）
bpy.context.view_layer.update()
M = lp.display.matrix_world
C = M.translation.copy()
n = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
if n.y > 0:
    n = -n  # 画面は手前（-Y の側）を向く
vright = (-n).cross(Vector((0, 0, 1))).normalized()  # 画面を見る人の右
up = vright.cross(-n).normalized()
base = lp.root.matrix_world.translation

# 光: 大きな柔らかい主光（左上）、細長い縁の光（右奥）、映り込み用の天井の板、床に落ちる画面の色
venue.light("Key", "AREA", (-1.0, -0.7, 0.95), target=tuple(base), power=38, color=venue.kelvin(5600), size=1.3,
            size_y=0.9, volume=0.0)
venue.light("Rim", "AREA", (0.75, 0.55, 0.45), target=tuple(base + Vector((0, 0, 0.08))), power=15,
            color=venue.kelvin(7200), size=0.12, size_y=1.1, volume=0.0)
venue.light("Top", "AREA", (0.0, 0.15, 1.3), target=tuple(base), power=6, color=venue.kelvin(6000), size=1.6,
            diffuse=0.0, volume=0.0, shadow=False)
venue.light("Accent", "SPOT", (0.9, 1.6, 1.2), target=(0.0, 1.9, 0.5), power=120, color=core.hexc("#ffd23f")[:3],
            spot_size=50, blend=0.9, volume=0.0)

focus = core.empty("Focus")
cam = core.camera(lens=50, fstop=2.8)
cam.data.dof.focus_object = focus
look = core.empty("Look")
if MODE == "viewer":
    # 3/4 の位置から、画面の右側（まとめ）へ寄る
    p0 = base + Vector((0.62, -0.78, 0.33))
    p1 = C + n * 0.62 + vright * 0.22 + up * 0.12
    p2 = C + n * 0.36 + vright * 0.085 + up * 0.03
    core.path_move(cam, [p0, p1, p2], 1, N, kind="inOutSine")
    tgt = C + vright * 0.075 + up * 0.005
    core.animate(look, "location", [(1, tuple(base + Vector((0, 0.02, 0.07)))), (N, tuple(tgt))], kind="inOutSine")
    core.animate(focus, "location", [(1, tuple(C)), (N, tuple(tgt))], kind="inOutSine")
    core.animate(cam.data, "dof.aperture_fstop", [(1, 2.8), (N, 2.0)], kind="inOutSine")
else:
    # 低い位置から、画面を見上げつつ回り込む
    p0 = C + n * 0.85 - vright * 0.42 + up * -0.05
    p1 = C + n * 0.7 - vright * 0.15 + up * 0.0
    p2 = C + n * 0.58 + vright * 0.05 + up * 0.04
    core.path_move(cam, [p0, p1, p2], 1, N, kind="inOutSine")
    core.animate(look, "location", [(1, tuple(C - up * 0.02)), (N, tuple(C))], kind="inOutSine")
    core.animate(focus, "location", [(1, tuple(C)), (N, tuple(C))], kind="linear")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.0012, scale=55.0, seed=9)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s09" if MODE == "viewer" else "s11"))
