import asyncio, sys, subprocess, time, os
from playwright.async_api import async_playwright
mode = sys.argv[1]
async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", sys.argv[5] if len(sys.argv)>5 else "8765", "-d", "/home/claude/video3d"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            pg = await b.new_page(viewport={"width": 1920, "height": 1080})
            pg.on("console", lambda m: print("console:", m.text) if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: print("pageerror:", e))
            await pg.goto("http://localhost:{}/index.html".format(sys.argv[5] if len(sys.argv)>5 else "8765"))
            await pg.wait_for_function("window.READY === true", timeout=180000)
            if mode == "stills":
                dbg = os.environ.get("DEBUG_CAM")
                if dbg: await pg.evaluate(f"window.DEBUG_CAM = {dbg}")
                for f in [int(x) for x in sys.argv[2:]]:
                    t0 = time.time(); await pg.evaluate(f"window.renderFrame({f})")
                    await pg.screenshot(path=f"out/still-{f:04d}.jpg", type="jpeg", quality=92)
                    print("frame", f, round(time.time() - t0, 2), "s")
            else:
                start, end, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
                tmp = outp.replace(".mp4", ".part.mp4")
                ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", "30", "-c:v", "mjpeg", "-i", "-",
                                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30", tmp], stdin=subprocess.PIPE)
                t0 = time.time()
                for f in range(start, end):
                    await pg.evaluate(f"window.renderFrame({f})")
                    ff.stdin.write(await pg.screenshot(type="jpeg", quality=92))
                    if f % 30 == 0: print("frame", f, round(time.time() - t0, 1), "s", flush=True)
                ff.stdin.close(); rc = ff.wait()
                if rc == 0: os.replace(tmp, outp)
                print("done", rc, round(time.time() - t0, 1))
            await b.close()
    finally:
        srv.terminate()
asyncio.run(main())
