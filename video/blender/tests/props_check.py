"""小道具の形を確かめる試し描き。

  Blender -b --factory-startup --python video/blender/tests/props_check.py -- --which laptop --out /tmp/x.png
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from lib import core, geo, mats, props  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
which = argv[argv.index("--which") + 1] if "--which" in argv else "laptop"
out = argv[argv.index("--out") + 1] if "--out" in argv else "/tmp/props.png"
rec = os.path.join(core.ASSETS, "rec", "take1")

scene = core.reset(60, which)
args = core.Args(preview=True, percent=50, samples=48)
core.setup_render(scene, args, samples=48, look="AgX - Medium High Contrast")
core.setup_post(scene, bloom=0.2, vignette=0.3)

# ホリゾント（V3）: 平面の 1 辺を立ち上げて丸める
floor = geo.box("Cyc", 6, 0.02, 1, location=(0, 0, 0))
import bmesh, bpy  # noqa: E401
me = bpy.data.meshes.new("Cyc")
bm = bmesh.new()
prof = [(-3, -3, 0), (-3, 1.0, 0)]
for i in range(1, 13):
    a = math.radians(90 * i / 12)
    prof.append((-3, 1.0 + 0.6 * math.sin(a), 0.6 - 0.6 * math.cos(a)))
prof.append((-3, 1.6, 3))
vl = [bm.verts.new(p) for p in prof]
vr = [bm.verts.new((3, p[1], p[2])) for p in prof]
for i in range(len(prof) - 1):
    bm.faces.new((vl[i], vr[i], vr[i + 1], vl[i + 1]))
bm.to_mesh(me)
bm.free()
me.shade_smooth()
bpy.data.objects.remove(floor)
cyc = core.link(bpy.data.objects.new("Cyc", me))
mats.assign(cyc, mats.principled("CycMat", core.hexc("#202227"), roughness=0.6))

focus = core.empty("Focus")
if which == "laptop":
    lp = props.Laptop(screen_path=os.path.join(rec, "viewer-pc.mp4"), open_deg=112, frame_offset=150 * 30)
    cam = core.camera(lens=60, fstop=4.0, focus=focus)
    cam.location = (0.55, -0.62, 0.36)
    focus.location = (0, 0.06, 0.1)
elif which == "phone":
    ph = props.Phone(screen_path=os.path.join(rec, "phone.mp4"), frame_offset=128 * 30)
    ph.root.location = (0, 0, 0.09)
    ph.root.rotation_euler = (math.radians(70), 0, math.radians(-18))
    cam = core.camera(lens=85, fstop=5.6, focus=focus)
    cam.location = (0.12, -0.42, 0.16)
    focus.location = (0, 0, 0.09)
elif which == "phoneback":
    ph = props.Phone()
    ph.root.location = (0, 0, 0.09)
    ph.root.rotation_euler = (math.radians(70), 0, math.radians(180 + 25))
    cam = core.camera(lens=85, fstop=5.6, focus=focus)
    cam.location = (0.12, -0.42, 0.16)
    focus.location = (0, 0, 0.09)
elif which == "mic":
    mic = props.Microphone()
    head = mic.head_world()
    cam = core.camera(lens=85, fstop=2.8, focus=focus)
    focus.location = head
    cam.location = (head.x + 0.35, head.y - 0.45, head.z + 0.05)
else:
    raise SystemExit(which)
core.look_at(cam, focus.location)

def area(name, loc, size, power, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size
    ld.energy = power
    ld.color = color
    ob = core.link(bpy.data.objects.new(name, ld))
    ob.location = loc
    core.look_at(ob, focus.location)
    return ob

d = 1.0 if which != "mic" else 2.5
area("key", (-0.9 * d, -0.7 * d, 1.0 * d), (1.0, 0.6), 80 * d * d, (1, 0.96, 0.9))
area("rim", (0.8 * d, 1.0 * d, 0.6 * d), (1.4, 0.25), 120 * d * d, (0.75, 0.85, 1))
area("fill", (1.0 * d, -0.9 * d, 0.3 * d), (1.5, 1.5), 15 * d * d)
scene.frame_set(1)
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("[ok]", out)
