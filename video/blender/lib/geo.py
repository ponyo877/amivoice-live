"""形を作る補助。寸法はすべてメートル（実寸）。

製品の形は、角丸の板をモディファイアで仕上げる（V1 の 3 段のモディファイアの考え方）。
サブディビジョンは使わず、Bevel（角度で限定、Harden Normals）と Weighted Normal で面の陰影を保つ。
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector

from .core import link


def rounded_rect(w, d, r, seg=12, cx=0.0, cy=0.0):
    """平面図の角丸の長方形の頂点（反時計回り）。"""
    r = min(r, w / 2 - 1e-5, d / 2 - 1e-5)
    pts = []
    corners = [(w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)]
    for x0, y0, a0 in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + x0 + r * math.cos(a), cy + y0 + r * math.sin(a)))
    return pts


def _dedupe(pts, eps=1e-7):
    out = []
    for p in pts:
        if not out or (abs(out[-1][0] - p[0]) > eps or abs(out[-1][1] - p[1]) > eps):
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < eps and abs(out[0][1] - out[-1][1]) < eps:
        out.pop()
    return out


def prism(name, w, d, h, r, seg=12, z0=0.0, bevel=0.0, bevel_seg=3, coll=None, harden=True, mat_count=1):
    """角丸の長方形を Z 方向に押し出した板。底は z0、上面は z0+h。

    上面の面は bm の faces の中で法線が +Z のもの。返り値は (object, top_face_index)。
    """
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    pts = _dedupe(rounded_rect(w, d, r, seg))
    verts = [bm.verts.new((x, y, z0)) for x, y in pts]
    face = bm.faces.new(verts)
    res = bmesh.ops.extrude_face_region(bm, geom=[face])
    top_verts = [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top_verts, vec=(0, 0, h))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    obj = link(bpy.data.objects.new(name, me), coll)
    if bevel > 0:
        add_bevel(obj, bevel, bevel_seg, harden=harden)
    return obj


def add_bevel(obj, width, segments=3, angle=30.0, harden=True, profile=0.5, weighted=True):
    b = obj.modifiers.new("Bevel", "BEVEL")
    b.width = width
    b.segments = segments
    b.limit_method = "ANGLE"
    b.angle_limit = math.radians(angle)
    b.profile = profile
    b.miter_outer = "MITER_ARC"
    b.use_clamp_overlap = True
    b.harden_normals = harden
    if weighted:
        wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA"
        wn.weight = 50
        wn.keep_sharp = True
    return b


def top_face_inset(obj, inset, depth=0.0, mat_index=1, uv_name="UVMap", select_normal=(0, 0, 1)):
    """上面（法線が select_normal の最大の面）を内側へ縮め、内側の面に素材 mat_index と 0..1 の UV を付ける。

    画面の面に使う。内側の面の外接長方形に UV を合わせるので、映像の縦横比は面の縦横比に合わせておく。
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    n = Vector(select_normal)
    cand = [f for f in bm.faces if f.normal.dot(n) > 0.99]
    top = max(cand, key=lambda f: f.calc_area())
    res = bmesh.ops.inset_region(bm, faces=[top], thickness=inset, depth=depth, use_even_offset=True)
    top.material_index = mat_index
    if uv_name not in [l.name for l in me.uv_layers]:
        me.uv_layers.new(name=uv_name)
    uv_layer = bm.loops.layers.uv.get(uv_name) or bm.loops.layers.uv.new(uv_name)
    # 面の中の 2 軸（法線に直交）で外接長方形を求める
    ax_u = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
    ax_v = n.cross(ax_u).normalized()
    ax_u = ax_v.cross(n).normalized()
    us = [v.co.dot(ax_u) for v in top.verts]
    vs = [v.co.dot(ax_v) for v in top.verts]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = ((co.dot(ax_u) - u0) / (u1 - u0), (co.dot(ax_v) - v0) / (v1 - v0))
    bm.to_mesh(me)
    bm.free()
    return obj


def plane(name, w, h, coll=None, uv=True):
    """XY 平面の長方形（中心が原点）。UV は 0..1。"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in ((-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0))]
    f = bm.faces.new(vs)
    if uv:
        layer = bm.loops.layers.uv.new("UVMap")
        for loop, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop[layer].uv = (u, v)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me), coll)


def rounded_plane(name, w, h, r, seg=10, coll=None):
    """角丸の板（厚みなし）。UV は外接長方形に 0..1。"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    pts = _dedupe(rounded_rect(w, h, r, seg))
    f = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])
    layer = bm.loops.layers.uv.new("UVMap")
    for loop in f.loops:
        loop[layer].uv = (loop.vert.co.x / w + 0.5, loop.vert.co.y / h + 0.5)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me), coll)


