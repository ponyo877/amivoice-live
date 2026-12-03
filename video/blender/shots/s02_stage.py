"""S02（6 秒）: 客席の頭越しに、クレーンで上がりながら前へ。壇とスクリーンの字幕、演台の PC の光が見えてくる。"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from mathutils import Vector  # noqa: E402

from lib import core, scenes, venue  # noqa: E402

args = core.parse_args()
DUR = 6.0
N = core.sec(DUR) + 12
scene = core.reset(N, "s02_stage")
core.setup_render(scene, args, samples=128, volumes=True, look="AgX - High Contrast", exposure=0.35)
core.setup_post(scene, bloom=0.4, bloom_threshold=0.9, vignette=0.4)
s = scenes.venue_scene(present_at=40.0, haze=0.012, phones=6, laptop_screen=scenes.SPEAKER, laptop_at=60.0)

focus = core.empty("Focus", location=(0.4, venue.SCREEN_Y, venue.SCREEN_Z + 0.7))
cam = core.camera(lens=32, fstop=2.8, focus=focus)
p0 = Vector((-0.35, -6.6, 1.02))
p1 = Vector((-0.2, -5.6, 1.6))
p2 = Vector((0.05, -4.6, 2.15))
core.path_move(cam, [p0, p1, p2], 1, N, kind="inOutSine")
look = core.empty("Look")
core.animate(look, "location", [(1, (0.2, 2.0, 1.55)), (N, (0.5, 2.5, 1.8))], kind="inOutSine")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.004, scale=50.0, seed=2)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s02"))
