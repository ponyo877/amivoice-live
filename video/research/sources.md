# 参考にした資料

紹介動画を Blender で作るにあたり、海外で支持されている上級者向けの資料を動画 5 本、記事 5 本選んだ。
選んだ日は 2026-12-03。

## 選び方

動画は、yt-dlp で YouTube の検索結果（`ytsearch25:`）を 7 つの観点（上級者向け全般、製品アニメーション、写実的なライティング、モーショングラフィックス、ハードサーフェスモデリング、カメラアニメーション、合成）で取り、再生数と高評価数で並べた。
そのうえで、紹介動画に要る技術（端末のモデリング、製品の見せ方、ライティング、カメラの動き、色管理と合成）を 1 本ずつ受け持つように 5 本を選んだ。
同じ観点で再生数がいちばん多い動画を選んでいる（例外は備考に書く）。
数字は `video/research/candidates.tsv` と `search1.tsv` に残した。

記事には再生数のような公開された数字がない。
そこで、Blender の公式スタジオ、公式の開発者ブログ、業界誌のように、書き手や媒体の実績で選んだ。
最初の候補だった CG Cookie と Creative Shrimp の記事は、読めなかったか記事ではなかったので外した（`video/findings.md` に経緯がある）。

## 動画

| # | 受け持つ技術 | 動画 | チャンネル（登録者） | 再生数 | 高評価 | 公開 | 長さ |
|---|---|---|---|---|---|---|---|
| V1 | 端末のモデリングと製品アニメーション | [Product Animation in Blender: Phone](https://www.youtube.com/watch?v=lZPedlX6CMw) | Derek Elliott（25.8 万） | 1,794,563 | 44,907 | 2019-10-22 | 1:15:15 |
| V2 | カメラの動き | [Tutorial: Quick Smooth Camera Movements in Blender](https://www.youtube.com/watch?v=a7qyW1G350g) | Polyfjord（79.8 万） | 2,121,280 | 86,129 | 2020-03-10 | 9:50 |
| V3 | 製品のライティング | [How to Make Studio Lighting in Blender](https://www.youtube.com/watch?v=5UCc3Z_-ibs) | Blender Guru（345 万） | 1,006,538 | 31,785 | 2020-05-13 | 23:55 |
| V4 | ハードサーフェスモデリング | [6 Blender Hard-Surface Modeling Tricks I Wish I Knew Earlier](https://www.youtube.com/watch?v=Ml2t8uxPAQU) | CG Boost（41.5 万） | 894,170 | 51,677 | 2024-08-01 | 9:31 |
| V5 | 色管理、レンダーパス、合成 | [Render like a professional in Blender (ACES, View Layers, Passes)](https://www.youtube.com/watch?v=vtdczoXVyvQ) | Robin Squares（5.9 万） | 566,901 | 26,279 | 2024-07-09 | 34:21 |

備考:

- V3 は、同じ Blender Guru の [Fundamentals of Lighting in Blender](https://www.youtube.com/watch?v=ENnEYoUpFfU)（2026-05、21.6 万回）より古いが、再生数が 4 倍以上あるので V3 を選んだ。
- V5 の観点（合成）でいちばん再生数が多いのは Ian Hubert の [Wild Tricks for Greenscreen in Blender](https://www.youtube.com/watch?v=RxD6H3ri8RI)（229 万回）だが、実写の合成の話で、この動画には使わないので外した。
- V1〜V3 は Blender 2.8〜2.9 の時代の動画なので、Blender 5.3 で名前や仕様が変わったところは、リリースノートで確かめて読み替える。

## 記事

| # | 受け持つ技術 | 記事 | 書き手、媒体 | 公開 |
|---|---|---|---|---|
| A1 | ライティングの考え方 | [Lighting: The Big Picture On Beautiful Pictures](https://studio.blender.org/blog/lighting-big-picture-beautiful-pictures/) | Blender Studio（Blender 公式のアニメーションスタジオ） | 2021-05-03 |
| A2 | EEVEE で本番の映像を作る | [Rendering Snow Parkour Animation with EEVEE](https://studio.blender.org/blog/rendering-snow-parkour-animation-with-eevee/) | Blender Studio | 2022-06-29 |
| A3 | ショットのライティングの手順 | [Sprite Fright Workflow: Lighting & Set Dressing](https://studio.blender.org/blog/sprite-fright-workflow-lighting-set-dressing/) | Blender Studio | 2021 |
| A4 | EEVEE で長編を作った実例 | [From Blender To Big Screen: Flow Director Shared His Journey](https://80.lv/articles/award-winning-flow-s-director-breaks-down-how-blender-made-the-film-possible) | 80 Level（Gints Zilbalodis 監督への取材） | 2025-01-28 |
| A5 | 新しい EEVEE の仕組み | [EEVEE Next Generation in Blender 4.2 LTS](https://code.blender.org/?p=12093) | Blender Developers Blog | 2024-07-11 |

補助に読んだもの:

- [Blender Studio Artist Guide: Lighting](https://studio.blender.org/tools/artist-guide/shot-production/lighting)
- Blender 5.3 のマニュアル（[色管理](https://docs.blender.org/manual/en/5.3/render/color_management/index.html)、[EEVEE のレンダー設定](https://docs.blender.org/manual/en/5.3/render/eevee/render_settings/index.html)）
- Blender 5.0〜5.3 の[リリースノート](https://developer.blender.org/docs/release_notes/5.3/)（Python API、EEVEE、Cycles、Compositor、Sequencer、Rendering、Color Management、Modeling、Geometry Nodes、Core、User Interface）

字幕と記事の本文は `video/.cache/`（git に入れない）に置いた。
