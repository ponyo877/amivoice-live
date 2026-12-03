// アプリの画面を収録する。登壇者の PC、参加者の PC、参加者のスマホを同時に録る。
//
// 事前に（別々のターミナルで）:
//   MOCK_REPLAY=eval/out/rag.a-general.slides.jsonl \
//   MOCK_REPLAY_ASYNC=eval/out/rag.a-general.slides.spk.async.json,eval/out/rag.a-general.slides.filler.async.json npm run mock
//   CLOUDFLARE_ENV=mock npx vite dev
// 実行:
//   node video/record/take.mjs --take take1 [--present]
//
// 字幕は AmiVoice API の本物の応答を記録したものを、模擬サーバが音声の長さに合わせて返し直す。
// 辞書の抽出と「ここまでのまとめ」は本物の Claude が作る。
import { writeFileSync, mkdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { parseArgs } from "node:util";
import { launch, sleep } from "./cdp.mjs";

const { values } = parseArgs({
  options: {
    take: { type: "string", default: "take1" },
    base: { type: "string", default: "http://localhost:5173" },
    present: { type: "boolean", default: false },
    audio: { type: "string", default: "eval/data/rag.wav" },
    pdf: { type: "string", default: "eval/data/rag.slides.pdf" },
    title: { type: "string", default: "RAG 勉強会" },
    seconds: { type: "string", default: "204" },
    dict: { type: "string", default: "" },
  },
});
const base = values.base;
const out = resolve(`video/assets/rec/${values.take}`);
mkdirSync(out, { recursive: true });
const audio = resolve(values.audio);
const pdf = resolve(values.pdf);
const audioSeconds = Number(values.seconds);

const t0 = Date.now();
const marks = [];
const mark = (name, extra = {}) => {
  const m = { name, ms: Date.now() - t0, ...extra };
  marks.push(m);
  console.log(`[${(m.ms / 1000).toFixed(1)}s] ${name}`);
  writeFileSync(`${out}/marks.json`, JSON.stringify(marks, null, 1));
};

// ---- ルーム ----
const created = await (
  await fetch(`${base}/api/rooms`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ title: values.title, passphrase: "" }) })
).json();
if (!created.roomId) throw new Error(`ルームを作れませんでした: ${JSON.stringify(created)}`);
const { roomId, token } = created;
const speakerUrl = `${base}/speaker.html#room=${roomId}&token=${token}`;
const viewerUrl = `${base}/view.html?room=${roomId}`;
writeFileSync(`${out}/room.json`, JSON.stringify({ roomId, speakerUrl, viewerUrl }, null, 1));
mark("room", { roomId });
if (values.dict) {
  // 辞書のタブを録らない収録（プレゼン表示）でも、字幕の下線が出るように辞書を先に入れておく
  const { terms } = JSON.parse(readFileSync(resolve(values.dict), "utf8"));
  const r = await fetch(`${base}/api/rooms/${roomId}/dictionary`, {
    method: "PUT", headers: { "content-type": "application/json", authorization: `Bearer ${token}` }, body: JSON.stringify({ terms }),
  });
  mark("dict", { status: r.status, count: (await r.json()).terms?.length });
}

