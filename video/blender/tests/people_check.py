import math, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from lib import core, geo, mats, venue  # noqa
import bpy
out = sys.argv[sys.argv.index("--") + 1]
scene = core.reset(10)
core.setup_render(scene, core.Args(preview=True, percent=50, samples=32), samples=32)
v = venue.Venue.__new__(venue.Venue)
v.coll = core.collection("V"); v.coll_aud = v.coll
import random; v.rng = random.Random(1)
ms = v._person_meshes(); pm = v._person_material()
for i, me in enumerate(ms):
    me.materials.append(pm)
    o = core.link(bpy.data.objects.new(f"P{i}", me)); o.location = ((i % 4 - 1.5) * 0.6, -(i // 4) * 1.0, 0.465)
fl = geo.plane("F", 10, 10); mats.assign(fl, mats.matte("FM", "#202020"))
venue.light("rim", "AREA", (0, 4, 2.5), target=(0, 0, 1), power=900, size=3, size_y=1.5)
venue.light("fill", "AREA", (0, -5, 2), target=(0, 0, 1), power=300, size=3)
cam = core.camera(lens=35, fstop=None); cam.location = (0.3, -4.2, 1.35); core.look_at(cam, (0, 0, 0.9))
scene.render.filepath = out; bpy.ops.render.render(write_still=True); print("[ok]")
