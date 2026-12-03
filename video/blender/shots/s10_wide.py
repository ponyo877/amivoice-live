"""S10（5.5 秒）: 会場の全景。スクリーンには字幕だけが大きく（プレゼン表示の実際の収録）。客席のあちこちでスマホが光る。"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from mathutils import Vector  # noqa: E402

from lib import core, scenes, venue  # noqa: E402

args = core.parse_args()
DUR = 5.5
N = core.sec(DUR) + 12
scene = core.reset(N, "s10_wide")
core.setup_render(scene, args, samples=128, volumes=True, look="AgX - High Contrast", exposure=0.4)
core.setup_post(scene, bloom=0.4, bloom_threshold=0.9, vignette=0.4)
s = scenes.venue_scene(present_at=128.0, haze=0.012, phones=26)

focus = core.empty("Focus", location=(0.0, venue.SCREEN_Y, venue.SCREEN_Z + 1.2))
cam = core.camera(lens=27, fstop=4.0, focus=focus)
# 客席の後ろの隅、高い位置から、横へゆっくり流れる
core.path_move(cam, [Vector((-2.9, -9.4, 2.75)), Vector((-2.1, -9.25, 2.7)), Vector((-1.3, -9.1, 2.65))], 1, N,
               kind="inOutSine")
look = core.empty("Look")
core.animate(look, "location", [(1, (0.5, 1.6, 1.45)), (N, (0.3, 1.9, 1.5))], kind="inOutSine")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.003, scale=60.0, seed=10)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s10"))
