"""小道具: ノート PC、スマホ、マイクとスタンド、演台。寸法は実寸（メートル）。

ロゴや実在の製品の意匠は入れない。
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector

from . import geo, mats
from .core import empty, hexc, link, parent_keep


# ---------------------------------------------------------------- ノート PC
class Laptop:
    """14 型ほどのノート PC。画面は 16:9（収録が 1600×900 のため）。

    root（底面の中心）を動かせば全体が動く。lid_root（蝶番の軸）の X 回転で天板を開閉する。
    open_deg は天板の開き角（閉じて 0、ふつう 105〜115）。
    """

    W, D = 0.3127, 0.2213
    BASE_H, LID_H = 0.0130, 0.0058
    R = 0.011

    def __init__(self, name="Laptop", screen_path=None, open_deg=110.0, coll=None, color="#9fa3a9",
                 screen_strength=1.0, frame_start=1, frame_offset=0):
        self.coll = coll
        W, D, R = self.W, self.D, self.R
        self.alu = mats.aluminium(f"{name}_Alu", color=color, roughness=0.3)
        self.black = mats.plastic(f"{name}_KeyBlack", "#0d0e10", roughness=0.55)
        self.bezel = mats.glass_black(f"{name}_Bezel")
        self.root = empty(name, coll=coll)

        # 底の筐体
        base = geo.prism(f"{name}_Base", W, D, self.BASE_H, R, seg=14, bevel=0.0018, bevel_seg=4, coll=coll)
        mats.assign(base, self.alu)
        parent_keep(base, self.root)
        self.base = base

        # キーボードの凹み（黒い面を少し沈める）とキー
        kb_w, kb_d = 0.274, 0.112
        kb_y = 0.040
        well = geo.prism(f"{name}_KbWell", kb_w, kb_d, 0.0004, 0.004, seg=6, z0=self.BASE_H - 0.0003, coll=coll)
        well.location.y = kb_y
        mats.assign(well, mats.plastic(f"{name}_Well", "#1a1b1e", roughness=0.7))
        parent_keep(well, self.root)
        self._keys(name, kb_w, kb_d, kb_y)

        # トラックパッド（ガラス面）
        tp = geo.prism(f"{name}_Trackpad", 0.128, 0.080, 0.0002, 0.006, seg=8, z0=self.BASE_H - 0.00015, coll=coll,
                       bevel=0.00015, bevel_seg=2)
        tp.location.y = -0.062
        mats.assign(tp, mats.aluminium(f"{name}_Pad", color=color, roughness=0.2, brushed=False))
        parent_keep(tp, self.root)

        # 蝶番
        hcyl = geo.cylinder(f"{name}_HingeBar", 0.0042, W - 0.06, seg=32, z0=-(W - 0.06) / 2, coll=coll)
        hcyl.rotation_euler = (0, math.radians(90), 0)
        hcyl.location = (0, D / 2 - 0.005, self.BASE_H - 0.0012)
        mats.assign(hcyl, mats.plastic(f"{name}_HingeMat", "#2a2b2f", roughness=0.4))
        parent_keep(hcyl, self.root)

        # 天板。閉じた状態（底の上に重なる）で作り、蝶番の軸の子にする
        lid_z = self.BASE_H + 0.0008
        lid = geo.prism(f"{name}_Lid", W, D, self.LID_H, R, seg=14, z0=lid_z, bevel=0.0016, bevel_seg=4, coll=coll)
        mats.assign(lid, self.alu)
        # 画面のガラス（ベゼルごと）を天板の内側（下面）に薄い板として重ねる
        gw, gd = W - 0.006, D - 0.006
        glass = geo.prism(f"{name}_Glass", gw, gd, 0.0006, R - 0.003, seg=14, z0=lid_z - 0.0006, coll=coll,
                          bevel=0.0002, bevel_seg=2)
        mats.assign(glass, self.bezel)
        # 表示部（16:9）。天板を開くと、閉じたときの手前の縁（-Y）が画面の上になる。
        self.screen_mat = None
        if screen_path:
            self.screen_mat = mats.screen(f"{name}_Screen", screen_path, strength=screen_strength,
                                          frame_start=frame_start, frame_offset=frame_offset)
        sw = 0.2960
        sh = sw * 9 / 16
        yt = -gd / 2 + 0.0085
        disp = geo.plane(f"{name}_Display", sw, sh, coll=coll)
        # plane は +Z 向き。X 軸で 180° 回して -Z（ガラスの外）へ向ける。UV の上（v=1）は -Y 側に来る。
        disp.rotation_euler = (math.radians(180), 0, 0)
        disp.location = (0, yt + sh / 2, lid_z - 0.0006 - 0.00012)
        mats.assign(disp, self.screen_mat if self.screen_mat else self.bezel)
        self.display = disp
        lid_root = empty(f"{name}_LidRoot", location=(0, D / 2 - 0.004, self.BASE_H), coll=coll)
        for o in (lid, glass, disp):
            parent_keep(o, lid_root)
        parent_keep(lid_root, self.root)
        self.lid_root, self.lid, self.glass = lid_root, lid, glass
        self.screen_size = (sw, sh)
        self.set_open(open_deg)

    def _keys(self, name, kb_w, kb_d, kb_y):
        """キーを 1 つのメッシュにまとめて並べる（6 段）。"""
        rows = [
            [1.0] * 14,
            [1.0] * 13 + [1.5],
            [1.5] + [1.0] * 12 + [1.0],
            [1.8] + [1.0] * 11 + [1.8],
            [2.3] + [1.0] * 10 + [2.3],
            [1.0, 1.0, 1.0, 1.25, 5.0, 1.25, 1.0, 1.0, 1.0],
        ]
        gap = 0.0026
        key_h = 0.0009
        bm = bmesh.new()
        z0 = self.BASE_H - 0.0001
        row_pitch = (kb_d - 0.004) / len(rows)
        for ri, row in enumerate(rows):
            unit = (kb_w - 0.006) / sum(row)
            x = -(kb_w - 0.006) / 2
            y = kb_y + (kb_d - 0.004) / 2 - row_pitch * (ri + 0.5)
            kh = row_pitch - gap
            if ri == 0:
                kh *= 0.62  # 一番上の段は低い
                y += row_pitch * 0.19
            for u in row:
                kw = u * unit - gap
                pts = geo._dedupe(geo.rounded_rect(kw, kh, 0.0016, 4, cx=x + u * unit / 2, cy=y))
                f = bm.faces.new([bm.verts.new((px, py, z0)) for px, py in pts])
                res = bmesh.ops.extrude_face_region(bm, geom=[f])
                tv = [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]
                bmesh.ops.translate(bm, verts=tv, vec=(0, 0, key_h))
                x += u * unit
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(f"{name}_Keys")
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        keys = link(bpy.data.objects.new(f"{name}_Keys", me), self.coll)
        geo.add_bevel(keys, 0.0003, 2, weighted=False)
        mats.assign(keys, self.black)
        parent_keep(keys, self.root)
        self.keys = keys

    def set_open(self, deg):
        """蝶番（+Y の縁）を軸に、-X 回転で開く。"""
        self.lid_root.rotation_euler = (-math.radians(deg), 0, 0)

    def key_open(self, frame, deg):
        self.set_open(deg)
        self.lid_root.keyframe_insert("rotation_euler", index=0, frame=frame)


# ---------------------------------------------------------------- スマホ
class Phone:
    """6.1 型ほどのスマホ。前面のガラスに角丸の表示部、側面は金属の帯、背面にカメラ。

    収録は 390×844。表示部も同じ縦横比にする。root の原点は本体の中心。画面は +Z を向く。
    """

    W, H, T = 0.0716, 0.1476, 0.0079
    R = 0.0105

    def __init__(self, name="Phone", screen_path=None, coll=None, frame_color="#8d8f93",
                 back_color="#24262b", screen_strength=1.0, frame_start=1, frame_offset=0):
        W, H, T, R = self.W, self.H, self.T, self.R
        self.root = empty(name, coll=coll)
        self.frame_mat = mats.aluminium(f"{name}_Frame", color=frame_color, roughness=0.22, brushed=False)
        glass = mats.glass_black(f"{name}_Glass")
        back = mats.principled(f"{name}_Back", hexc(back_color), roughness=0.42, coat=0.6, coat_rough=0.25)
        core_t = T - 0.0012

        # 側面の金属の帯
        body = geo.prism(f"{name}_Body", W, H, core_t, R, seg=16, z0=-core_t / 2, bevel=0.0007, bevel_seg=4, coll=coll)
        mats.assign(body, self.frame_mat)
        parent_keep(body, self.root)

        # 前面のガラスと、その上の表示部
        fg = geo.prism(f"{name}_Front", W - 0.0003, H - 0.0003, 0.0006, R - 0.00015, seg=16, z0=core_t / 2,
                       bevel=0.00045, bevel_seg=4, coll=coll)
        mats.assign(fg, glass)
        parent_keep(fg, self.root)
        self.front = fg
        self.screen_mat = None
        if screen_path:
            self.screen_mat = mats.screen(f"{name}_Screen", screen_path, strength=screen_strength,
                                          frame_start=frame_start, frame_offset=frame_offset, glass_rough=0.05)
        dw = W - 0.0034
        dh = dw * 844 / 390
        if dh > H - 0.0034:
            dh = H - 0.0034
            dw = dh * 390 / 844
        disp = geo.rounded_plane(f"{name}_Display", dw, dh, R - 0.0019, seg=16, coll=coll)
        disp.location.z = core_t / 2 + 0.0006 + 0.00012
        mats.assign(disp, self.screen_mat if self.screen_mat else glass)
        parent_keep(disp, self.root)
        self.display = disp
        self.display_size = (dw, dh)

        # 背面のガラス
        bg = geo.prism(f"{name}_BackGlass", W - 0.0003, H - 0.0003, 0.0006, R - 0.00015, seg=16,
                       z0=-core_t / 2 - 0.0006, bevel=0.00045, bevel_seg=4, coll=coll)
        mats.assign(bg, back)
        parent_keep(bg, self.root)

        # カメラの台座と 2 つのレンズ
        bz = -core_t / 2 - 0.0006
        bump = geo.prism(f"{name}_CamBump", 0.030, 0.030, 0.0012, 0.0075, seg=10, z0=bz - 0.0012, bevel=0.0004,
                         bevel_seg=3, coll=coll)
        bump.location = (-W / 2 + 0.0185, H / 2 - 0.0185, 0)
        mats.assign(bump, back)
        parent_keep(bump, self.root)
        lens_glass = mats.principled(f"{name}_Lens", (0.0, 0.0, 0.0, 1), roughness=0.02, coat=1.0)
        ring = mats.aluminium(f"{name}_LensRing", color="#6a6c70", roughness=0.18, brushed=False)
        for i, (dx, dy) in enumerate(((-0.0065, 0.0065), (0.0065, -0.0065))):
            c = geo.cylinder(f"{name}_LensRing{i}", 0.0058, 0.0014, seg=40, z0=bz - 0.0012 - 0.0014, coll=coll,
                             bevel=0.0003)
            c.location = (-W / 2 + 0.0185 + dx, H / 2 - 0.0185 + dy, 0)
            mats.assign(c, ring)
            parent_keep(c, self.root)
            g = geo.cylinder(f"{name}_LensGlass{i}", 0.0044, 0.0002, seg=40, z0=bz - 0.0012 - 0.0015, coll=coll)
            g.location = c.location
            mats.assign(g, lens_glass)
            parent_keep(g, self.root)

        # 側面のボタン
        for i, (side, y, length) in enumerate(((1, 0.028, 0.016), (-1, 0.034, 0.010), (-1, 0.018, 0.010))):
            btn = geo.prism(f"{name}_Btn{i}", 0.0011, length, 0.0030, 0.0005, seg=4, z0=-0.0015, coll=coll,
                            bevel=0.0002, bevel_seg=2)
            btn.location = (side * (W / 2 + 0.0003), y, 0)
            mats.assign(btn, self.frame_mat)
            parent_keep(btn, self.root)


# ---------------------------------------------------------------- マイク
class Microphone:
    """ボーカル用のダイナミックマイク（一般的な形）とスタンド。

    root は床の上のスタンドの台座の中心。マイクのグリルの中心は head_pos。
    """

    def __init__(self, name="Mic", coll=None, height=1.42, tilt_deg=28.0):
        self.root = empty(name, coll=coll)
        black = mats.principled(f"{name}_Black", hexc("#0b0b0c"), roughness=0.48, coat=0.12, coat_rough=0.35, specular=0.4)
        satin = mats.principled(f"{name}_Satin", hexc("#141416"), roughness=0.55)
        chrome = mats.principled(f"{name}_Chrome", hexc("#c8cacc"), roughness=0.12, metallic=1.0)
        grille = mats.grille(f"{name}_Grille", color="#9a9ca0", hole=0.5, scale=760.0)
        foam = mats.fabric(f"{name}_Foam", "#08080a")

        # スタンド: 丸い台座、パイプ、クラッチ
        base = geo.lathe(f"{name}_Base", [(0.0, 0.0), (0.135, 0.0), (0.140, 0.004), (0.138, 0.012), (0.120, 0.020),
                                           (0.030, 0.026), (0.016, 0.034), (0.0, 0.034)], seg=96, coll=coll)
        geo.add_bevel(base, 0.0015, 2, angle=40)
        mats.assign(base, satin)
        parent_keep(base, self.root)
        pipe = geo.cylinder(f"{name}_Pipe", 0.0095, height - 0.12, seg=40, z0=0.03, coll=coll)
        mats.assign(pipe, black)
        parent_keep(pipe, self.root)
        upper = geo.cylinder(f"{name}_Upper", 0.0075, 0.20, seg=40, z0=height - 0.12, coll=coll)
        mats.assign(upper, chrome)
        parent_keep(upper, self.root)
        clutch = geo.lathe(f"{name}_Clutch", [(0.0, 0.0), (0.014, 0.0), (0.017, 0.006), (0.017, 0.030), (0.013, 0.036),
                                               (0.0, 0.036)], seg=48, coll=coll)
        clutch.location.z = height - 0.135
        mats.assign(clutch, black)
        parent_keep(clutch, self.root)

        # マイク本体はホルダーの先に、上向きに傾けて付ける
        mic = empty(f"{name}_Head", coll=coll)
        mic.location = (0, 0, height + 0.08)
        mic.rotation_euler = (math.radians(90 - tilt_deg), 0, 0)
        parent_keep(mic, self.root)
        self.mic = mic
        # ホルダー（クリップ）
        clip = geo.lathe(f"{name}_Clip", [(0.0, -0.03), (0.010, -0.03), (0.013, -0.02), (0.0135, 0.025),
                                           (0.0, 0.025)], seg=40, coll=coll)
        clip.location = (0, 0, height + 0.06)
        mats.assign(clip, black)
        parent_keep(clip, self.root)

        # 本体: 持ち手（細くなる円錐）、継ぎ目の輪、グリル（球に近い形）
        # ローカル Z が先端（グリル）向き
        handle = geo.lathe(f"{name}_Handle", [(0.0, -0.105), (0.0105, -0.105), (0.0118, -0.100), (0.0128, -0.04),
                                               (0.0158, 0.02), (0.0172, 0.035), (0.0, 0.035)], seg=64, coll=coll)
        mats.assign(handle, black)
        handle.parent = mic
        band = geo.lathe(f"{name}_Band", [(0.0, 0.034), (0.0176, 0.034), (0.0186, 0.038), (0.0186, 0.052),
                                           (0.0178, 0.0565), (0.0, 0.0565)], seg=64, coll=coll)
        mats.assign(band, chrome)
        band.parent = mic
        # グリル: 外側の網（穴あき）と、中の黒いスポンジ。球（半径 25.5 mm、中心 z=74 mm）の下を切った形
        rg, zc = 0.0255, 0.0745
        a0 = -math.acos(0.0176 / rg)
        prof = []
        for i in range(29):
            a = a0 + (math.pi / 2 - a0) * i / 28
            prof.append((rg * math.cos(a) if i < 28 else 0.0, zc + rg * math.sin(a)))
        g = geo.lathe(f"{name}_Grille", prof, seg=96, coll=coll)
        mats.assign(g, grille)
        g.parent = mic
        sp = geo.lathe(f"{name}_Foam", [(r * 0.93, zc + (z - zc) * 0.93) for r, z in prof], seg=48, coll=coll)
        mats.assign(sp, foam)
        sp.parent = mic
        # グリルの帯（中央の縁取り）
        ring = geo.lathe(f"{name}_GrilleRing", [(0.0, 0.0705), (0.0262, 0.0705), (0.0266, 0.0725), (0.0262, 0.0745),
                                                 (0.0, 0.0745)], seg=96, coll=coll)
        mats.assign(ring, mats.aluminium(f"{name}_RingAlu", color="#8e9094", roughness=0.25, brushed=False))
        ring.parent = mic
        self.grille = g
        # ケーブル: 本体の尻から床へ
        self.height = height

    def head_world(self):
        bpy.context.view_layer.update()
        return self.mic.matrix_world @ Vector((0, 0, 0.074))


# ---------------------------------------------------------------- 演台
def lectern(name="Lectern", coll=None, w=0.62, d=0.48, h=1.08):
    """天板が少し傾いた演台。木目は使わず、黒に近い化粧板。"""
    root = empty(name, coll=coll)
    body_m = mats.principled(f"{name}_Body", hexc("#16161a"), roughness=0.5, coat=0.3, coat_rough=0.3)
    top_m = mats.principled(f"{name}_Top", hexc("#1a1b1f"), roughness=0.58, coat=0.12, coat_rough=0.3)
    body = geo.box(f"{name}_Body", w, d, h - 0.04, location=(0, 0, (h - 0.04) / 2), coll=coll, bevel=0.004, seg=3)
    mats.assign(body, body_m)
    parent_keep(body, root)
    top = geo.box(f"{name}_Top", w + 0.06, d + 0.06, 0.035, location=(0, 0, h - 0.02), coll=coll, bevel=0.006, seg=4)
    top.rotation_euler = (math.radians(-8), 0, 0)
    mats.assign(top, top_m)
    parent_keep(top, root)
    # 前面の細い発光の線（会場の差し色）
    strip = geo.box(f"{name}_Strip", w - 0.04, 0.002, 0.006, location=(0, -d / 2 - 0.001, h - 0.14), coll=coll)
    mats.assign(strip, mats.emission(f"{name}_StripE", hexc("#ffd23f"), 3.0))
    parent_keep(strip, root)
    return root, top
