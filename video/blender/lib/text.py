"""3D の文字。アプリの字幕と同じ BIZ UDPGothic（OFL）を使う。"""
from __future__ import annotations

import bpy
from mathutils import Vector

from . import mats
from .core import FONT_BOLD, FONT_REG, link

_fonts = {}


def font(bold=True):
    path = FONT_BOLD if bold else FONT_REG
    if path not in _fonts:
        _fonts[path] = bpy.data.fonts.load(path, check_existing=True)
    return _fonts[path]


def text(name, body, size=0.1, bold=True, extrude=0.0, bevel=0.0, align_x="LEFT", align_y="CENTER", mat=None,
         coll=None, spacing=1.0, resolution=4):
    cd = bpy.data.curves.new(name, "FONT")
    cd.body = body
    cd.font = font(bold)
    cd.font_bold = font(True)
    cd.size = size
    cd.extrude = extrude
    cd.bevel_depth = bevel
    cd.bevel_resolution = 2
    cd.align_x = align_x
    cd.align_y = align_y
    cd.space_character = spacing
    cd.resolution_u = resolution
    ob = link(bpy.data.objects.new(name, cd), coll)
    if mat is not None:
        ob.data.materials.append(mat)
    return ob


def width(ob) -> float:
    """文字の横幅（オブジェクトの寸法。拡大縮小を除いた値）。"""
    bpy.context.view_layer.update()
    s = ob.scale.x if ob.scale.x != 0 else 1.0
    return ob.dimensions.x / s


def advance(body, size, bold=True) -> float:
    """文字列の送り幅。末尾の空白や句読点の余白を含めるため、目印の文字を足して差を取る。"""
    a = text("__m1", body + "|", size=size, bold=bold)
    b = text("__m2", "|", size=size, bold=bold)
    w = width(a) - width(b)
    for o in (a, b):
        cd = o.data
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(cd)
    return w


def line(segments, size=0.1, origin=(0, 0, 0), center=True, bold=True, extrude=0.004, bevel=0.0008, coll=None):
    """字幕の 1 行を、区切り（語）ごとの別々の文字オブジェクトとして並べる。

    segments は [(key, body, material), ...]。返り値は {key: object} と、各区切りの (x0, 幅)。
    """
    widths = [advance(body, size, bold) for _, body, _ in segments]
    total = sum(widths)
    x = -total / 2 if center else 0.0
    objs, spans = {}, {}
    for (key, body, mat), w in zip(segments, widths):
        ob = text(f"seg_{key}", body, size=size, bold=bold, extrude=extrude, bevel=bevel, mat=mat, coll=coll)
        ob.location = Vector(origin) + Vector((x, 0, 0))
        objs[key] = ob
        spans[key] = (x, w)
        x += w
    return objs, spans, total


def underline(name, x0, w, y, thickness, mat, coll=None, depth=0.002):
    """下線（細い板）。原点を左端に置くので、scale.x を 0→1 にすると左から引ける。"""
    from . import geo
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.5, 0, 0))
    bmesh.ops.scale(bm, vec=(w, thickness, depth), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me), coll)
    ob.location = (x0, y, 0)
    ob.data.materials.append(mat)
    return ob
