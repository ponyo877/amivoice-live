"""場面の初期化、レンダー設定、色管理、仕上げ（Compositor）、アニメーションの補助。

Blender 5.3 の API で書く（5.0 で消えた action.fcurves、scene.node_tree、Composite ノードは使わない）。
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass

import bpy
import bpy_extras.anim_utils as anim_utils
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
VIDEO = os.path.join(ROOT, "video")
ASSETS = os.path.join(VIDEO, "assets")
FONT_REG = os.path.join(ASSETS, "fonts", "BIZUDPGothic-Regular.ttf")
FONT_BOLD = os.path.join(ASSETS, "fonts", "BIZUDPGothic-Bold.ttf")

FPS = 30
YELLOW = (1.0, 0.824, 0.247)  # アプリの字幕の黄色 #ffd23f（sRGB）


def srgb(c):
    """sRGB の 0..1 をリニアに直す（Base Color などはリニアで入れる）。"""
    def f(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return tuple(f(x) for x in c[:3]) + ((c[3],) if len(c) > 3 else (1.0,))


def hexc(h: str):
    h = h.lstrip("#")
    return srgb(tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))


# ---------------------------------------------------------------- 引数
@dataclass
class Args:
    preview: bool = False  # 下見（解像度 50%、サンプル少なめ）
    still: int | None = None  # 1 枚だけ描くフレーム
    out: str = ""
    start: int | None = None
    end: int | None = None
    percent: int | None = None
    samples: int | None = None
    blend: str = ""  # .blend に保存するパス（確認用）
    step: int = 1  # 連番を間引いて描く（下見用）


def parse_args() -> Args:
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--still", type=int)
    ap.add_argument("--out", default="")
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--percent", type=int)
    ap.add_argument("--samples", type=int)
    ap.add_argument("--blend", default="")
    ap.add_argument("--step", type=int, default=1)
    a, _rest = ap.parse_known_args(argv)  # ショット固有の引数（--mode など）は各ショットで読む
    return Args(**vars(a))


# ---------------------------------------------------------------- 場面
def reset(frames: int, name: str = "shot") -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = name
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = frames
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    world = bpy.data.worlds.new("World")
    scene.world = world
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0
    return scene


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def empty(name, location=(0, 0, 0), parent=None, coll=None):
    e = link(bpy.data.objects.new(name, None), coll)
    e.location = location
    e.empty_display_size = 0.1
    if parent:
        e.parent = parent
    return e


def parent_keep(child, parent):
    # 作ったばかりの Empty の matrix_world は、依存グラフを更新するまで単位行列のまま。先に更新する
    bpy.context.view_layer.update()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


# ---------------------------------------------------------------- レンダー
def setup_render(scene, args: Args, samples: int = 96, look: str = "AgX - Medium High Contrast",
                 exposure: float = 0.0, volumes: bool = False, motion_blur: bool = True,
                 view: str = "AgX"):
    scene.render.engine = "BLENDER_EEVEE"
    ee = scene.eevee
    ee.taa_render_samples = args.samples or (max(16, samples // 4) if args.preview else samples)
    ee.taa_samples = 16
    ee.use_raytracing = True
    ee.ray_tracing_method = "SCREEN"
    rt = ee.ray_tracing_options
    rt.resolution_scale = "2" if args.preview else "1"
    rt.trace_max_roughness = 0.6
    rt.screen_trace_quality = 0.6
    rt.screen_trace_thickness = 0.25
    rt.use_denoise = True
    ee.use_fast_gi = True
    ee.fast_gi_method = "GLOBAL_ILLUMINATION"
    ee.fast_gi_resolution = "2"
    ee.fast_gi_ray_count = 4
    ee.fast_gi_step_count = 8
    ee.use_shadows = True
    ee.shadow_ray_count = 2
    ee.shadow_step_count = 6
    ee.shadow_resolution_scale = 1.0
    ee.shadow_pool_size = "1024"
    ee.use_bokeh_jittered = True
    ee.bokeh_overblur = 5.0
    ee.clamp_surface_indirect = 10.0
    ee.use_overscan = True
    ee.overscan_size = 3.0
    if volumes:
        # 2 → 4 → 8 と粗くしても、霞は滑らかなので見た目はほぼ変わらず（4 と 8 の差は PSNR 58〜60 dB）、1 コマが速くなる
        ee.volumetric_tile_size = "8"
        ee.volumetric_samples = 64 if args.preview else 96
        ee.volumetric_sample_distribution = 0.85
        ee.use_volumetric_shadows = True
        ee.volumetric_shadow_samples = 16
        ee.volumetric_light_clamp = 0.0
        ee.volumetric_ray_depth = 8
    scene.render.use_motion_blur = motion_blur
    scene.render.motion_blur_shutter = 0.5
    ee.motion_blur_steps = 1
    scene.render.use_high_quality_normals = True
    scene.render.filter_size = 1.5
    scene.render.resolution_percentage = args.percent or (50 if args.preview else 100)

    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = view
    if look:
        scene.view_settings.look = look
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1.0

    img = scene.render.image_settings
    img.media_type = "IMAGE"
    img.file_format = "PNG"
    img.color_mode = "RGB"
    img.color_depth = "8"  # 書き出しは 8 bit の H.264。保存のときにディザをかける
    scene.render.dither_intensity = 1.0
    img.compression = 15
    img.compression = 15
    scene.render.use_file_extension = True


def _append_comp_asset(name):
    path = os.path.join(bpy.utils.system_resource("DATAFILES"), "assets", "nodes", "compositing_nodes_essentials.blend")
    with bpy.data.libraries.load(path, link=False, assets_only=True) as (src, dst):
        dst.node_groups = [name]
    return dst.node_groups[0]


def _set_effect_input(effect, name, value):
    for item in effect.node_group.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == name:
            getattr(effect.properties.inputs, item.identifier).value = value
            return
    raise KeyError(name)


def setup_post(scene, bloom: float = 0.35, bloom_threshold: float = 1.0, bloom_size: float = 0.7,
               vignette: float = 0.35, dispersion: float = 0.006, streaks: float = 0.0):
    """仕上げ: 光のにじみ（Glare Bloom）、ごく弱い色収差、ビネット。

    5.3 では Compositor がエフェクトの積み重ね（scene.compositor_effects）になった。
    """
    tree = bpy.data.node_groups.new("Post", "CompositorNodeTree")
    tree.interface.new_socket(name="Image", in_out="INPUT", socket_type="NodeSocketColor")
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    gi = tree.nodes.new("NodeGroupInput")
    go = tree.nodes.new("NodeGroupOutput")
    L = tree.links.new
    cur = gi.outputs["Image"]
    if bloom > 0:
        g = tree.nodes.new("CompositorNodeGlare")
        g.inputs["Type"].default_value = "Bloom"
        g.inputs["Quality"].default_value = "High"
        g.inputs["Threshold"].default_value = bloom_threshold
        g.inputs["Strength"].default_value = bloom
        g.inputs["Size"].default_value = bloom_size
        L(cur, g.inputs["Image"])
        cur = g.outputs["Image"]
    if streaks > 0:
        s = tree.nodes.new("CompositorNodeGlare")
        s.inputs["Type"].default_value = "Streaks"
        s.inputs["Quality"].default_value = "High"
        s.inputs["Threshold"].default_value = 2.0
        s.inputs["Strength"].default_value = streaks
        L(cur, s.inputs["Image"])
        cur = s.outputs["Image"]
    if dispersion > 0:
        lens = tree.nodes.new("CompositorNodeLensdist")
        lens.inputs["Distortion"].default_value = 0.0
        lens.inputs["Dispersion"].default_value = dispersion
        L(cur, lens.inputs["Image"])
        cur = lens.outputs["Image"]
    L(cur, go.inputs["Image"])
    eff = scene.compositor_effects.new("Post")
    eff.node_group = tree
    if vignette > 0:
        v = scene.compositor_effects.new("Vignette")
        v.node_group = _append_comp_asset("Vignette")
        _set_effect_input(v, "Factor", vignette)
        _set_effect_input(v, "Feather", 0.6)
    scene.render.use_compositing = True


# ---------------------------------------------------------------- カメラ
def camera(name="Camera", lens=50.0, fstop=2.8, focus=None, sensor=36.0, clip=(0.01, 200.0)):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = sensor
    cd.clip_start, cd.clip_end = clip
    cd.dof.use_dof = fstop is not None
    if fstop is not None:
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 9
        cd.dof.aperture_rotation = math.radians(10)
        cd.dof.aperture_ratio = 1.0
    if focus is not None:
        cd.dof.focus_object = focus
    cam = link(bpy.data.objects.new(name, cd))
    bpy.context.scene.camera = cam
    return cam


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = d.to_track_quat("-Z", "Y")
    obj.rotation_mode = "XYZ"


def track_to(obj, target_obj):
    c = obj.constraints.new("TRACK_TO")
    c.target = target_obj
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return c


# ---------------------------------------------------------------- 時間とイージング
def ease(t, kind="inOutCubic"):
    t = min(1.0, max(0.0, t))
    if kind == "linear":
        return t
    if kind == "inOutSine":
        return -(math.cos(math.pi * t) - 1) / 2
    if kind == "inOutCubic":
        return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
    if kind == "inOutQuint":
        return 16 * t ** 5 if t < 0.5 else 1 - (-2 * t + 2) ** 5 / 2
    if kind == "inOutExpo":
        if t in (0.0, 1.0):
            return t
        return 2 ** (20 * t - 10) / 2 if t < 0.5 else (2 - 2 ** (-20 * t + 10)) / 2
    if kind == "outCubic":
        return 1 - (1 - t) ** 3
    if kind == "outQuint":
        return 1 - (1 - t) ** 5
    if kind == "outExpo":
        return 1.0 if t == 1.0 else 1 - 2 ** (-10 * t)
    if kind == "inCubic":
        return t ** 3
    if kind == "outBack":
        c1 = 1.70158
        c3 = c1 + 1
        return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
    if kind == "smoother":
        return t * t * t * (t * (t * 6 - 15) + 10)
    raise ValueError(kind)


def sec(s: float) -> int:
    return int(round(s * FPS))


def channelbag(idb):
    ad = idb.animation_data
    return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)


def set_interp(idb, interp="LINEAR"):
    if not idb.animation_data or not idb.animation_data.action:
        return
    for fc in channelbag(idb).fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interp
        fc.update()


def bake(idb, path, frames_values, index=-1):
    """毎フレームの値をキーにする。値は数値か、ベクトル（タプル）。"""
    head, _, tail = path.rpartition(".")
    owner = idb.path_resolve(head) if head else idb
    for f, v in frames_values:
        setattr(owner, tail, tuple(v) if isinstance(v, (tuple, list, Vector)) else v)
        idb.keyframe_insert(path, frame=f, index=index)


def animate(idb, path, keys, kind="inOutCubic", index=-1, step=1):
    """制御点 [(frame, value), ...] の間を、イージングで毎フレーム補って焼き込む。

    区間ごとに同じイージングを掛ける。値がタプルなら成分ごとに補う。
    """
    keys = sorted(keys, key=lambda k: k[0])
    out = []
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        for f in range(f0, f1, step):
            t = ease((f - f0) / max(1, f1 - f0), kind)
            out.append((f, _lerp(v0, v1, t)))
    out.append(keys[-1])
    bake(idb, path, out, index=index)
    set_interp(idb, "LINEAR")


def _lerp(a, b, t):
    if isinstance(a, (tuple, list, Vector)):
        return tuple(x + (y - x) * t for x, y in zip(a, b))
    return a + (b - a) * t


def catmull(points, t):
    """制御点を通る滑らかな曲線（Catmull-Rom、端は延長）上の、0..1 の位置の点。"""
    pts = [Vector(p) for p in points]
    if len(pts) == 1:
        return pts[0]
    pts = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    n = len(pts) - 3
    x = min(0.999999, max(0.0, t)) * n
    i = int(x)
    u = x - i
    p0, p1, p2, p3 = pts[i:i + 4]
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)


def path_move(obj, points, f0, f1, kind="inOutCubic", prop="location"):
    """制御点を通る曲線の上を、f0 から f1 までイージングで動かす。"""
    vals = []
    for f in range(f0, f1 + 1):
        t = ease((f - f0) / max(1, f1 - f0), kind)
        vals.append((f, tuple(catmull(points, t))))
    bake(obj, prop, vals)
    set_interp(obj, "LINEAR")


def drift_noise(obj, path="location", strength=0.004, scale=60.0, seed=0):
    """ステディカムのような、ごくゆっくりした揺れを F-Curve の Noise で足す。"""
    if not obj.animation_data or not obj.animation_data.action:
        obj.keyframe_insert(path, frame=1)
    for fc in channelbag(obj).fcurves:
        if fc.data_path != path:
            continue
        m = fc.modifiers.new("NOISE")
        m.strength = strength
        m.scale = scale
        m.phase = seed * 13.7 + fc.array_index * 41.3
        m.depth = 1


# ---------------------------------------------------------------- 描画
def render(scene, args: Args, out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    if os.environ.get("NO_SHADOW_JITTER"):  # 影の再描画を毎サンプル行わない（速さと見た目を比べる用）
        for ld in bpy.data.lights:
            ld.use_shadow_jitter = False
    if os.environ.get("PRE_RENDER"):  # 試し描きで設定を差し替える台本（例: 速さの切り分け）
        exec(open(os.environ["PRE_RENDER"]).read())
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.still is not None:
        scene.frame_set(args.still)
        path = args.out or os.path.join(out_dir, f"still_{args.still:04d}.png")
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        print(f"[render] still {args.still} -> {path}")
        return
    scene.frame_start = args.start or scene.frame_start
    scene.frame_end = args.end or scene.frame_end
    scene.frame_step = args.step
    scene.render.filepath = os.path.join(out_dir, "f_")
    scene.render.use_overwrite = False  # 途中で止まっても、描いたフレームから再開する
    scene.render.use_placeholder = True
    bpy.ops.render.render(animation=True)
    print(f"[render] {scene.frame_start}-{scene.frame_end} -> {out_dir}")
