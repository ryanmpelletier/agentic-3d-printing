// node shot.js <url> <out.png> <w> <h> [js]  — screenshot with WebGL (SwiftShader)
const { chromium } = require("/eval/.shot/node_modules/playwright");
(async () => {
  const [url, out, w, h, js] = process.argv.slice(2);
  const b = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1 });
  p.on("pageerror", e => console.error("pageerror:", e.message));
  p.on("console", m => { if (m.type() === "error") console.error("console:", m.text()); });
  await p.goto(url, { waitUntil: "networkidle" });
  await p.waitForTimeout(2500);
  if (js) { await p.evaluate(js); await p.waitForTimeout(2500); }
  await p.screenshot({ path: out });
  await b.close();
})();
