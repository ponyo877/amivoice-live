"""会場の試し描き。  Blender -b --factory-startup --python video/blender/tests/venue_check.py -- --out x.png [--view wide|mic|aud]"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from lib import core, geo, mats, props, venue  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d  # noqa: E731
out = opt("--out", "/tmp/venue.png")
view = opt("--view", "wide")
pct = int(opt("--percent", "50"))
samples = int(opt("--samples", "32"))
rec = os.path.join(core.ASSETS, "rec")
scr = os.path.join(rec, "take2", "speaker.mp4")
if not os.path.exists(scr):
    scr = os.path.join(rec, "take3", "viewer-pc.mp4")

import time
t0 = time.time()
scene = core.reset(30, "venue")
args = core.Args(preview=True, percent=pct, samples=samples)
core.setup_render(scene, args, samples=samples, volumes=True)
core.setup_post(scene, bloom=0.3, vignette=0.35)
v = venue.Venue(screen_path=scr, frame_offset=60 * 30, phones=10)
lr, top = props.lectern()
lr.location = (venue.LECTERN_POS[0], venue.LECTERN_POS[1], venue.STAGE_H)
lr.rotation_euler.z = math.radians(200)
lp = props.Laptop(screen_path=os.path.join(rec, "take3", "speaker.mp4"), open_deg=108)
lp.root.location = (venue.LECTERN_POS[0], venue.LECTERN_POS[1], venue.STAGE_H + 1.09)
lp.root.rotation_euler = (math.radians(-8), 0, math.radians(200))
mic = props.Microphone()
mic.root.location = (venue.MIC_POS[0], venue.MIC_POS[1], venue.STAGE_H)
mic.root.rotation_euler.z = math.radians(180 + 15)
print(f"[build] {time.time() - t0:.1f}s")

focus = core.empty("Focus")
if view == "wide":
    cam = core.camera(lens=24, fstop=5.6, focus=focus)
    cam.location = (-1.2, -11.5, 2.3)
    focus.location = (0, 2.0, 2.0)
elif view == "aud":
    cam = core.camera(lens=35, fstop=2.8, focus=focus)
    cam.location = (-0.6, -6.2, 1.25)
    focus.location = (0.2, 3.5, 2.4)
elif view == "mic":
    head = mic.head_world()
    cam = core.camera(lens=85, fstop=2.0, focus=focus)
    focus.location = head
    cam.location = (head.x - 0.25, head.y - 0.75, head.z - 0.02)
core.look_at(cam, focus.location)
scene.frame_set(1)
scene.render.filepath = out
t1 = time.time()
import bpy
bpy.ops.render.render(write_still=True)
print(f"[ok] {out} render {time.time() - t1:.1f}s")
