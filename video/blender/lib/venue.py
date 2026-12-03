"""LT の会場。座標: 壇の前の縁の中央の床が原点、+Y が壇（スクリーン）の方向、+Z が上。

客席は -Y 側。聴衆は +Y（壇）を向いて座り、カメラにはほぼ後ろ姿で映る。
照明は、会場に理由がある光源から組む（A1）。役割の名前を付け、強さは LIGHTS の 1 か所で決める（Artist Guide）。
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Euler, Quaternion, Vector

from . import geo, mats
from .core import collection, empty, hexc, link, look_at

ROOM_W = 15.0
ROOM_FRONT = 4.2  # 奥の壁（スクリーンの壁）の Y
ROOM_BACK = -13.0
ROOM_H = 4.4
STAGE_D = 3.4
STAGE_H = 0.36
SCREEN_W = 4.6
SCREEN_H = SCREEN_W * 9 / 16
SCREEN_Z = 1.55  # スクリーンの下端
SCREEN_Y = ROOM_FRONT - 0.12
LECTERN_POS = (2.35, 1.35)
MIC_POS = (1.55, 0.95)

# 光の強さと色（ショット間でそろえる）。色温度はケルビン。
LIGHTS = {
    "screen_key": dict(power=5200.0, temp=7600),  # スクリーンからの光（主光）
    "stage_spot": dict(power=2600.0, temp=4000, size_deg=24, blend=0.55),  # 壇を照らす天井のスポット
    "stage_beam": dict(power=6000.0, temp=4200, size_deg=20, blend=0.35),  # 霞の中の光の筋だけ
    "house_down": dict(power=60.0, temp=3000),  # 客席の天井のダウンライト（ほぼ落としている）
    "back_rim": dict(power=2400.0, temp=5600),  # 壇の奥からの輪郭の光
    "lectern_fill": dict(power=40.0, temp=4300),
}


def kelvin(t):
    """色温度をおおよその RGB（リニア）に。ライトには use_temperature があるが、発光の素材にも同じ色を使うため。"""
    t = t / 100.0
    if t <= 66:
        r = 1.0
        g = max(0.0, min(1.0, (99.4708025861 * math.log(t) - 161.1195681661) / 255))
        b = 0.0 if t <= 19 else max(0.0, min(1.0, (138.5177312231 * math.log(t - 10) - 305.0447927307) / 255))
    else:
        r = max(0.0, min(1.0, 329.698727446 * ((t - 60) ** -0.1332047592) / 255))
        g = max(0.0, min(1.0, 288.1221695283 * ((t - 60) ** -0.0755148492) / 255))
        b = 1.0
    return tuple(c ** 2.2 for c in (r, g, b))


def light(name, kind, location, target=None, power=100.0, color=(1, 1, 1), size=0.2, size_y=None, coll=None,
          spot_size=45.0, blend=0.3, diffuse=1.0, specular=1.0, volume=1.0, shadow=True, soft=0.05):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = power
    ld.color = color
    ld.diffuse_factor = diffuse
    ld.specular_factor = specular
    ld.volume_factor = volume
    ld.use_shadow = shadow
    if kind == "AREA":
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size_y if size_y is not None else size
    elif kind == "SPOT":
        ld.spot_size = math.radians(spot_size)
        ld.spot_blend = blend
        ld.shadow_soft_size = soft
    elif kind == "POINT":
        ld.shadow_soft_size = soft
    ld.use_shadow_jitter = True
    ob = link(bpy.data.objects.new(name, ld), coll)
    ob.location = location
    if target is not None:
        look_at(ob, target)
    return ob


class Venue:
    def __init__(self, screen_path=None, screen_strength=4.0, frame_start=1, frame_offset=0, audience=True,
                 occupancy=0.72, seed=7, haze=0.022, phones=0, phone_path=None, rows=9):
        self.coll = collection("Venue")
        self.coll_aud = collection("Audience")
        self.rng = random.Random(seed)
        self._room()
        self._stage()
        self._screen(screen_path, screen_strength, frame_start, frame_offset)
        self._chairs_and_people(audience, occupancy, phones, phone_path, rows)
        self._lights()
        if haze > 0:
            self._haze(haze)

    # ------------------------------------------------------------ 部屋
    def _room(self):
        c = self.coll
        floor = geo.plane("Floor", ROOM_W, ROOM_FRONT - ROOM_BACK, coll=c)
        floor.location = (0, (ROOM_FRONT + ROOM_BACK) / 2, 0)
        mats.assign(floor, mats.fabric("Carpet", "#121318"))
        ceil = geo.plane("Ceiling", ROOM_W, ROOM_FRONT - ROOM_BACK, coll=c)
        ceil.location = (0, (ROOM_FRONT + ROOM_BACK) / 2, ROOM_H)
        ceil.rotation_euler = (math.radians(180), 0, 0)
        mats.assign(ceil, mats.matte("CeilingMat", "#0b0b0d", roughness=0.95))
        wall_m = mats.matte("Wall", "#16171b", roughness=0.8)
        back = geo.plane("WallFront", ROOM_W, ROOM_H, coll=c)
        back.location = (0, ROOM_FRONT, ROOM_H / 2)
        back.rotation_euler = (math.radians(90), 0, math.radians(180))
        mats.assign(back, wall_m)
        rear = geo.plane("WallRear", ROOM_W, ROOM_H, coll=c)
        rear.location = (0, ROOM_BACK, ROOM_H / 2)
        rear.rotation_euler = (math.radians(90), 0, 0)
        mats.assign(rear, wall_m)
        for s in (-1, 1):
            w = geo.plane(f"WallSide{s}", ROOM_FRONT - ROOM_BACK, ROOM_H, coll=c)
            w.location = (s * ROOM_W / 2, (ROOM_FRONT + ROOM_BACK) / 2, ROOM_H / 2)
            w.rotation_euler = (math.radians(90), 0, math.radians(-90 * s))
            mats.assign(w, wall_m)
        # 奥の壁の吸音パネル（縦の溝）。スクリーンの左右に並べ、光を拾わせる
        slat_m = mats.principled("Slat", hexc("#1e1c1a"), roughness=0.55, coat=0.2)
        bm = bmesh.new()
        for side in (-1, 1):
            x0 = side * (SCREEN_W / 2 + 0.7)
            for i in range(26):
                x = x0 + side * i * 0.11
                bmesh.ops.create_cube(bm, size=1.0, matrix=_mat_trs((x, ROOM_FRONT - 0.03, ROOM_H / 2 + 0.2),
                                                                    (0.075, 0.05, ROOM_H - 0.8)))
        me = bpy.data.meshes.new("Slats")
        bm.to_mesh(me)
        bm.free()
        slats = link(bpy.data.objects.new("Slats", me), c)
        mats.assign(slats, slat_m)
        # 天井の照明のレール（トラス）
        rail_m = mats.principled("Rail", hexc("#111114"), roughness=0.4, metallic=0.8)
        for y in (-2.6, -7.5):
            r = geo.box(f"Rail{y}", ROOM_W - 1.0, 0.06, 0.06, location=(0, y, ROOM_H - 0.45), coll=c)
            mats.assign(r, rail_m)

    # ------------------------------------------------------------ 壇
    def _stage(self):
        c = self.coll
        st = geo.box("Stage", ROOM_W - 2.0, STAGE_D + 0.8, STAGE_H, location=(0, STAGE_D / 2 + 0.4 - 0.4, STAGE_H / 2),
                     coll=c, bevel=0.004, seg=2)
        st.location.y = (STAGE_D + 0.8) / 2 - 0.0
        st.location.y = (ROOM_FRONT + 0.0) / 2
        st.scale.y = 1.0
        bpy.data.objects.remove(st)
        depth = ROOM_FRONT  # 壇は原点から奥の壁まで
        st = geo.box("Stage", ROOM_W - 2.0, depth, STAGE_H, location=(0, depth / 2, STAGE_H / 2), coll=c, bevel=0.004,
                     seg=2)
        mats.assign(st, mats.floor_stage("StageFloor"))
        # 壇の前の縁の発光の線（字幕の黄色を、会場の差し色として一本だけ）
        strip = geo.box("StageStrip", ROOM_W - 2.0, 0.004, 0.012, location=(0, -0.002, STAGE_H - 0.03), coll=c)
        mats.assign(strip, mats.emission("StageStripE", hexc("#ffd23f"), 4.0))
        self.stage = st

    # ------------------------------------------------------------ スクリーン
    def _screen(self, path, strength, frame_start, frame_offset):
        c = self.coll
        frame = geo.box("ScreenFrame", SCREEN_W + 0.12, 0.05, SCREEN_H + 0.12,
                        location=(0, SCREEN_Y + 0.03, SCREEN_Z + SCREEN_H / 2), coll=c, bevel=0.005, seg=2)
        mats.assign(frame, mats.principled("ScreenFrameMat", hexc("#050506"), roughness=0.85, specular=0.2))
        scr = geo.plane("Screen", SCREEN_W, SCREEN_H, coll=c)
        scr.location = (0, SCREEN_Y, SCREEN_Z + SCREEN_H / 2)
        scr.rotation_euler = (math.radians(90), 0, 0)
        # プロジェクターの投影なので、ガラスの映り込みは付けない（布のスクリーン）
        if path:
            m = mats.screen("ScreenMat", path, strength=strength, frame_start=frame_start, frame_offset=frame_offset,
                            glass=False)
        else:
            m = mats.emission("ScreenMat", (0.02, 0.02, 0.025, 1), 1.0)
        mats.assign(scr, m)
        self.screen = scr
        self.screen_mat = m

    # ------------------------------------------------------------ 椅子と聴衆
    def _chair_mesh(self):
        objs = []
        seat = geo.prism("ChairSeat", 0.46, 0.44, 0.035, 0.05, seg=6, z0=0.43, bevel=0.008, bevel_seg=3)
        seat.data.materials.append(bpy.data.materials.get("ChairShell") or mats.principled(
            "ChairShell", hexc("#1b1c20"), roughness=0.55, coat=0.2))
        objs.append(seat)
        back = geo.prism("ChairBack", 0.44, 0.03, 0.28, 0.04, seg=6, z0=0.0, bevel=0.008, bevel_seg=3)
        back.rotation_euler = (math.radians(-8), 0, 0)
        back.location = (0, -0.23, 0.62)
        back.data.materials.append(bpy.data.materials["ChairShell"])
        objs.append(back)
        leg_m = bpy.data.materials.get("ChairLeg") or mats.principled("ChairLeg", hexc("#6d6f73"), roughness=0.3,
                                                                       metallic=1.0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                leg = geo.cylinder(f"Leg{sx}{sy}", 0.011, 0.44, seg=12)
                leg.location = (sx * 0.2, sy * 0.19, 0)
                leg.data.materials.append(leg_m)
                objs.append(leg)
            up = geo.cylinder(f"Up{sx}", 0.010, 0.36, seg=12)
            up.location = (sx * 0.2, -0.22, 0.45)
            up.rotation_euler = (math.radians(-8), 0, 0)
            up.data.materials.append(leg_m)
            objs.append(up)
        bpy.context.view_layer.update()
        chair = geo.join(objs, "ChairMesh")
        me = chair.data
        bpy.context.scene.collection.objects.unlink(chair)
        bpy.data.objects.remove(chair)
        return me

    def _person_meshes(self):
        """後ろ姿の聴衆の形。高さごとの断面（幅、奥行き、前後のずれ）を積み重ねて作る。

        原点は座面。+Y が前（壇の方向）。寸法は座った大人（腕を含めた肩幅 約 0.42 m、座面から頭頂 約 0.9 m）。
        肩幅、頭の大きさ、前かがみ、首の傾き、髪型を変えた 8 種類。
        """
        variants = []
        rng = random.Random(5)
        for k in range(8):
            w = rng.uniform(0.9, 1.08)  # 肩幅
            hs = rng.uniform(0.94, 1.06)  # 頭
            th = rng.uniform(0.96, 1.04)  # 胴の高さ
            lean = rng.uniform(-0.01, 0.05)  # 上体の前へのずれ（m）
            hair = k % 4  # 0 短髪, 1 長髪, 2 結んだ髪, 3 フード付きの上着
            body = [  # (z, 半幅, 半奥行き, 前後, 角ばり)
                (0.00, 0.17, 0.17, 0.02, 2.6),
                (0.08, 0.175 * w, 0.15, 0.01, 2.6),
                (0.22, 0.185 * w, 0.12, 0.0, 2.8),
                (0.36, 0.195 * w, 0.115, 0.0, 3.0),
                (0.47, 0.205 * w, 0.11, lean * 0.6, 3.2),
                (0.54, 0.215 * w, 0.105, lean * 0.8, 3.4),
                (0.58, 0.21 * w, 0.095, lean, 3.2),
                (0.605, 0.175 * w, 0.082, lean, 2.8),
                (0.628, 0.105, 0.066, lean, 2.2),
                (0.648, 0.058, 0.055, lean + 0.004, 2.0),
                (0.67, 0.052, 0.052, lean + 0.006, 2.0),
            ]
            body = [(z * th if z > 0.05 else z, rx, ry, cy, ex) for z, rx, ry, cy, ex in body]
            hz = 0.665 * th
            hl = lean + 0.012
            hd = 1.0 if hair != 3 else 1.0
            head = [
                (hz + 0.035 * hs, 0.052, 0.056, hl + 0.004, 2.0),
                (hz + 0.06 * hs, 0.068 * hs, 0.08 * hs, hl + 0.006, 2.0),
                (hz + 0.10 * hs, 0.078 * hs, 0.094 * hs, hl + 0.004, 2.0),
                (hz + 0.15 * hs, 0.08 * hs, 0.097 * hs, hl, 2.0),
                (hz + 0.195 * hs, 0.072 * hs, 0.088 * hs, hl - 0.004, 2.0),
                (hz + 0.228 * hs, 0.05 * hs, 0.062 * hs, hl - 0.006, 2.0),
                (hz + 0.245 * hs, 0.0, 0.0, hl - 0.006, 2.0),
            ]
            if hair == 1:  # 長髪: 頭の後ろの幅を足し、肩のあたりまで垂らす
                head = [(z, rx * 1.08, ry * 1.06, cy - 0.006, ex) for z, rx, ry, cy, ex in head]
                body[-3] = (body[-3][0], body[-3][1], body[-3][2] + 0.01, body[-3][3] - 0.01, body[-3][4])
                body[-2] = (body[-2][0], 0.1, 0.085, lean - 0.015, 2.2)
                body[-1] = (body[-1][0], 0.085, 0.075, lean - 0.012, 2.0)
            if hair == 3:  # フード: 首の後ろに膨らみ
                body[-2] = (body[-2][0], 0.12, 0.09, lean - 0.02, 2.4)
                body[-1] = (body[-1][0], 0.09, 0.08, lean - 0.02, 2.2)
            me = geo.loft(f"Person{k}", body + head, n=28, subsurf=1)
            if hair == 2:  # 結んだ髪: 後頭部に小さな球を足す
                bun = geo.uv_sphere(f"Bun{k}", 0.034, seg=16, rings=10)
                bun.location = (0, hl - 0.098 * hs, hz + 0.16 * hs)
                body_o = core_link_mesh(me)
                joined = geo.join([body_o, bun], f"Person{k}j")
                me = joined.data
                bpy.context.scene.collection.objects.unlink(joined)
                bpy.data.objects.remove(joined)
            variants.append(me)
        return variants

    def _chairs_and_people(self, audience, occupancy, phones, phone_path, rows):
        chair_me = self._chair_mesh()
        people = self._person_meshes() if audience else []
        person_m = self._person_material()
        for me in people:
            me.materials.append(person_m)
        self.phone_glows = []
        phone_m = None
        if phones:
            if phone_path:
                phone_m = mats.screen("AudPhoneScreen", phone_path, strength=2.5, glass=False)
            else:
                phone_m = mats.emission("AudPhoneScreen", (0.75, 0.82, 1.0, 1), 3.0)
        seats = []
        for r in range(rows):
            y = -1.9 - r * 0.98
            for side in (-1, 1):
                for i in range(9):
                    x = side * (0.85 + i * 0.56)
                    seats.append((x, y, r))
        rng = self.rng
        cand_phone = []
        for x, y, r in seats:
            ch = link(bpy.data.objects.new("Chair", chair_me), self.coll_aud)
            ch.location = (x + rng.uniform(-0.02, 0.02), y + rng.uniform(-0.03, 0.03), 0)
            ch.rotation_euler.z = math.radians(rng.uniform(-3, 3))
            if people and rng.random() < occupancy:
                me = rng.choice(people)
                p = link(bpy.data.objects.new("Person", me), self.coll_aud)
                p.location = (ch.location.x, ch.location.y + 0.02, 0.465)
                p.rotation_euler = (0, 0, math.radians(rng.uniform(-12, 12)) + math.atan2(-x, 6.0 - y) * 0.6)
                s = rng.uniform(0.94, 1.07)
                p.scale = (s, s, s)
                p["shirt"] = rng.random()
                cand_phone.append(p)
        # 手元でスマホが光っている人
        if phones and cand_phone:
            rng.shuffle(cand_phone)
            for p in cand_phone[:phones]:
                ph = geo.rounded_plane("AudPhone", 0.068, 0.145, 0.009, seg=6, coll=self.coll_aud)
                ph.parent = p
                ph.location = (0.0, 0.26, 0.30)
                ph.rotation_euler = (math.radians(-55), 0, 0)  # 画面は顔（-Y、上）を向く
                ph.rotation_euler = (math.radians(180 - 55), 0, math.radians(180))
                mats.assign(ph, phone_m)
                glow = light("PhoneGlow", "POINT", (0, 0, 0), power=0.35, color=(0.8, 0.88, 1.0), coll=self.coll_aud,
                             soft=0.04, specular=0.3, volume=0.0)
                glow.parent = p
                glow.location = (0.0, 0.2, 0.42)
                self.phone_glows.append(glow)

    def _person_material(self):
        """服は人ごとに色を変え（Object Info の乱数）、首から上は髪の暗い色にする。"""
        m = bpy.data.materials.new("Person")
        nt = m.node_tree
        p = nt.nodes["Principled BSDF"]
        p.inputs["Roughness"].default_value = 0.85
        p.inputs["Sheen Weight"].default_value = 0.5
        p.inputs["Sheen Roughness"].default_value = 0.35
        p.inputs["Specular IOR Level"].default_value = 0.3
        info = nt.nodes.new("ShaderNodeObjectInfo")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cols = ["#1d1f26", "#2a2d35", "#3a3530", "#22262e", "#4a4c52", "#1a1a1d", "#2f3a46", "#3d2f2f"]
        cr = ramp.color_ramp
        cr.interpolation = "CONSTANT"
        for i, h in enumerate(cols):
            if i < len(cr.elements):
                el = cr.elements[i]
                el.position = i / len(cols)
            else:
                el = cr.elements.new(i / len(cols))
            el.color = hexc(h)
        nt.links.new(info.outputs["Random"], ramp.inputs["Fac"])
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.69
        mr.inputs["From Max"].default_value = 0.72
        nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(mr.outputs["Result"], mix.inputs["Factor"])
        nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
        mix.inputs["B"].default_value = hexc("#0e0d0d")
        nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
        return m

    # ------------------------------------------------------------ 照明
    def _lights(self):
        c = collection("Lights")
        L = LIGHTS
        # スクリーンの光（スクリーンと同じ大きさの面光源を、スクリーンのすぐ前に置く）
        s = L["screen_key"]
        # スクリーンの枠を真横から照らして白く光らせないよう、少し前に出して一回り小さくする
        sk = light("key_screen", "AREA", (0, SCREEN_Y - 0.45, SCREEN_Z + SCREEN_H / 2), power=s["power"],
                   color=kelvin(s["temp"]), size=SCREEN_W * 0.85, size_y=SCREEN_H * 0.85, coll=c, specular=0.6,
                   volume=0.5)
        sk.rotation_euler = (math.radians(90), 0, 0)
        sk.data.spread = math.radians(120)
        self.screen_light = sk
        # 壇のスポット（演台とマイク）と、霞の中の光の筋だけを作るスポット
        s = L["stage_spot"]
        for name, tgt in (("key_lectern", (LECTERN_POS[0], LECTERN_POS[1], STAGE_H + 1.2)),
                          ("key_mic", (MIC_POS[0], MIC_POS[1], STAGE_H + 1.3))):
            light(name, "SPOT", (tgt[0] * 0.6, -3.2, ROOM_H - 0.5), target=tgt, power=s["power"],
                  color=kelvin(s["temp"]), spot_size=s["size_deg"], blend=s["blend"], coll=c, volume=0.0, soft=0.04)
        b = L["stage_beam"]
        self.beam = light("beam_mic", "SPOT", (MIC_POS[0] * 0.3, MIC_POS[1] - 0.4, ROOM_H - 0.2),
                          target=(MIC_POS[0], MIC_POS[1], STAGE_H), power=b["power"], color=kelvin(b["temp"]),
                          spot_size=b["size_deg"], blend=b["blend"], coll=c, diffuse=0.25, specular=0.6, volume=1.0,
                          soft=0.03)
        # 壇の奥からの輪郭の光（聴衆の頭と肩の縁を浮かせる）
        r = L["back_rim"]
        for x in (-4.5, 4.5):
            light(f"rim_back{x}", "SPOT", (x, ROOM_FRONT - 0.6, ROOM_H - 0.15), target=(x * 0.2, -5.5, 0.6),
                  power=r["power"], color=kelvin(r["temp"]), spot_size=50, blend=0.9, coll=c, volume=0.0, soft=0.2)
        # 客席の天井のダウンライト（ほとんど落としている）
        d = L["house_down"]
        for y in (-3.5, -7.0, -10.5):
            for x in (-4.5, 0.0, 4.5):
                light(f"house{x}_{y}", "SPOT", (x, y, ROOM_H - 0.05), target=(x, y, 0), power=d["power"],
                      color=kelvin(d["temp"]), spot_size=60, blend=0.9, coll=c, volume=0.15, soft=0.08)
                disc = geo.cylinder(f"Downlight{x}_{y}", 0.07, 0.01, seg=24, z0=ROOM_H - 0.012, coll=self.coll)
                disc.location.x, disc.location.y = x, y
                mats.assign(disc, bpy.data.materials.get("DownlightE") or mats.emission(
                    "DownlightE", kelvin(d["temp"]) + (1,), 6.0))

    def _haze(self, density):
        h = geo.box("Haze", ROOM_W - 0.2, ROOM_FRONT - ROOM_BACK - 0.2, ROOM_H - 0.1,
                    location=(0, (ROOM_FRONT + ROOM_BACK) / 2, ROOM_H / 2), coll=self.coll)
        mats.assign(h, mats.haze("HazeMat", density=density * 0.6, anisotropy=0.6, noise=0.45))
        h.visible_shadow = False
        self.haze = h
        # 壇のまわりだけ濃い霞（ヘイズマシンを焚いた壇）。スポットの光の筋が見えるようにする
        hs = geo.box("HazeStage", ROOM_W - 2.4, ROOM_FRONT + 1.6, ROOM_H - 0.3,
                     location=(0, ROOM_FRONT / 2 - 0.8, ROOM_H / 2 - 0.05), coll=self.coll)
        mats.assign(hs, mats.haze("HazeStageMat", density=density * 1.6, anisotropy=0.65, noise=0.6))
        hs.visible_shadow = False


def core_link_mesh(me):
    return link(bpy.data.objects.new(me.name + "_o", me))


def _mat_trs(t, s):
    from mathutils import Matrix
    return Matrix.Translation(t) @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
