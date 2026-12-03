// ヘッドレスの Chrome を DevTools Protocol で動かし、画面を連番の画像として録る小さな道具。
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync, appendFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const IPHONE_UA =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1";

/** Chrome を 1 つ起動し、最初のタブにつなぐ。 */
export async function launch({ name, width, height, scale = 2, mobile = false }) {
  const port = 9400 + Math.floor(Math.random() * 400);
  const profile = mkdtempSync(join(tmpdir(), `rec-${name}-`));
  const proc = spawn(
    CHROME,
    [
      "--headless=new",
      "--hide-scrollbars",
      "--autoplay-policy=no-user-gesture-required",
      "--use-fake-ui-for-media-stream",
      "--disable-background-timer-throttling",
      "--disable-renderer-backgrounding",
      "--disable-backgrounding-occluded-windows",
      "--force-color-profile=srgb",
      "--font-render-hinting=none",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${profile}`,
      "--no-first-run",
      `--window-size=${width},${height}`,
      "about:blank",
    ],
    { stdio: "ignore" },
  );
  let target;
  for (let i = 0; i < 60 && !target; i++) {
    await sleep(200);
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      target = list.find((t) => t.type === "page");
    } catch {}
  }
  if (!target) throw new Error(`${name}: Chrome に接続できませんでした`);
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r, { once: true }));
  let seq = 0;
  const pending = new Map();
  const listeners = new Map();
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(`${name}: ${msg.error.message}`));
      else resolve(msg.result);
    } else if (msg.method) {
      for (const fn of listeners.get(msg.method) ?? []) fn(msg.params);
    }
  });
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = ++seq;
      pending.set(id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });
  const on = (method, fn) => listeners.set(method, [...(listeners.get(method) ?? []), fn]);

  await send("Page.enable");
  await send("Runtime.enable");
  await send("DOM.enable");
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: scale, mobile });
  if (mobile) {
    await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
    await send("Emulation.setUserAgentOverride", { userAgent: IPHONE_UA, platform: "iPhone" });
  }

  const page = {
    name,
    width,
    height,
    scale,
    send,
    on,
    async eval(expression) {
      const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
      if (r.exceptionDetails) throw new Error(`${name}: ${r.exceptionDetails.exception?.description ?? r.exceptionDetails.text}`);
      return r.result?.value;
    },
    async goto(url) {
      await send("Page.navigate", { url });
      await page.waitFor("document.readyState === 'complete'");
    },
    async waitFor(expr, timeoutMs = 120_000) {
      const end = Date.now() + timeoutMs;
      while (Date.now() < end) {
        if (await page.eval(`!!(${expr})`).catch(() => false)) return;
        await sleep(200);
      }
      throw new Error(`${name}: 待ちきれませんでした: ${expr}`);
    },
    /** 要素の中心の座標（CSS ピクセル） */
    async center(selector) {
      const r = await page.eval(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return null;
        e.scrollIntoView({ block: "nearest", inline: "nearest" }); const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
      if (!r) throw new Error(`${name}: 見つかりません: ${selector}`);
      return r;
    },
    /** 録画に映る作りもののカーソルを動かしてから、本物のクリックを送る */
    async click(selector, { moveMs = 650 } = {}) {
      const { x, y } = await page.center(selector);
      await page.eval(`window.__cursor && window.__cursor.move(${x}, ${y}, ${moveMs})`);
      await sleep(moveMs + 120);
      await page.eval(`window.__cursor && window.__cursor.press()`);
      if (mobile) {
        await send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x, y }] });
        await sleep(60);
        await send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      } else {
        await send("Input.dispatchMouseEvent", { type: "mouseMoved", x, y });
        await send("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1 });
        await sleep(70);
        await send("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount: 1 });
      }
    },
    async key(key, code = `Key${key.toUpperCase()}`) {
      await send("Input.dispatchKeyEvent", { type: "keyDown", key, code, text: key });
      await send("Input.dispatchKeyEvent", { type: "keyUp", key, code });
    },
    async setFile(selector, path) {
      const { root } = await send("DOM.getDocument", { depth: 0 });
      const { nodeId } = await send("DOM.querySelector", { nodeId: root.nodeId, selector });
      await send("DOM.setFileInputFiles", { nodeId, files: [path] });
      await page.eval(`document.querySelector(${JSON.stringify(selector)}).dispatchEvent(new Event("change", { bubbles: true }))`);
    },
    /** 録画用のカーソル（マウスの矢印、スマホでは指の丸）を差し込む */
    async injectCursor() {
      await page.eval(`(() => {
        if (window.__cursor) return;
        const el = document.createElement("div");
        el.id = "__rec_cursor";
        const touch = ${mobile};
        el.innerHTML = touch
          ? '<div style="width:44px;height:44px;border-radius:50%;background:rgba(255,255,255,.35);border:2px solid rgba(255,255,255,.85);box-shadow:0 2px 10px rgba(0,0,0,.35);transform:translate(-50%,-50%)"></div>'
          : '<svg width="26" height="26" viewBox="0 0 24 24" style="filter:drop-shadow(0 2px 3px rgba(0,0,0,.45))"><path d="M4 2.5 L4 19.5 L8.6 15.4 L11.6 22 L14.4 20.8 L11.5 14.3 L17.5 14.3 Z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg>';
        Object.assign(el.style, { position: "fixed", left: "0", top: "0", zIndex: 2147483647, pointerEvents: "none", opacity: touch ? "0" : "1",
          transform: "translate(" + (innerWidth * 0.72) + "px," + (innerHeight * 0.78) + "px)", transition: "opacity .25s" });
        document.documentElement.appendChild(el);
        let cx = innerWidth * 0.72, cy = innerHeight * 0.78;
        const ease = (t) => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
        window.__cursor = {
          move(x, y, ms) {
            const x0 = cx, y0 = cy, t0 = performance.now();
            if (touch) el.style.opacity = "1";
            const step = (now) => { const t = Math.min(1, (now - t0) / ms), k = ease(t);
              cx = x0 + (x - x0) * k; cy = y0 + (y - y0) * k;
              el.style.transform = "translate(" + cx + "px," + cy + "px)"; if (t < 1) requestAnimationFrame(step); };
            requestAnimationFrame(step);
          },
          press() {
            const r = document.createElement("div");
            Object.assign(r.style, { position: "fixed", left: (cx - 18) + "px", top: (cy - 18) + "px", width: "36px", height: "36px", borderRadius: "50%",
              border: "2px solid rgba(255,210,63,.95)", zIndex: 2147483646, pointerEvents: "none", transition: "transform .45s ease-out, opacity .45s ease-out" });
            document.documentElement.appendChild(r);
            requestAnimationFrame(() => { r.style.transform = "scale(1.9)"; r.style.opacity = "0"; });
            setTimeout(() => r.remove(), 600);
            if (touch) setTimeout(() => (el.style.opacity = "0"), 450);
          },
          hide() { el.style.opacity = "0"; },
        };
      })()`);
    },
    /** 画面の変化を連番の JPEG で録る。frames.jsonl に各コマの時刻を書く。 */
    async startRecording(dir) {
      mkdirSync(dir, { recursive: true });
      const index = join(dir, "frames.jsonl");
      writeFileSync(index, "");
      let n = 0;
      // 録画ごとに別の状態を持つ（同じページで 2 回目の録画を始めても、1 回目の受け手が書き続けないように）
      const rec = { dir, stopped: false };
      page._rec = rec;
      on("Page.screencastFrame", (p) => {
        if (rec.stopped) return;
        const file = `${String(n++).padStart(6, "0")}.jpg`;
        writeFileSync(join(dir, file), Buffer.from(p.data, "base64"));
        appendFileSync(index, JSON.stringify({ file, t: p.metadata.timestamp }) + "\n");
        send("Page.screencastFrameAck", { sessionId: p.sessionId }).catch(() => {});
      });
      await send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: width * scale, maxHeight: height * scale, everyNthFrame: 1 });
      await page.keepAlive();
    },
    /** 動きのない時間にもコマが届くよう、目に見えない 1px の点を動かし続ける（ページを移るたびに呼ぶ） */
    async keepAlive() {
      await page.eval(`(() => { if (window.__tick) return; const d = document.createElement("div");
        Object.assign(d.style, { position: "fixed", right: "0", bottom: "0", width: "1px", height: "1px", zIndex: 2147483647, pointerEvents: "none" });
        document.documentElement.appendChild(d); let k = 0; window.__tick = setInterval(() => { d.style.background = (k++ % 2) ? "rgba(0,0,0,0.004)" : "rgba(0,0,0,0.006)"; }, 33); })()`).catch(() => {});
    },
    async stopRecording() {
      if (!page._rec) return;
      page._rec.stopped = true;
      await send("Page.stopScreencast").catch(() => {});
    },
    close() {
      ws.close();
      proc.kill();
      try {
        rmSync(profile, { recursive: true, force: true });
      } catch {}
    },
  };
  return page;
}
