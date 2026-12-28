import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "../..");
const SCENE_URL_PATH = "/scripts/promo-video/scene.html";
const SOUNDTRACK_PATH = path.join(__dirname, "soundtrack.wav");
const KEYFRAMES_DIR = path.join(__dirname, "keyframes");
const OUT_MP4 = path.join(REPO_ROOT, "docs/video-assets/zhaopianfenfen-launch-promo.mp4");

const WIDTH = 1920;
const HEIGHT = 1080;
const FPS = 60;
const DURATION = 22.0;
const TOTAL_FRAMES = Math.round(DURATION * FPS);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".json": "application/json",
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const reqPath = decodeURIComponent((req.url || "/").split("?")[0]);
      const fullPath = path.resolve(rootDir, "." + reqPath);
      if (!fullPath.startsWith(rootDir) || !fs.existsSync(fullPath)) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(fullPath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(fullPath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

const mode = process.argv.includes("--render") ? "render" : "keyframes";

const { server, port } = await startStaticServer(REPO_ROOT);
let browser;

try {
  const chromePath = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  browser = await chromium.launch({
    headless: true,
    executablePath: fs.existsSync(chromePath) ? chromePath : undefined,
    args: [
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-webgl",
      "--enable-unsafe-swiftshader",
      "--ignore-gpu-blocklist",
      "--disable-dev-shm-usage",
    ],
  });

  const context = await browser.newContext({
    viewport: { width: WIDTH, height: HEIGHT },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();

  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(msg.text());
  });

  await page.goto(`http://127.0.0.1:${port}${SCENE_URL_PATH}`, { waitUntil: "networkidle" });

  // Ensure every image and font is completely decoded
  const assetStatus = await page.evaluate(async () => {
    await document.fonts.ready;
    const imgs = Array.from(document.querySelectorAll("img"));
    await Promise.all(
      imgs.map((img) =>
        img.complete && img.naturalWidth > 0
          ? Promise.resolve()
          : new Promise((res) => {
              img.addEventListener("load", res, { once: true });
              img.addEventListener("error", res, { once: true });
            })
      )
    );
    const broken = imgs.filter((i) => i.naturalWidth === 0).map((i) => i.getAttribute("src"));
    return {
      totalImages: imgs.length,
      broken,
      webglActive: getComputedStyle(document.getElementById("bg-gl")).display !== "none",
    };
  });

  console.log("Asset check:", JSON.stringify(assetStatus));
  if (errors.length) {
    console.warn("Page errors:", errors);
  }
  if (assetStatus.broken.length > 0) {
    throw new Error(`Broken images: ${assetStatus.broken.join(", ")}`);
  }

  if (mode === "keyframes") {
    fs.mkdirSync(KEYFRAMES_DIR, { recursive: true });
    const times = [2.1, 4.9, 7.5, 10.6, 13.8, 17.2, 20.4];
    for (let i = 0; i < times.length; i++) {
      const t = times[i];
      await page.evaluate((time) => window.renderAt(time), t);
      await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
      const outFile = path.join(KEYFRAMES_DIR, `kf-${i + 1}-${t.toFixed(1)}s.png`);
      await page.screenshot({ path: outFile, type: "png" });
      console.log(`Saved ${outFile}`);
    }
  } else {
    if (!fs.existsSync(SOUNDTRACK_PATH)) {
      throw new Error(`Missing soundtrack at ${SOUNDTRACK_PATH}. Run generate-audio.py first.`);
    }
    fs.mkdirSync(path.dirname(OUT_MP4), { recursive: true });

    const ffArgs = [
      "-y",
      "-framerate", String(FPS),
      "-f", "image2pipe",
      "-vcodec", "mjpeg",
      "-i", "-",
      "-i", SOUNDTRACK_PATH,
      "-c:v", "libx264",
      "-preset", "medium",
      "-crf", "17",
      "-pix_fmt", "yuv420p",
      "-c:a", "aac",
      "-b:a", "192k",
      "-movflags", "+faststart",
      "-shortest",
      OUT_MP4,
    ];
    console.log("Spawning ffmpeg:", ffArgs.join(" "));
    const ff = spawn("ffmpeg", ffArgs, { stdio: ["pipe", "inherit", "inherit"] });

    let ffDone = false;
    const ffPromise = new Promise((resolve, reject) => {
      ff.on("error", reject);
      ff.on("close", (code) => {
        ffDone = true;
        code === 0 ? resolve() : reject(new Error(`ffmpeg exited with code ${code}`));
      });
    });

    const tStart = Date.now();
    for (let frame = 0; frame < TOTAL_FRAMES; frame++) {
      const t = frame / FPS;
      await page.evaluate((time) => window.renderAt(time), t);
      const buf = await page.screenshot({ type: "jpeg", quality: 96 });
      if (!ffDone) {
        const ok = ff.stdin.write(buf);
        if (!ok) {
          await new Promise((r) => ff.stdin.once("drain", r));
        }
      }
      if ((frame + 1) % 120 === 0 || frame === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - tStart) / 1000).toFixed(1);
        const pct = (((frame + 1) / TOTAL_FRAMES) * 100).toFixed(0);
        console.log(`Rendered ${frame + 1}/${TOTAL_FRAMES} frames (${pct}%) in ${elapsed}s`);
      }
    }
    ff.stdin.end();
    await ffPromise;
    console.log(`Final MP4 ready: ${OUT_MP4}`);
  }
} finally {
  if (browser) await browser.close();
  server.close();
}
