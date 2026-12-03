# amivoice-live

勉強会・LT 会の登壇を、リアルタイムに字幕にする Web アプリです。

作った経緯と、辞書の効き目を測った実験は Zenn の記事にまとめています: [LT のライブ字幕を、登壇前のスライドで技術用語に強くする（AmiVoice API）](https://zenn.dev/ponyo877/articles/117c1fc0728161)

![登壇者の画面で字幕が流れる様子（模擬 LT の音声ファイルを流したところ）](docs/zenn/images/live.gif)

紹介動画（1 分半、YouTube の限定公開）: https://youtu.be/S-M0TyCzp9U

操作の流れの動画（3 分半、YouTube の限定公開）: https://youtu.be/2QE6SkAue8Q

- 登壇スライドの PDF から、誤認識されやすい技術用語とその読みを Claude が抜き出し、AmiVoice API のユーザー辞書（`profileWords`）に登録します。
- Zenn の技術記事 1,641 本によく出る技術用語 1,830 語の辞書を前もって用意し、スライドの辞書に重ねて渡します（ハイブリッドエンジンだけ。登壇者の画面の設定で外せます）。
- 参加者は QR コードを読むだけで、手元のスマホで字幕を追えます。プロジェクターや OBS に重ねる透過表示もあります。
- 配信中は、字幕が少したまるたびに Claude がそれまでの話の内容をまとめ直し、論旨の図（問題・原因・対策・道具などの節と矢印）、話の流れ、用語の説明、質疑応答を、参加者の画面に字幕と並べて出します。いま話している内容にあたる節には「いま」の印が付きます。
- 質疑応答で話者が替わると、AmiVoice の話者ダイアライゼーションで話者ごとに色を分けます。
- 認識エンジンが自信を持てなかった語（信頼度の低い語）を点線で示します。読み手は「ここは誤認識かもしれない」と分かります。
- 登壇が終わると、録音を AmiVoice の非同期 HTTP API で認識し直し、精度の高いアーカイブ字幕（話者付きの WebVTT・Markdown）を作ります。
- 同じ録音から、話す速さ・フィラー（「えー」「あのー」）・感情解析による声の勢いの推移をまとめた、登壇者向けの振り返りを作ります。
- 振り返りでは、自信のない語と前後の文脈を Claude に渡し、次の登壇に向けて辞書に足すべき語と読みを提案してもらえます。

## しくみ

```mermaid
flowchart LR
  subgraph 登壇者のブラウザ
    Mic[マイク / タブの音声] --> Worklet[AudioWorklet<br/>16kHz PCM に変換]
  end
  Worklet -- WebSocket（100ms ごとの PCM） --> DO
  subgraph Cloudflare
    W[Worker<br/>/api/*] --> DO[Durable Object<br/>1 勉強会 = 1 インスタンス]
    W -- PDF --> Claude[Claude API<br/>用語と読みの抽出<br/>まとめと図解]
    DO -- 確定した字幕 --> Claude
  end
  DO -- WebSocket（s コマンド + p パケット） --> Ami[AmiVoice API<br/>wss://acp-api.amivoice.com/v1/nolog/]
  Ami -- 途中結果 U / 確定結果 A --> DO
  DO -- WebSocket（字幕） --> V1[参加者のスマホ]
  DO --> V2[プロジェクター / OBS]
  DO -- 同じ PCM を録音 --> R2[(R2)]
  R2 -- 終了後、アラームで送信 --> Async[AmiVoice 非同期 HTTP API v2<br/>アーカイブ用・振り返り用の 2 ジョブ]
  Async -- 結果 --> DO
```

- **API キーはサーバ側だけに置きます。** AmiVoice のドキュメントは、ブラウザから直接つながずにプロキシ経由で接続することを推奨しています。Durable Object がその役を担い、同じインスタンスが字幕の配信も受け持ちます。
- **1 つの勉強会に 1 つの Durable Object を割り当てます。** 登壇者の音声を AmiVoice に中継し、途中結果と確定結果を参加者全員に配ります。参加者の接続は WebSocket Hibernation で受けるので、待機中に費用はほとんどかかりません。
- **辞書の書式は、エンジンの種類に合わせて組み立てます。** ハイブリッドエンジン（`-a-general` など）には「表記 読み」を、End to End エンジン（`-a2-ja-general`）には表記だけを単語強調として渡します。
- **途中で切れても続きから字幕を出します。** AmiVoice のセッションが切れたら自動でつなぎ直し、それまでに送った音声の長さを足して、字幕の時刻を通し時刻にそろえます。
- **AmiVoice 側にログを残さない接続先を使います。** WebSocket は `/v1/nolog/` に、非同期 HTTP API は `loggingOptOut=True` を付けて送ります。
- **ライブ字幕とアーカイブを、同じ音声で比べます。** Durable Object は AmiVoice に送る PCM をそのまま R2 にマルチパートアップロードします。終了後のアーカイブはこの録音から作るので、両者の違いはエンジンと処理方式の違いだけになります。
- **終了後の処理は Durable Object のアラームで進めます。** 録音を WAV にしてストリームのまま 2 つのジョブを出し、10 秒ごとに状態を見に行きます。
- **月の使用量に上限を設けます。** 全部の勉強会をまたいで AmiVoice に送った音声の長さを 1 つの Durable Object で数え、`AMIVOICE_MONTHLY_LIMIT_HOURS`（既定 9 時間）に達したら配信を始めさせず、終了後のジョブも出しません。感情分析は別に課金されるので `AMIVOICE_SENTIMENT_LIMIT_MINUTES`（既定 55 分）で別に抑え、超えたら感情分析なしで振り返りを作ります。実際の課金は発話区間だけですが、送った長さ全体を数えて多めに見積もります。1 回の登壇で、ライブ・アーカイブ・振り返りの 3 回分（登壇の長さの 3 倍）を使います。

| ジョブ | エンジン | 指定 | 使い道 |
|---|---|---|---|
| アーカイブ | `-a-general`（ハイブリッド） | `speakerDiarization=True` | 話者付きの字幕と、話者ごとの発話時間 |
| 振り返り | `-a-general`（ハイブリッド） | `sentimentAnalysis=True` `keepFillerToken=1` | 感情解析・フィラー・読み付きの信頼度。フィラーを残せるのはハイブリッドエンジンだけです |

非同期 HTTP API ではバッチ用の End to End エンジン（`-a2b-ja-general`）が推奨されていますが、模擬 LT の評価では、スライドから作った辞書を入れたときの CER と用語の再現率がハイブリッドエンジンのほうがずっとよかったので、アーカイブもハイブリッドエンジンで作ります（辞書の読みで照合できるため）。

## 動かす

必要なもの: Node.js 22.18 以上、AmiVoice API の API キー、Claude API の API キー（スライドから辞書を作る場合）。

1. AmiVoice API に登録して API キーを取得します（[登録方法](https://acp.amivoice.com/blog/trial_amivoice_api/)）。
2. 依存パッケージを入れ、設定ファイルを作ります。

   ```sh
   npm install
   cp .dev.vars.example .dev.vars   # AMIVOICE_API_KEY と ANTHROPIC_API_KEY を書く
   npm run dev
   ```

3. 表示された URL（例: http://localhost:5173 ）を開き、ルームを作ります。登壇者の画面で「配信を始める」を押して話すと、字幕が出ます。参加者用の URL は QR コードの下にあります。

### API キーなしで試す

AmiVoice のプロトコルを真似るモックサーバがあります。音量で発話を区切り、決まった例文を返します。WebSocket API と非同期 HTTP API の両方に応え、話者ダイアライゼーション・信頼度・フィラー・感情解析の値もそれらしく作って返します。

```sh
npm run mock   # 別のターミナルで
# .dev.vars.example のモック用の 3 行のコメントを外して .dev.vars に書き、AMIVOICE_API_KEY=dummy にして
npm run dev
```

ブラウザを使わずに通しで確かめるときは、次を実行します。配信の終了後、アーカイブと振り返りができるまで待って結果を出します。

```sh
node scripts/smoke.ts --audio 音声ファイル --base http://localhost:5173 --diarization
```

下の「精度と遅延を測る」で記録した AmiVoice の実際の応答（`eval/out/*.jsonl`）を、届いた音声の長さに合わせて返し直すこともできます。AmiVoice を使わずに本物の字幕で画面やまとめを確かめるときに使います（まとめを作るには `.dev.vars` に本物の `ANTHROPIC_API_KEY` が要ります）。

```sh
MOCK_REPLAY=eval/out/rag.a-general.slides.jsonl npm run mock
node scripts/smoke.ts --mock --audio eval/data/rag.wav --dictionary eval/data/rag.slides.dict.json --no-archive --base http://localhost:5173
```

`MOCK_REPLAY_ASYNC` に `eval/async.ts` の記録（`eval/out/*.async.json`、カンマ区切りで複数）を渡すと、アーカイブ字幕と振り返りの非同期 HTTP API も、要求（話者ダイアライゼーション、フィラー、感情分析）がいちばん近い記録の本物の結果を返します。

### デプロイ

```sh
npx wrangler r2 bucket create amivoice-live-recordings
npx wrangler secret put AMIVOICE_API_KEY
npx wrangler secret put ANTHROPIC_API_KEY
npx wrangler secret put ADMIN_PASSPHRASE   # 公開環境では、ルームを作るのに合言葉を必須にする
npm run deploy
```

`ADMIN_PASSPHRASE` を設定していない場合、ルームを作れるのは localhost からだけです。

録音には質問者の声も入ります。参加者の画面には「録音中」と表示されますが、勉強会の冒頭でも録音することを伝えてください。録音は振り返りの画面から削除できます。R2 のライフサイクルルールで、一定期間後に自動で消すこともできます（例: `npx wrangler r2 bucket lifecycle add amivoice-live-recordings expire-recordings rooms/ --expire-days 30`）。AmiVoice 側の非同期 API の結果は、処理の完了から 7 日間保存されます。

## 精度と遅延を測る

`eval/` には、字幕アプリと同じ条件（16kHz PCM を 100ms ごとに送信）で AmiVoice API に音声を流し、条件の組み合わせを比べるスクリプトがあります。

### 正解の分かる模擬 LT

`eval/corpus/` に、技術用語の多い 3 本の模擬 LT（Cloudflare Workers・Rust の非同期・RAG の評価）の台本とスライドがあります。音声はローカルで動くモデルだけで作るので、誰でも同じ音声を作り直せます。

- 読み上げは [Irodori-TTS](https://github.com/Aratako/Irodori-TTS)（`Aratako/Irodori-TTS-v4.1-Small`）です。台本の `# voice A: …` に書いた声の説明（VoiceDesign）から話者ごとに参照音声を作り、以後の文はその参照音声と説明を条件にして 1 文ずつ合成します。
- 会場の想定の音声には、[Woosh](https://github.com/SonyResearch/Woosh)（Sony AI の効果音生成モデル、Woosh-Flow）で作った空調と客席の気配の環境音・拍手・咳・椅子のきしみを重ねます。

```sh
# Irodori-TTS（macOS は cpu の extra で MPS が使えます。NVIDIA GPU なら cu128）
git clone https://github.com/Aratako/Irodori-TTS.git && (cd Irodori-TTS && uv sync --extra cpu)
# Woosh（重みは GitHub の Releases から。テキストから音を作るのに必要な 3 つだけ）
git clone https://github.com/SonyResearch/Woosh.git && cd Woosh && uv sync --extra cpu
gh release download v1.0.0 --repo SonyResearch/woosh-sfx -p Woosh-Flow.zip -p TextConditionerA.zip -p Woosh-AE.zip
unzip -o Woosh-Flow.zip && unzip -o TextConditionerA.zip && unzip -o Woosh-AE.zip && cd ..   # checkpoints/<名前>/ に展開される

IRODORI_TTS_DIR=$PWD/Irodori-TTS WOOSH_DIR=$PWD/Woosh node eval/corpus/build.ts   # eval/data/ に音声・正解・スライドの PDF を作る（sox・Google Chrome も必要）
node eval/corpus/build.ts --tts say   # モデルを入れずに手早く試すなら macOS の say（会場の音はピンクノイズ）
```

- 英語の用語は、日本語話者が話すようにカタカナの読みで読み上げ、正解の書き起こしにはスライドと同じ綴りを使います（台本では `{Durable Objects|デュラブルオブジェクツ}` と書きます）。
- 「えー」などのフィラーを混ぜて読み上げ、正解からは除きます。フィラーの数の正解が分かります。
- 最後に別の声で質疑応答を入れます。話者の正解（誰がいつ話したか）が分かります。
- 静かな部屋の音声（`<id>.wav`）に加えて、残響・帯域の制限・会場の音を足した会場の想定（`<id>.venue.wav`）を作ります。登壇の終わりと質疑の後には拍手の間を空けます（静かな版では無音）。
- 台本の読みをそのまま入れた「理想の辞書」（`<id>.oracle.dict.json`）も作ります。スライドから Claude が作った辞書（`node eval/dictionary.ts` で `<id>.slides.dict.json`）がどこまで迫るかを比べる上限の目安です。
- 合成した音は `eval/data/.cache/` に残すので、台本を直したときは変わった文だけを作り直します。1 文の読み上げの速さが極端なとき（読み飛ばしや繰り返しの疑い）は、seed を変えて作り直します。
- Woosh の公開の重みは CC BY-NC 4.0 です。作った音声は評価のためだけに使い、リポジトリには含めません。

合成音声は人の発話より抑揚や言いよどみが少ないので、数字は「同じ条件どうしの差」を見るためのものです。

### クーポンの範囲で実験する

`eval/stream.ts`・`eval/async.ts`・`scripts/smoke.ts` は、AmiVoice に送る前に音声の長さを台帳（`eval/usage.jsonl`）に記録し、月の合計が 9 時間（`AMIVOICE_BUDGET_HOURS`）を超えるなら実行しません。`--dry-run` で使用量の見積もりだけを出せます。`node eval/budget.ts` で月ごとの使用量を確かめられます。

```sh
# 1. 音声（任意の形式。ffmpeg で変換します）、正解の書き起こし、辞書を用意する
#    辞書は登壇者の画面で作ってから、/api/rooms/<id>/dictionary の JSON を保存するのが手軽です
# 2. ライブ: 全エンジン（多言語 E2E を含む）× 辞書あり/なし を実時間で流す
AMIVOICE_API_KEY=... node eval/stream.ts --audio eval/data/talk.wav --dictionary eval/data/talk.dict.json --matrix
#    発話区間検出の postTime を変えて、字幕の確定の速さと文の切れ方の兼ね合いを測る
AMIVOICE_API_KEY=... node eval/stream.ts --audio eval/data/talk.wav --dictionary eval/data/talk.dict.json --engine=-a-general --post-time 300,550,800,1200
#    E2E エンジンの単語強調の強調度（0〜1、既定 0.5）を変える
AMIVOICE_API_KEY=... node eval/stream.ts --audio eval/data/talk.wav --dictionary eval/data/talk.dict.json --engine=-a2-ja-general --emphasis 0.3,0.5,0.8,1
# 3. 非同期 HTTP API（アーカイブと同じ方式）: バッチ用 E2E とハイブリッド × 辞書あり/なし
AMIVOICE_API_KEY=... node eval/async.ts --audio eval/data/talk.wav --dictionary eval/data/talk.dict.json --matrix
# 4. ライブと非同期をまとめて表にする
node eval/score.ts --reference eval/data/talk.ref.txt --dictionary eval/data/talk.dict.json eval/out/talk.*.jsonl eval/out/talk.*.async.json
# 模擬 LT は、3 本をまとめて条件ごとに集計する（話者の正しさとフィラーの数も正解と比べる）
node eval/summarize.ts --json eval/results/summary.json
```

出力する指標:

| 指標 | 定義 |
|---|---|
| CER | 文字誤り率。NFKC 正規化・英字の小文字化・空白と記号の除去をしてから、編集距離 ÷ 正解の文字数 |
| 辞書語の再現率 | 正解に出てくる辞書語のうち、認識結果にも同じ表記で出てきた割合 |
| 確定まで | 発話終了イベント（E）が届いてから確定結果（A）が届くまでの実時間 |
| 確定の遅れ | 確定結果が届いた時点で送り終えていた音声の位置から、その発話の終了位置を引いた値 |
| 最初の途中結果 | 発話開始イベント（S）から最初の途中結果（U）までの実時間 |

`eval/sample/make-audio.sh` で、手順を試すためのサンプル音声を macOS の読み上げで作れます。

### 正解のない録音で比べる

自分の登壇の録音のように正解の書き起こしがない音声でも、辞書なしと辞書ありの字幕を並べて比べられます。スライドが手元になければ、登壇者が同じ内容を書いた Zenn の記事やテキストから辞書を作れます。

```sh
# Zenn の記事（URL）やテキストファイルから、アプリと同じ処理で辞書を作る（同じ読みの語があれば知らせる）
ANTHROPIC_API_KEY=... node eval/text-dictionary.ts eval/data/talk.zenn.dict.json https://zenn.dev/<user>/articles/<slug>
AMIVOICE_API_KEY=... node eval/stream.ts --audio eval/data/talk.wav --engine=-a-general --dictionary eval/data/talk.zenn.dict.json --baseline
# 辞書の語が字幕に出た回数と、同じ時刻の字幕で違いのある箇所を並べる
node eval/compare.ts eval/data/talk.zenn.dict.json eval/out/talk.a-general.nodict.jsonl eval/out/talk.a-general.zenn.jsonl
```

### 技術用語の辞書を作り直す

アプリに組み込んでいる技術用語の辞書（`src/shared/tech-dictionary.json`）は、Zenn の記事から次の手順で作ります。集めた記事の本文は `.cache/zenn/` に置き、リポジトリには含めません。

```sh
node scripts/tech-dictionary/collect.ts 400                         # 記事数の多いトピック上位 400 個の人気記事を集める（0.5 秒おき）
node scripts/tech-dictionary/candidates.ts                          # 英字を含む語と句を数え、4 本以上の記事に出た語を候補にする
ANTHROPIC_API_KEY=... node scripts/tech-dictionary/curate.ts 6000   # 候補を 100 個ずつ Claude に渡し、技術用語を選んで読みを付けさせる
node scripts/tech-dictionary/build.ts                               # 別の語と同じ読みや、辞書の中で重なる読みを除いて JSON にする
```

## 開発

```sh
npm run typecheck   # Worker・ブラウザ・Node の 3 つの設定で型チェック
npm test            # プロトコル処理の単体テスト
npm run build
```

| パス | 内容 |
|---|---|
| `src/shared/amivoice.ts` | AmiVoice の WebSocket プロトコル（s コマンド、p パケット、イベントの解釈、辞書の組み立て、フィラーと話者の判定） |
| `src/shared/async-request.ts` | 非同期 HTTP API の `d` パラメータと WAV ヘッダ |
| `src/shared/async-result.ts` | 非同期 HTTP API の結果の解釈と、振り返りレポートの集計 |
| `src/worker/room.ts` | 勉強会ごとの Durable Object（AmiVoice への中継、字幕の配信と保存、録音、終了後のジョブ） |
| `src/worker/recording.ts` | R2 へのマルチパートアップロード（配信中に DO が再起動しても、送ったパートまでは回収できる） |
| `src/worker/async-api.ts` | 非同期 HTTP API のクライアント（録音をストリームのまま送る） |
| `src/worker/usage.ts` | 月ごとの使用量を数え、上限を超える配信やジョブを止める Durable Object |
| `src/worker/terms.ts` | スライドからの用語抽出と、書き起こしからの辞書の提案（Claude の構造化出力） |
| `src/worker/summary.ts` | 配信中の「ここまでのまとめ」を Claude に作らせる（前回のまとめを渡して書き足させる） |
| `src/client/summary.ts` | まとめと図の描画（前の位置から節を動かし、矢印が節の裏を通らないように隙間を通す） |
| `src/shared/diagram-layout.ts` | 図の節を段に分けて並べる（層状のグラフ描画） |
| `src/shared/tech-dictionary.ts` | Zenn の記事から作った技術用語の辞書を、ルームの辞書に重ねる（表記や読みが重なる語はルームの辞書を優先） |
| `scripts/tech-dictionary/` | 技術用語の辞書を作るスクリプト（記事の収集、候補の数え上げ、Claude による選別、組み立て） |
| `src/client/` | 登壇者・参加者・振り返り・トップの各画面 |
| `public/pcm-worklet.js` | 音声を 16kHz PCM にする AudioWorklet |
| `scripts/mock-amivoice.ts` | AmiVoice のモックサーバ |
| `eval/` | 精度と遅延の評価（`corpus/` は模擬 LT、`budget.ts` はクーポンの台帳） |

## 制約

- `profileWords` の表記にはスペースを入れられません。スペースは区切り文字として使われるためです。スペースを含む表記（例: `Durable Objects`）は `_` に置き換えて登録します。`_` は認識結果で半角スペースとして返る仕様です。表記に `|` と `:` は使えないので、これらを含む語は登録しません。
- 辞書は認識を始めるときの s コマンドで渡します。配信中に辞書やエンジン、話者の色分けを変えると、数秒かけてセッションを張り直します。
- 話者のラベルは AmiVoice のセッションごとに独立です。配信中にセッションを張り直すと、ライブ字幕の話者の番号が振り直されることがあります。アーカイブは録音全体を 1 回で認識するので、番号は通しでそろいます。
- 途中結果（U）には信頼度が付かないため、点線は確定した字幕にだけ付きます。
- 感情解析の結果は、区間ごとに `starttime`・`endtime` と 20 個のパラメータ（`energy`・`stress`・`concentration`・`hesitation` など）の数値が並ぶ形で返ります。日本語名と値の範囲（例: `energy` は 0〜100、`atmosphere` は -100〜100）は、パラメータ一覧 API（`result-parameters.json`。認識と同じ `Authorization: Bearer` が必要）から引きます。振り返りのグラフは、この範囲で縦軸を描きます。
- End to End エンジンはフィラーを常に取り除くため、フィラーの数は振り返り用のハイブリッドエンジンの結果から数えます。

## ライセンス

[MIT](LICENSE)

評価に使う Irodori-TTS と Woosh のコードとモデルの重みは、このリポジトリに含みません。
使うときは、それぞれのリポジトリのライセンスに従ってください（Woosh の重みは非商用に限られます）。
模擬 LT の音声（`eval/data/`）も、リポジトリには入れていません。
