"""S01 冒頭（6 秒）: 暗い会場。上からのスポットライトがマイクを照らし、霞の中に光の筋。グリルの寄りから、ゆっくり引く。"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from mathutils import Vector  # noqa: E402

from lib import core, scenes  # noqa: E402

args = core.parse_args()
DUR = 6.0
N = core.sec(DUR) + 12  # 前後に余白（編集でつなぐため）
scene = core.reset(N, "s01_mic")
core.setup_render(scene, args, samples=160, volumes=True, look="AgX - High Contrast", exposure=0.2)
core.setup_post(scene, bloom=0.45, bloom_threshold=0.9, vignette=0.45)
s = scenes.venue_scene(present_at=26.0, haze=0.010)
mic = s["mic"]
head = mic.head_world()

focus = core.empty("Focus", location=head)
cam = core.camera(lens=85, fstop=1.6, focus=focus)
# グリルの斜め下から見上げる位置で始め、引きながら少し上がる。最後はマイクとスクリーンの字幕が 1 枚に入る
# マイクのグリルは +Y（登壇者）の斜め上を向いている。横から寄った位置で始め、客席の側へ回り込む
p0 = head + Vector((0.20, 0.03, 0.015))
p1 = head + Vector((0.38, -0.42, -0.01))
p2 = head + Vector((0.52, -0.98, 0.02))
core.path_move(cam, [p0, p1, p2], 1, N, kind="inOutSine")
core.track_to(cam, focus)
core.drift_noise(cam, strength=0.0025, scale=45.0, seed=1)
# ピントの的はグリルの手前の面に置き、引くにつれてグリルの中心へ
core.animate(focus, "location", [(1, tuple(head + Vector((0.018, 0.004, 0.004)))), (N, tuple(head))], kind="inOutSine")
# 絞りも少しずつ絞る（寄りではボケを大きく、引くとマイク全体が立つ）
core.animate(cam.data, "dof.aperture_fstop", [(1, 1.4), (N, 2.4)], kind="inOutSine")
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s01"))
