"""素材。値はリニア（色は core.srgb / core.hexc で変換して渡す）。"""
from __future__ import annotations

import os

import bpy

from .core import hexc, srgb


def _new(name):
    m = bpy.data.materials.new(name)  # 5.0+: Principled BSDF と Material Output が最初から入る
    return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]


def _coord(nt, kind="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    return tc.outputs[kind]


def principled(name, color=(0.5, 0.5, 0.5, 1), roughness=0.4, metallic=0.0, coat=0.0, coat_rough=0.05,
               specular=0.5, emission=None, emission_strength=0.0, sheen=0.0, alpha=1.0):
    m, nt, p = _new(name)
    p.inputs["Base Color"].default_value = color
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = coat_rough
    p.inputs["Specular IOR Level"].default_value = specular
    p.inputs["Sheen Weight"].default_value = sheen
    p.inputs["Alpha"].default_value = alpha
    if emission is not None:
        p.inputs["Emission Color"].default_value = emission
        p.inputs["Emission Strength"].default_value = emission_strength
    return m


def aluminium(name="Aluminium", color="#a9acb1", roughness=0.32, brushed=True, scale=1.0):
    """アルマイトのアルミ。細かいノイズで粗さに揺らぎを付け、映り込みを単調にしない。"""
    m, nt, p = _new(name)
    p.inputs["Base Color"].default_value = hexc(color)
    p.inputs["Metallic"].default_value = 1.0
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Anisotropic"].default_value = 0.25 if brushed else 0.0
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 900.0 * scale
    noise.inputs["Detail"].default_value = 4.0
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0) if not brushed else (1.0, 40.0, 1.0)
    nt.links.new(_coord(nt), mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = roughness * 0.8
    mr.inputs["To Max"].default_value = roughness * 1.25
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], p.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.02
    bump.inputs["Distance"].default_value = 0.0005
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return m


def plastic(name, color="#16171a", roughness=0.45, coat=0.0):
    return principled(name, hexc(color), roughness=roughness, coat=coat)


def rubber(name="Rubber", color="#0e0e10"):
    return principled(name, hexc(color), roughness=0.75, specular=0.3)


def glass_black(name="GlassBlack"):
    """電源の入っていない画面のガラス。黒く、映り込みだけが乗る。"""
    return principled(name, (0.0, 0.0, 0.0, 1.0), roughness=0.04, coat=1.0, coat_rough=0.02)