const pages = [];
try {
  // ---- 登壇者の PC ----
  const spkSize = values.present ? { width: 1920, height: 1080 } : { width: 1600, height: 900 };
  const spk = await launch({ name: "speaker", ...spkSize, scale: values.present ? 1 : 1.5 });
  pages.push(spk);
  await spk.goto(speakerUrl);
  await spk.waitFor("document.querySelector('#toggle') && document.querySelector('#tab-dict')");
  await sleep(1500);
  await spk.injectCursor();
  await spk.startRecording(`${out}/speaker`);
  mark("speaker-rec");
  await sleep(2000);

  if (!values.present) {
    // 辞書のタブで PDF を渡し、Claude が抜き出した語と読みを保存する
    await spk.click("#tab-dict");
    mark("tab-dict");
    await sleep(1500);
    await spk.setFile("#pdf", pdf);
    mark("pdf");
    await sleep(1200);
    await spk.click("#extract");
    mark("extract");
    await spk.waitFor("document.querySelectorAll('#terms-body tr').length >= 5", 240_000);
    mark("terms", { count: await spk.eval("document.querySelectorAll('#terms-body tr').length") });
    await sleep(2500);
    await spk.eval(`document.querySelector('#terms-body')?.closest('.table-wrap, .card, section')?.scrollBy({ top: 260, behavior: 'smooth' })`).catch(() => {});
    await sleep(2200);
    await spk.click("#save-dict");
    mark("save-dict");
    await sleep(2000);
    await spk.click("#tab-live");
    mark("tab-live");
    await sleep(1200);
  }

  // 音声ファイルを実時間で流す設定にする（録画には映らない設定の操作）
  await spk.eval(`(() => {
    const s = document.querySelector('#source'); s.value = 'file'; s.dispatchEvent(new Event('change', { bubbles: true }));
    for (const [id, v] of [['use-summary', true], ['use-tech', false], ['diarization', false], ['archive', true], ['use-dictionary', true]]) {
      const e = document.getElementById(id); if (e && e.checked !== v) { e.checked = v; e.dispatchEvent(new Event('change', { bubbles: true })); }
    }
  })()`);
  await spk.setFile("#audio-file", audio);
  await sleep(500);

  // ---- 参加者の PC とスマホ ----
  const pc = await launch({ name: "viewer-pc", width: 1600, height: 900, scale: 1.5 });
  pages.push(pc);
  await pc.goto(viewerUrl);
  await pc.waitFor("document.querySelector('#stage')");
  await pc.startRecording(`${out}/viewer-pc`);
  const phone = await launch({ name: "phone", width: 390, height: 844, scale: 2, mobile: true });
  pages.push(phone);
  await phone.goto(viewerUrl);
  await phone.waitFor("document.querySelector('#stage')");
  await phone.injectCursor();
  await phone.startRecording(`${out}/phone`);
  mark("viewers-rec");
  await sleep(2500);

  // ---- 配信 ----
  await spk.click("#toggle");
  mark("start");
  if (values.present) {
    await sleep(1500);
    await spk.eval("window.__cursor && window.__cursor.hide()");
    await spk.key("f");
    mark("present");
  }

  // スマホは途中でまとめのタブを開き、しばらくして字幕に戻る
  const end = Date.now() + (audioSeconds + 6) * 1000;
  let phoneSwitched = false;
  let lastSummary = "";
  while (Date.now() < end) {
    await sleep(1000);
    const s = await pc.eval("document.querySelector('#summary')?.innerText?.length ?? 0").catch(() => 0);
    if (String(s) !== lastSummary) {
      if (lastSummary !== "") mark("summary-update", { chars: s });
      lastSummary = String(s);
    }
    const elapsed = (Date.now() - (t0 + marks.find((m) => m.name === "start").ms)) / 1000;
    if (!phoneSwitched && elapsed > 120) {
      phoneSwitched = true;
      await phone.click("#pane-summary");
      mark("phone-summary");
      await sleep(12_000);
      await phone.click("#pane-captions");
      mark("phone-captions");
    }
  }
  const stopped = await spk.eval("document.querySelector('#toggle-text')?.textContent");
  if (stopped && !stopped.includes("始める")) {
    if (values.present) await spk.key("Escape", "Escape");
    await spk.click("#toggle");
  }
  mark("stop");
  await sleep(15_000); // 最後のまとめ
  mark("final-summary-wait");
  await pc.stopRecording();
  await phone.stopRecording();
  await spk.stopRecording();

  // ---- 振り返り ----
  if (!values.present) {
    const deadline = Date.now() + 240_000;
    let talk;
    while (Date.now() < deadline) {
      const talks = await (await fetch(`${base}/api/rooms/${roomId}/talks`, { headers: { authorization: `Bearer ${token}` } })).json().catch(() => null);
      talk = (talks?.talks ?? talks ?? []).at?.(-1);
      if (talk?.reportReady) break;
      await sleep(3000);
    }
    mark("report-ready", { talk: talk?.id, status: talk?.status });
    await spk.goto(`${base}/report.html#room=${roomId}&talk=${talk.id}`);
    await spk.waitFor("document.body.innerText.length > 200");
    await sleep(2500);
    await spk.keepAlive();
    await spk.startRecording(`${out}/report`);
    mark("report-rec");
    await sleep(3000);
    // ゆっくり下まで送る
    await spk.eval(`new Promise((done) => { const H = document.documentElement.scrollHeight - innerHeight; const t0 = performance.now(), ms = 26000;
      const step = (now) => { const t = Math.min(1, (now - t0) / ms); const k = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
        scrollTo(0, H * k); if (t < 1) requestAnimationFrame(step); else done(); }; requestAnimationFrame(step); })`);
    await sleep(3000);
    await spk.stopRecording();
    mark("report-done");
  }
} finally {
  for (const p of pages) p.close();
}
console.log(`収録しました: ${out}`);
