# YouTube に上げるときの題名と概要欄

## 題名

amivoice-live 紹介動画（LT のライブ字幕を、登壇前のスライドで技術用語に強くする）

## 概要欄

勉強会・LT 会の登壇を、リアルタイムに字幕にする Web アプリ「amivoice-live」の紹介動画です。
登壇前のスライドから Claude が技術用語と読みを抜き出し、AmiVoice API の単語登録に渡します。

記事: https://zenn.dev/ponyo877/articles/117c1fc0728161
リポジトリ: https://github.com/ponyo877/amivoice-live

この動画について
- 3D の場面は Blender 5.3 で作りました。端末の画面には、実際のアプリを動かして収録した映像を貼っています。
- 登壇の音声は合成音声（Irodori-TTS）の模擬 LT です。字幕は AmiVoice API の実際の認識結果を記録し、同じ音声に合わせて流し直しました。
- 「ここまでのまとめ」の図と、スライドから作った辞書は、本物の Claude が作りました。
- 再現率と文字誤り率は、合成音声の模擬 LT 3 本で測った値です（AmiVoice API 会話_汎用エンジン）。
- ナレーションは Irodori-TTS、BGM は ACE-Step 1.5 で作りました。効果音はプログラムで合成しました。
- 前の席の札の QR コードは見本で、読むとリポジトリが開きます。
- 3D の文字のフォントは BIZ UDPGothic（SIL Open Font License 1.1）です。

## 設定

- 公開範囲: 限定公開
- 子ども向け: いいえ
- 改変または合成されたコンテンツ: はい（合成音声と生成音楽を使っているため）
