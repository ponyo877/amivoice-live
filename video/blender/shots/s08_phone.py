"""S08（7 秒）: 客席から。前の席の背に QR コードの札。スマホが手前に上がってきて、手元で字幕を追う。

- スマホの画面は参加者の画面の実際の収録（take3 の phone.mp4）。
- 札の QR コードは見本（読むとこのリポジトリが開く。アプリのトップページの見本と同じ）。実際の部屋の URL は収録した
  手元の開発サーバーのもので、読んでも開けないため使わない。
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import core, geo, mats, props, scenes, text, venue  # noqa: E402

args = core.parse_args()
DUR = 7.0
N = core.sec(DUR) + 12
scene = core.reset(N, "s08_phone")
core.setup_render(scene, args, samples=128, volumes=True, look="AgX - High Contrast", exposure=0.35)
core.setup_post(scene, bloom=0.35, bloom_threshold=0.95, vignette=0.45)
s = scenes.venue_scene(present_at=58.0, haze=0.010, phones=8)

# 客席の 3 列目、左側の通路から 2 番目の席に座る人の目
SEAT = Vector((-(0.85 + 0.56), -1.9 - 2 * 0.98, 0.0))
EYE = SEAT + Vector((0.0, 0.02, 1.17))
for o in list(bpy.data.objects):
    # 自分の席と、すぐ前の席は空ける（前の人の頭でスクリーンが隠れないように）
    front = SEAT.xy + Vector((0, 0.98))
    if o.name.startswith("Person") and min((o.location.xy - SEAT.xy).length, (o.location.xy - front).length) < 0.3:
        for c in list(o.children):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(o)

# 前の席の背の札
front_back_y = SEAT.y + 0.98 - 0.23 - 0.03
card_root = core.empty("Placard", location=(SEAT.x, front_back_y, 0.79))
card_root.rotation_euler = (math.radians(90 - 8), 0, 0)  # 面（局所 +Z）を後ろの席（-Y）へ
plate = geo.prism("PlacardPlate", 0.15, 0.2, 0.003, 0.008, z0=-0.003)
plate.parent = card_root
mats.assign(plate, mats.principled("PlacardMat", core.hexc("#f2f1ec"), roughness=0.55))
qr = geo.plane("PlacardQR", 0.1, 0.1)
qr.parent = card_root
qr.location = (0, -0.022, 0.0006)
mats.assign(qr, mats.image_card("QRMat", os.path.join(core.VIDEO, "out", "plates", "qr_repo.png"), roughness=0.6))
INK = mats.principled("Ink", core.hexc("#141414"), roughness=0.6)
t1 = text.text("PlacardT1", "字幕はスマホで", size=0.016, mat=INK, align_x="CENTER")
t1.parent = card_root
t1.location = (0, 0.066, 0.0006)
t2 = text.text("PlacardT2", "QR コードを読んでください", size=0.0085, bold=False, mat=INK, align_x="CENTER")
t2.parent = card_root
t2.location = (0, 0.045, 0.0006)
yel = geo.box("PlacardStripe", 0.15, 0.008, 0.001, location=(0, -0.092, 0.0008))
yel.parent = card_root
mats.assign(yel, mats.principled("PlacardStripeM", core.hexc("#ffd23f"), roughness=0.5))

# 客席の天井の明かり（落としてある）が札をかすかに照らす
venue.light("SeatDown", "AREA", tuple(card_root.location + Vector((0.0, -0.45, 1.3))), target=tuple(card_root.location),
            power=5.0, color=venue.kelvin(4600), size=0.9, volume=0.0)
# スマホ: 目の前 0.30 m、少し下。画面（局所 +Z）を目へ向ける
ph = props.Phone(screen_path=scenes.PHONE, frame_offset=scenes.offset_frames(52.0), screen_strength=1.3)
hand = core.empty("Hand")
ph.root.parent = hand
rest = EYE + Vector((0.05, 0.29, -0.085))
low = rest + Vector((0.02, -0.06, -0.45))
to_eye = (EYE - rest).normalized()
tilt = math.degrees(math.atan2(to_eye.z, -to_eye.y))
hand.rotation_euler = (math.radians(90 - tilt), 0, math.radians(-4))
F_UP0, F_UP1 = 58, 92  # ナレーションの「手元のスマホで」に合わせる
core.animate(hand, "location", [(1, tuple(low)), (F_UP0, tuple(low)), (F_UP1, tuple(rest))], kind="outCubic")
core.animate(hand, "rotation_euler", [(1, (math.radians(90 - tilt - 18), 0, math.radians(-10))),
                                      (F_UP0, (math.radians(90 - tilt - 18), 0, math.radians(-10))),
                                      (F_UP1, (math.radians(90 - tilt), 0, math.radians(-4)))], kind="outCubic")
core.drift_noise(hand, strength=0.0018, scale=38.0, seed=12)
core.drift_noise(hand, path="rotation_euler", strength=0.006, scale=45.0, seed=13)
# スマホの画面のあかりが手元を照らす（とても弱い）
gd = bpy.data.lights.new("PhoneFace", "AREA")
gd.energy, gd.color, gd.shape, gd.size, gd.size_y = 0.25, (0.85, 0.9, 1.0), "RECTANGLE", 0.07, 0.14
gd.volume_factor = 0.0
glow = core.link(bpy.data.objects.new("PhoneFace", gd))
glow.parent = hand
glow.location = (0, 0, 0.03)
glow.rotation_euler = (math.radians(180), 0, 0)  # 面光源は局所 -Z へ光る。画面の向き（+Z）へ向け直す

cam = core.camera(lens=24, fstop=1.6)
cam.location = EYE
focus = core.empty("Focus")
cam.data.dof.focus_object = focus
look = core.empty("Look")
card_w = card_root.location.copy()
screen_c = Vector((0.0, venue.SCREEN_Y, venue.SCREEN_Z + venue.SCREEN_W * 9 / 32))
core.animate(look, "location", [(1, tuple(card_w)), (F_UP0 - 6, tuple(card_w)),
                                (F_UP1 + 20, tuple(EYE + Vector((0.03, 1.0, -0.085))))], kind="inOutSine")
core.animate(focus, "location", [(1, tuple(card_w)), (F_UP0 + 6, tuple(card_w)), (F_UP1, tuple(rest))],
             kind="inOutSine")
core.track_to(cam, look)
core.drift_noise(cam, strength=0.0012, scale=50.0, seed=14)
core.render(scene, args, os.path.join(core.VIDEO, "out", "frames", "s08"))
