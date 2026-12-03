// 収録した連番（コマごとに届いた時刻つき）を、30fps の固定フレームレートの動画にする。
//   node video/record/tocfr.mjs video/assets/rec/take1/viewer-pc [--fps 30]
// 画面に変化が無い間はコマが届かないので、次のコマが届くまで前のコマを出し続ける。
import { readFileSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { join } from "node:path";
import { parseArgs } from "node:util";

const { values, positionals } = parseArgs({ allowPositionals: true, options: { fps: { type: "string", default: "30" } } });
const fps = Number(values.fps);
for (const dir of positionals) {
  const frames = readFileSync(join(dir, "frames.jsonl"), "utf8").trim().split("\n").map((l) => JSON.parse(l));
  if (frames.length < 2) continue;
  const lines = [];
  for (let i = 0; i < frames.length; i++) {
    const dur = i + 1 < frames.length ? frames[i + 1].t - frames[i].t : 1 / fps;
    lines.push(`file '${frames[i].file}'`, `duration ${Math.max(dur, 0.001).toFixed(4)}`);
  }
  lines.push(`file '${frames.at(-1).file}'`);
  writeFileSync(join(dir, "concat.txt"), lines.join("\n") + "\n");
  const out = `${dir}.mp4`;
  const r = spawnSync(
    "ffmpeg",
    ["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", join(dir, "concat.txt"), "-vf", `fps=${fps},scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p`,
      "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-tune", "animation", "-movflags", "+faststart", out],
    { stdio: "inherit" },
  );
  const span = frames.at(-1).t - frames[0].t;
  console.log(`${out}: ${frames.length} コマ / ${span.toFixed(1)} 秒（平均 ${(frames.length / span).toFixed(1)} fps）${r.status === 0 ? "" : " 失敗"}`);
}
