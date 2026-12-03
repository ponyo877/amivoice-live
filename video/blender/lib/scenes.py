"""複数のショットで使う場面の組み立て。会場の照明はここで 1 回だけ決め、全ショットで共有する。"""
from __future__ import annotations

import math
import os

import bpy

from . import core, geo, mats, props, venue

REC = os.path.join(core.ASSETS, "rec")
PRESENT = os.path.join(REC, "take2", "speaker.mp4")  # 字幕だけの全画面（会場のスクリーン）
SPEAKER = os.path.join(REC, "take3", "speaker.mp4")  # 登壇者の画面（辞書のタブ → 配信）
VIEWER_PC = os.path.join(REC, "take3", "viewer-pc.mp4")
PHONE = os.path.join(REC, "take3", "phone.mp4")
REPORT = os.path.join(REC, "take3", "report.mp4")

# 収録の中の時刻（秒）。収録の頭からの経過で、映像テクスチャの frame_offset に使う
PRESENT_T0 = 7.0  # take2: 配信を始めてから字幕が出始めるまでの頭
VIEW_T0 = 3.4  # take3 の参加者の画面: 配信の開始
KEY_LINE = 103.0  # 音声の中で blockConcurrencyWhile の行が確定する時刻


def offset_frames(seconds: float) -> int:
    return max(0, int(round(seconds * core.FPS)))


def venue_scene(present_at=60.0, phones=0, haze=0.022, laptop_screen=None, laptop_at=0.0, audience=True,
                rows=9, screen_strength=4.0):
    """会場、演台、ノート PC、マイクを置く。present_at は、スクリーンに映す字幕の収録の中の時刻（秒）。"""
    v = venue.Venue(screen_path=PRESENT, screen_strength=screen_strength,
                    frame_offset=offset_frames(present_at), phones=phones, phone_path=None, haze=haze,
                    audience=audience, rows=rows)
    lr, top = props.lectern()
    lr.location = (venue.LECTERN_POS[0], venue.LECTERN_POS[1], venue.STAGE_H)
    lr.rotation_euler.z = math.radians(-16)  # 正面（-Y）を客席の中央へ少し向ける
    lp = props.Laptop(screen_path=laptop_screen, open_deg=106, frame_offset=offset_frames(laptop_at))
    # 演台の天板は登壇者の側（+Y）へ 8° 傾いている。PC は手前（トラックパッド）を登壇者へ向ける。
    # Euler XYZ は X → Z の順に回るので、先に +8° 傾けてから 180° 回すと、傾きが +Y 側になる。
    lp.root.parent = lr
    lp.root.location = (0.0, 0.0, 1.079)
    lp.root.rotation_euler = (math.radians(8), 0, math.radians(180))
    mic = props.Microphone()
    mic.root.location = (venue.MIC_POS[0], venue.MIC_POS[1], venue.STAGE_H)
    mic.root.rotation_euler.z = math.radians(180 + 18)
    return dict(venue=v, lectern=lr, laptop=lp, mic=mic)
