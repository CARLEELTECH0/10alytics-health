"""Record the MEDINE demo: one continuous screen take with a visible cursor.

Audio-first design: ``gen_narration.py`` fixes each scene's narration length, and
this recorder holds each scene on screen for exactly that long while logging the
real start time. ``assemble.py`` then lays the narration onto those timestamps,
so picture and voice cannot drift apart.

    ./.venv/bin/python video/record.py

Writes video/rec.webm and video/timeline.json.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
VID = ROOT / "video"
OUT = VID / "rec"
PORT = 8501
URL = f"http://localhost:{PORT}"
DECK = (ROOT / "slides" / "deck.html").as_uri()

# Optional breathing room after the narration of each scene ends.
PAD_MS = 420

HEADERS = {
    "Live board": "Tonight, three things are wasted that do not have to be",
    "Capacity & shock": "Capacity and the pandemic shock",
    "Supply & procurement": "Supply availability, procurement and dispatch",
    "Waste & environment": "Avoidable waste and environmental impact",
    "Budget simulator": "Budget simulator: where the next dollar does the most",
    "Method & sources": "Method and sources",
}

CURSOR_JS = """
(() => {
  if (window.__pwCursor) return;
  window.__pwCursor = true;
  const dot = document.createElement('div');
  Object.assign(dot.style, {
    position: 'fixed', left: '960px', top: '540px', width: '20px', height: '20px',
    marginLeft: '-10px', marginTop: '-10px', borderRadius: '50%',
    background: 'rgba(55,224,200,0.9)', boxShadow: '0 0 0 4px rgba(55,224,200,0.22), 0 0 18px rgba(55,224,200,0.55)',
    zIndex: '2147483647', pointerEvents: 'none', transition: 'width .1s ease, height .1s ease, background .1s',
  });
  const ring = document.createElement('div');
  Object.assign(ring.style, {
    position: 'fixed', left: '960px', top: '540px', width: '6px', height: '6px',
    marginLeft: '-3px', marginTop: '-3px', borderRadius: '50%',
    border: '2px solid rgba(55,224,200,0.85)', opacity: '0', zIndex: '2147483646',
    pointerEvents: 'none',
  });
  const mount = () => { document.body.appendChild(dot); document.body.appendChild(ring); };
  if (document.body) mount(); else document.addEventListener('DOMContentLoaded', mount);
  document.addEventListener('mousemove', (e) => {
    dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px';
  }, {passive: true});
  document.addEventListener('mousedown', () => {
    dot.style.width = '13px'; dot.style.height = '13px';
    ring.style.left = dot.style.left; ring.style.top = dot.style.top;
    ring.style.width = '6px'; ring.style.height = '6px'; ring.style.opacity = '0.9';
    requestAnimationFrame(() => {
      ring.style.transition = 'width .45s ease, height .45s ease, opacity .45s ease';
      ring.style.width = '54px'; ring.style.height = '54px';
      ring.style.marginLeft = '-27px'; ring.style.marginTop = '-27px';
      ring.style.opacity = '0';
    });
  });
  document.addEventListener('mouseup', () => { dot.style.width = '20px'; dot.style.height = '20px'; });
})();
"""


def port_open(host: str, port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) == 0


def start_streamlit() -> subprocess.Popen | None:
    if port_open("127.0.0.1", PORT):
        print(f"streamlit already listening on {PORT}")
        return None
    py = str(ROOT / ".venv" / "bin" / "python")
    env = {**os.environ, "STREAMLIT_SERVER_HEADLESS": "true",
           "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false"}
    log = open(VID / "streamlit.log", "w")
    proc = subprocess.Popen(
        [py, "-m", "streamlit", "run", str(ROOT / "src" / "app.py"),
         "--server.port", str(PORT), "--server.headless", "true",
         "--server.fileWatcherType", "none"],
        cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT,
        preexec_fn=os.setsid,
    )
    for _ in range(120):
        if port_open("127.0.0.1", PORT):
            print("streamlit up")
            return proc
        time.sleep(0.5)
    raise RuntimeError("streamlit did not start; see video/streamlit.log")


class Clock:
    def __init__(self) -> None:
        self.t0 = time.monotonic()

    def ms(self) -> int:
        return int(round((time.monotonic() - self.t0) * 1000))


def wait(page, ms: int) -> None:
    page.wait_for_timeout(ms)


def set_slide(page, n: int) -> None:
    page.evaluate(
        """(n) => {
            const s = [...document.querySelectorAll('.slide')];
            s.forEach((el, k) => el.classList.toggle('active', k === n));
            const bar = document.getElementById('bar');
            if (bar) bar.style.width = ((n + 1) / s.length * 100) + '%';
        }""",
        n,
    )


def reset_scroll(page) -> None:
    page.evaluate(
        """() => {
            window.scrollTo(0, 0);
            document.querySelectorAll(
                '[data-testid="stAppViewContainer"], [data-testid="stMain"], section.main'
            ).forEach(e => { e.scrollTop = 0; });
        }"""
    )


def goto_page(page, name: str) -> None:
    nav = page.locator('[data-testid="stSidebar"]')
    nav.get_by_text(name, exact=True).first.click()
    page.get_by_text(HEADERS[name], exact=True).first.wait_for(
        state="visible", timeout=30_000)
    wait(page, 450)
    reset_scroll(page)
    # let Plotly finish painting before the scene clock starts
    try:
        if page.locator(".js-plotly-plot").count():
            page.wait_for_function(
                """() => {
                    const p = [...document.querySelectorAll('.js-plotly-plot')];
                    return p.length > 0 && p.every(e => e.querySelector('.main-svg'));
                }""",
                timeout=12_000,
            )
    except Exception:
        pass
    wait(page, 350)


def goto_tab(page, name: str) -> None:
    """Click a Streamlit tab inside the current page and let it settle."""
    page.get_by_role("tab", name=name).first.click()
    wait(page, 1_100)


def glide(page, x: int, y: int) -> None:
    page.mouse.move(x, y, steps=22)
    wait(page, 260)


def wheel(page, dy: int, steps: int = 8) -> None:
    page.mouse.move(960, 620)
    for _ in range(steps):
        page.mouse.wheel(0, dy // steps)
        wait(page, 55)


def drag_budget(page, from_frac: float, to_frac: float) -> None:
    sl = page.locator('[data-testid="stSlider"]').first
    box = sl.bounding_box()
    if not box:
        return
    y = box["y"] + box["height"] / 2
    x0 = box["x"] + box["width"] * from_frac
    x1 = box["x"] + box["width"] * to_frac
    glide(page, int(x0), int(y))
    page.mouse.down()
    wait(page, 120)
    page.mouse.move(int(x1), int(y), steps=30)
    wait(page, 180)
    page.mouse.up()
    wait(page, 1600)


def act_live(page, budget: int) -> None:
    """Scroll the rescue board so the KPI band and the routed batches both land."""
    a = int(budget * 0.46)
    wait(page, a)
    wheel(page, 620, steps=10)
    wait(page, max(budget - a - 900, 300))


def act_drug(page, budget: int) -> None:
    """Type a real search into the drug lane and let the ranked result paint."""
    goto_tab(page, "Find a medicine")
    wait(page, 700)
    box = page.get_by_placeholder("e.g. insulin, amoxicillin, oxygen")
    box.click()
    box.type("insulin", delay=95)
    page.keyboard.press("Enter")
    wait(page, 2_800)
    wheel(page, 260, steps=6)
    wait(page, max(budget - 5_400, 300))


def act_int(page, budget: int) -> None:
    """Show the order file and the service endpoints - the engine outside the app."""
    goto_tab(page, "Integration")
    wait(page, 900)
    wheel(page, 470, steps=8)
    wait(page, max(budget - 2_300, 300))


def act_exec(page, budget: int) -> None:
    wait(page, int(budget * 0.58))
    wheel(page, 640, steps=10)
    wait(page, budget - int(budget * 0.58) - 800)


def act_supply(page, budget: int) -> None:
    a = int(budget * 0.40)
    b = int(budget * 0.72)
    wait(page, a)
    wheel(page, 1080, steps=12)          # -> procurement priority list
    wait(page, b - a - 800)
    wheel(page, 1500, steps=16)          # -> dispatch board
    wait(page, budget - b - 1000)


def act_budget(page, budget: int) -> None:
    # Drag from a small budget to just under the full gap-closing programme
    # (~USD 40m), so the plan visibly re-optimises without hitting the
    # "unspent" ceiling that would read as a broken control on video.
    drag_budget(page, 0.05, 0.19)
    wheel(page, -420, steps=8)           # back up so the page header is in frame
    wait(page, max(budget - 3200, 400))


ACTIONS = {"app_live": act_live, "app_drug": act_drug, "app_int": act_int,
           "app_exec": act_exec, "app_supply": act_supply, "app_budget": act_budget}


def main() -> None:
    manifest = json.loads((VID / "narration_manifest.json").read_text())
    scenes = manifest["scenes"]
    lead_in = int(manifest.get("lead_in_ms", 800))

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    proc = start_streamlit()
    timeline: list[dict] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                channel="chrome",
                args=["--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                      "--force-device-scale-factor=1"],
            )
            ctx = browser.new_context(
                viewport={"width": 1920, "height": 1080},
                record_video_dir=str(OUT),
                record_video_size={"width": 1920, "height": 1080},
            )
            clock = Clock()
            page = ctx.new_page()
            page.add_init_script(CURSOR_JS)

            # --- open the deck and settle on slide 0 -------------------------
            page.goto(DECK)
            set_slide(page, 0)
            wait(page, lead_in)

            for sc in scenes:
                if sc["surface"] == "slide":
                    if "deck.html" not in page.url:
                        page.goto(DECK)
                    set_slide(page, int(sc["slide"]))
                    wait(page, 260)
                    t0 = clock.ms()
                    # a slow, subtle pointer drift keeps a still frame alive
                    glide(page, 1240, 640)
                    wait(page, max(sc["duration_ms"] - 260, 100))
                    t1 = clock.ms()
                else:
                    if "deck.html" in page.url or "localhost" not in page.url:
                        page.goto(URL)
                        page.get_by_text(HEADERS["Live board"], exact=True).first.wait_for(
                            state="visible", timeout=90_000)
                        wait(page, 800)
                    goto_page(page, sc["page"])
                    if sc.get("tab"):
                        goto_tab(page, sc["tab"])
                    t0 = clock.ms()
                    budget = sc["duration_ms"]
                    ACTIONS.get(sc["id"], lambda p, b: wait(p, b))(page, budget)
                    t1 = clock.ms()

                timeline.append({"id": sc["id"], "start_ms": t0, "end_ms": t1,
                                 "audio": sc["audio"], "duration_ms": sc["duration_ms"]})
                print(f"{sc['id']:14s} {t0/1000:6.2f}s -> {t1/1000:6.2f}s "
                      f"({(t1-t0)/1000:.2f}s vs narration {sc['duration_ms']/1000:.2f}s)")
                wait(page, PAD_MS)

            ctx.close()
            browser.close()
    finally:
        if proc is not None:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            proc.wait(timeout=15)

    webm = sorted(OUT.glob("*.webm"))
    if not webm:
        raise RuntimeError("no webm produced")
    target = VID / "rec.webm"
    shutil.move(str(webm[0]), target)
    (VID / "timeline.json").write_text(json.dumps(timeline, indent=2))
    print(f"\nwrote {target}  ({target.stat().st_size/1e6:.1f} MB)")
    print(f"wrote video/timeline.json  ({len(timeline)} scenes)")


if __name__ == "__main__":
    sys.exit(main())