def emission(name, color=(1, 1, 1, 1), strength=1.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = color
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"])
    return m


def _image_node(nt, path, movie=False, frame_start=1, frame_offset=0, cyclic=False, interpolation="Smart"):
    img = bpy.data.images.load(path, check_existing=True)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = interpolation
    tex.extension = "EXTEND"
    if movie or img.source in ("MOVIE", "SEQUENCE"):
        iu = tex.image_user
        iu.frame_duration = img.frame_duration
        iu.frame_start = frame_start
        iu.frame_offset = frame_offset
        iu.use_cyclic = cyclic
        iu.use_auto_refresh = True
    return tex


def screen(name, path, strength=1.0, frame_start=1, frame_offset=0, glass=True, glass_rough=0.06,
           tint=(1, 1, 1, 1), uv_name="UVMap", glass_spec=0.22):
    """画面。収録した映像（または静止画）を発光させ、上に黒いガラスの映り込みを足す。

    映像は sRGB のまま Emission に入れる。AgX でも文字が読める明るさは、試し描きで決める。
    """
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = uv_name
    tex = _image_node(nt, path, frame_start=frame_start, frame_offset=frame_offset)
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(tex.outputs["Color"], mul.inputs["A"])
    mul.inputs["B"].default_value = tint
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(mul.outputs["Result"], em.inputs["Color"])
    if glass:
        g = nt.nodes.new("ShaderNodeBsdfPrincipled")
        g.inputs["Base Color"].default_value = (0, 0, 0, 1)
        g.inputs["Roughness"].default_value = glass_rough
        g.inputs["Specular IOR Level"].default_value = glass_spec
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(em.outputs["Emission"], add.inputs[0])
        nt.links.new(g.outputs["BSDF"], add.inputs[1])
        nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    else:
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    m["strength_socket"] = em.name
    return m


def screen_strength(mat):
    return mat.node_tree.nodes[mat["strength_socket"]].inputs["Strength"]


def image_card(name, path, roughness=0.35, emission_strength=0.0, alpha_path=None):
    """スライドなどの静止画を貼った板。少し光沢を持たせ、光を拾わせる。"""
    m, nt, p = _new(name)
    tex = _image_node(nt, path)
    uv = nt.nodes.new("ShaderNodeUVMap")
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Coat Weight"].default_value = 0.3
    if emission_strength > 0:
        nt.links.new(tex.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = emission_strength
    return m


def floor_stage(name="StageFloor", color="#141210", roughness=0.38):
    """壇の床。木目ほど主張しない、筋状の粗さのむら。"""
    m, nt, p = _new(name)
    p.inputs["Base Color"].default_value = hexc(color)
    wave = nt.nodes.new("ShaderNodeTexNoise")
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Detail"].default_value = 8.0
    wave.inputs["Roughness"].default_value = 0.6
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 18.0, 1.0)
    nt.links.new(_coord(nt), mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = roughness * 0.7
    mr.inputs["To Max"].default_value = roughness * 1.5
    nt.links.new(wave.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], p.inputs["Roughness"])
    cr = nt.nodes.new("ShaderNodeMix")
    cr.data_type = "RGBA"
    cr.inputs["A"].default_value = hexc(color)
    cr.inputs["B"].default_value = tuple(min(1, c * 1.6) for c in hexc(color)[:3]) + (1,)
    nt.links.new(wave.outputs["Fac"], cr.inputs["Factor"])
    nt.links.new(cr.outputs["Result"], p.inputs["Base Color"])
    return m


def matte(name, color="#1a1b1f", roughness=0.85, sheen=0.0):
    return principled(name, hexc(color), roughness=roughness, specular=0.35, sheen=sheen)


def fabric(name="Fabric", color="#1b1c22"):
    m, nt, p = _new(name)
    p.inputs["Base Color"].default_value = hexc(color)
    p.inputs["Roughness"].default_value = 0.9
    p.inputs["Sheen Weight"].default_value = 0.6
    p.inputs["Sheen Roughness"].default_value = 0.4
    p.inputs["Specular IOR Level"].default_value = 0.2
    return m


def grille(name="Grille", color="#2a2b2e", hole=0.42, scale=260.0):
    """マイクのグリルの網。穴を Alpha で抜く（Dithered）。"""
    m, nt, p = _new(name)
    p.inputs["Base Color"].default_value = hexc(color)
    p.inputs["Metallic"].default_value = 1.0
    p.inputs["Roughness"].default_value = 0.35
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.voronoi_dimensions = "3D"
    vor.inputs["Scale"].default_value = scale
    vor.inputs["Randomness"].default_value = 0.0
    nt.links.new(_coord(nt), vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = hole * 0.18
    ramp.inputs["From Max"].default_value = hole * 0.22
    ramp.inputs["To Min"].default_value = 1.0
    ramp.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], p.inputs["Alpha"])
    m.surface_render_method = "DITHERED"
    return m


def haze(name="Haze", density=0.03, anisotropy=0.55, color=(1, 1, 1, 1), noise=0.5):
    """会場の薄いもや。むらを付けて、光の筋が均一にならないようにする。"""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = color
    vol.inputs["Anisotropy"].default_value = anisotropy
    if noise > 0:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 0.35
        n.inputs["Detail"].default_value = 3.0
        nt.links.new(_coord(nt, "Generated"), n.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = density * (1 - noise)
        mr.inputs["To Max"].default_value = density * (1 + noise)
        nt.links.new(n.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], vol.inputs["Density"])
    else:
        vol.inputs["Density"].default_value = density
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    m["density_node"] = vol.name
    return m


def assign(obj, mat, slot=None):
    if slot is None:
        obj.data.materials.append(mat)
    else:
        while len(obj.data.materials) <= slot:
            obj.data.materials.append(None)
        obj.data.materials[slot] = mat
    return obj
