// Capture a phone-screen animation frame by frame from the stage page.
//
// The stage is HTML at device resolution (1080x2400) driven by one function, setT(seconds), so a
// frame is a pure function of the time. That is what makes a build reproducible: the same episode
// produces the same pixels on the runner as it does here, and a caption or a keypad press cannot
// land a frame late because nothing is timed by wall clock.
//
// Usage: node capture.js <stage.html> <timeline.json> <outDir> [fps] [scale]
const fs = require("fs");
const path = require("path");
const puppeteer = require(process.env.PUPPETEER_CORE || "puppeteer-core");

const [, , htmlPath, timelinePath, outDir, fpsArg, scaleArg, startArg, countArg] = process.argv;
const fps = Number(fpsArg || 30);
const scale = Number(scaleArg || 1);
const tl = JSON.parse(fs.readFileSync(timelinePath, "utf8"));
const total = tl.total;

(async () => {
  const browser = await puppeteer.launch({
    executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
    headless: "new",
    args: ["--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
           "--disable-dev-shm-usage"],
    defaultViewport: { width: 1080, height: 2400, deviceScaleFactor: scale },
  });
  const page = await browser.newPage();
  await page.goto("file://" + path.resolve(htmlPath), { waitUntil: "load" });
  await page.evaluate((t) => window.setTimeline && window.setTimeline(t), tl);
  fs.mkdirSync(outDir, { recursive: true });
  const n = Math.round(total * fps);
  const start = Number(startArg || 0);
  const count = countArg ? Number(countArg) : n - start;
  for (let i = start; i < Math.min(n, start + count); i++) {
    const t = i / fps;
    await page.evaluate((tt) => window.setT(tt), t);
    await page.screenshot({ path: path.join(outDir, "f" + String(i).padStart(5, "0") + ".png") });
  }
  await browser.close();
  console.log(JSON.stringify({ frames: n, captured: Math.min(n, start + count) - start, fps, total }));
})().catch((e) => { console.error(e); process.exit(1); });
