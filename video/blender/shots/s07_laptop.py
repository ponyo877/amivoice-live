"""S07（9.4 秒）: 演台のノート PC。登壇者の肩越しに、客席を背にした画面へ寄る。

画面は登壇者の画面の実際の収録（take3）を切り詰めたもの（video/out/clips/s07_screen.mp4）:
辞書の表が出る → 辞書を保存 → 配信のタブ → 「配信を始める」 → 字幕が出始める。
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import core, scenes, venue  # noqa: E402

args = core.parse_args()
CLIP = os.path.join(core.VIDEO, "out", "clips", "s07_screen.mp4")
DUR = 9.4
N = core.sec(DUR) + 12
scene = core.reset(N, "s07_laptop")
core.setup_render(scene, args, samples=128, volumes=True, look="AgX - High Contrast", exposure=0.3)
core.setup_post(scene, bloom=0.35, bloom_threshold=0.95, vignette=0.45)
s = scenes.venue_scene(present_at=150.0, haze=0.010, phones=12, laptop_screen=CLIP, laptop_at=0.0)
lp = s["laptop"]
# 収録の映像は 1 コマ目から流す。編集で前後に余白を取るので、6 コマ遅らせて頭の静止を作る
lp.screen_mat.node_tree.nodes["Image Texture"].image_user.frame_start = 7
from lib import mats  # noqa: E402
mats.screen_strength(lp.screen_mat).default_value = 1.5
bpy.context.view_layer.update()

M = lp.display.matrix_world
C = M.translation.copy()
n = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
user = Vector((math.sin(math.radians(16)), math.cos(math.radians(16)), 0))
if n.dot(user) < 0:
    n = -n
right = n.cross(Vector((0, 0, 1))).normalized()  # 画面を見る人の右
up = right.cross(n).normalized()

# 画面の光を受ける、ノート PC のための弱いあかり（演台の上の舞台照明の名残り）
venue.light("LaptopWash", "AREA", tuple(C + n * 0.6 + up * 0.9 - right * 0.4), target=tuple(C), power=18,
            color=venue.kelvin(4200), size=0.8)

# アルミと天板に映り込ませる、拡散を持たない光の板（客席の側の上に置く。映り込みだけを作る）
base = lp.root.matrix_world.translation
venue.light("ReflCard", "AREA", tuple(base - n * 0.55 + Vector((0, 0, 0.75))), target=tuple(base), power=7,
            color=venue.kelvin(5200), size=1.4, size_y=0.5, diffuse=0.0, volume=0.0, shadow=False)
focus = core.empty("Focus", location=C)
cam = core.camera(lens=50, fstop=2.0, focus=focus)
p0 = C + n * 1.05 + right * 0.50 + up * 0.30
p1 = C + n * 0.80 + right * 0.30 + up * 0.18
p2 = C + n * 0.58 + right * 0.10 + up * 0.10
core.path_move(cam, [p0, p1, p2], 1, N, kind="inOutSine")
look = core.empty("Look")
core.animate(look, "location", [(1, tuple(C - up * 0.03 - right * 0.04)), (N, tuple(C + up * 0.045))],
             kind="inOutSine")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.0015, scale=50.0, seed=7)
if os.environ.get("DBG"):
    exec(open(os.environ["DBG"]).read())
    sys.exit(0)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s07"))