def cylinder(name, r, h, seg=48, z0=0.0, coll=None, r2=None, bevel=0.0, cap=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, z0 + h / 2))
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    obj = link(bpy.data.objects.new(name, me), coll)
    if bevel > 0:
        add_bevel(obj, bevel, 3)
    return obj


def lathe(name, profile, seg=64, coll=None, smooth=True):
    """(r, z) の折れ線を Z 軸のまわりに回した形（スピン）。"""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    for i in range(seg):
        a, b = rings[i], rings[(i + 1) % seg]
        for j in range(len(profile) - 1):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    obj = link(bpy.data.objects.new(name, me), coll)
    return obj


def uv_sphere(name, r, seg=48, rings=24, coll=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    return link(bpy.data.objects.new(name, me), coll)


def box(name, sx, sy, sz, location=(0, 0, 0), coll=None, bevel=0.0, seg=2):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    obj = link(bpy.data.objects.new(name, me), coll)
    obj.location = location
    if bevel > 0:
        me.shade_smooth()
        add_bevel(obj, bevel, seg)
    return obj


def join(objs, name):
    """複数のオブジェクトのメッシュを 1 つにまとめる（モディファイアは適用してから）。"""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mats = []
    for o in objs:
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        me.transform(o.matrix_world)
        offset = len(mats)
        for m in me.materials:
            # 評価済みのメッシュの素材は、depsgraph の写しを指している。元の素材に戻さないと、写しが消えたあとに落ちる
            mats.append(m.original if m is not None else None)
        tmp = bmesh.new()
        tmp.from_mesh(me)
        for f in tmp.faces:
            f.material_index += offset
        tmp_me = bpy.data.meshes.new("tmp")
        tmp.to_mesh(tmp_me)
        tmp.free()
        bm.from_mesh(tmp_me)
        bpy.data.meshes.remove(tmp_me)
        eo.to_mesh_clear()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for o in objs:
        bpy.data.objects.remove(o)
    return link(bpy.data.objects.new(name, me))


def metaball_mesh(name, elements, resolution=0.02, threshold=0.6, coll=None, stiffness=2.0):
    """メタボールの要素 [(type, co, radius, size_xyz, rotation_quat)] をメッシュにする。人の後ろ姿の形に使う。"""
    mb = bpy.data.metaballs.new(name + "_mb")
    mb.resolution = resolution
    mb.render_resolution = resolution
    mb.threshold = threshold
    for typ, co, radius, size, rot in elements:
        e = mb.elements.new(type=typ)
        e.co = co
        e.radius = radius
        e.stiffness = stiffness
        if size is not None:
            e.size_x, e.size_y, e.size_z = size
        if rot is not None:
            e.rotation = rot
    tmp = bpy.data.objects.new(name + "_tmp", mb)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    me.name = name
    bpy.data.objects.remove(tmp)
    bpy.data.metaballs.remove(mb)
    me.shade_smooth()
    return me


def loft(name, sections, n=32, coll=None, subsurf=1):
    """断面を積み重ねた形。sections は [(z, rx, ry, cy, exponent), ...]（下から上へ）。

    断面は超楕円（exponent 2 で楕円、大きいほど角ばる）。rx が 0 の断面は 1 点にまとめる。
    """
    bm = bmesh.new()
    rings = []
    for z, rx, ry, cy, ex in sections:
        if rx <= 1e-6:
            rings.append([bm.verts.new((0, cy, z))])
            continue
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            x = rx * math.copysign(abs(c) ** (2 / ex), c)
            y = ry * math.copysign(abs(s) ** (2 / ex), s)
            ring.append(bm.verts.new((x, cy + y, z)))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        if len(ra) == 1 and len(rb) == 1:
            continue
        if len(ra) == 1:
            for i in range(n):
                bm.faces.new((ra[0], rb[i], rb[(i + 1) % n]))
        elif len(rb) == 1:
            for i in range(n):
                bm.faces.new((ra[i], ra[(i + 1) % n], rb[0]))
        else:
            for i in range(n):
                bm.faces.new((ra[i], ra[(i + 1) % n], rb[(i + 1) % n], rb[i]))
    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    if subsurf:
        tmp = link(bpy.data.objects.new(name + "_tmp", me), coll)
        m = tmp.modifiers.new("Subsurf", "SUBSURF")
        m.levels = subsurf
        m.render_levels = subsurf
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        bpy.data.meshes.remove(me)
        me2.name = name
        me2.shade_smooth()
        return me2
    return me
