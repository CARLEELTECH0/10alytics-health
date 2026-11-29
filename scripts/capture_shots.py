"""Reproducible screenshot capture for MEDINE site, deck, and video.

Captures fresh 1440x900 screenshots of:
1. Static facility & network portal (`docs/app.html`) panels into `site/shots/`
2. Live Streamlit app (`src/app.py` on a temporary port) tabs into `site/shots/`

Zero `/tmp/` dependencies; every build script reads from `site/shots/`.

    ./.venv/bin/python scripts/capture_shots.py
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "site" / "shots"
APP_HTML = ROOT / "docs" / "app.html"


def capture_portal(page) -> None:
    url = APP_HTML.as_uri()
    panels = [
        ("facility", "facility_top.png", None),
        ("live", "live.png", None),
        ("pharmacy", "pharmacy.png", None),
        ("pharmacy", "pharmacy_community.png", 'button[data-seg="community"]'),
        ("radar", "radar.png", None),
        ("supply", "supply.png", None),
        ("waste", "waste.png", None),
        ("ml", "ml.png", None),
        ("method", "method.png", None),
    ]
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(url, wait_until="load", timeout=60_000)
    page.wait_for_timeout(500)
    for pid, fname, click_sel in panels:
        page.evaluate(f"go('{pid}', 0)")
        page.wait_for_timeout(350)
        if click_sel:
            page.locator(click_sel).click()
            page.wait_for_timeout(300)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / fname))
        print(f"captured {fname}")


def _wait_http(url: str, timeout_s: float = 25.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError(f"Streamlit did not respond at {url}")


def capture_streamlit(page) -> None:
    port = 8512
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(ROOT / "src" / "app.py"),
            "--server.port", str(port),
            "--server.headless", "true",
            "--server.fileWatcherType", "none",
        ],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        url = f"http://127.0.0.1:{port}"
        _wait_http(url)
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_selector('[data-baseweb="tab"]', timeout=45_000)
        page.wait_for_selector('[data-testid="stMetric"]', timeout=30_000)
        page.wait_for_timeout(1500)

        # Hide Streamlit chrome & sidebar padding slightly for crisp framing
        page.evaluate("""() => {
            const hdr = document.querySelector('header[data-testid="stHeader"]');
            if (hdr) hdr.style.display = 'none';
        }""")
        page.wait_for_timeout(200)

        def click_tab(label_part: str) -> None:
            tabs = page.locator('[data-baseweb="tab"]')
            for i in range(tabs.count()):
                txt = tabs.nth(i).inner_text()
                if label_part in txt:
                    tabs.nth(i).click()
                    page.wait_for_timeout(700)
                    return

        # 1_rescue.png: Live board -> Rescue board
        click_tab("Rescue board")
        page.screenshot(path=str(SHOTS / "1_rescue.png"))
        print("captured 1_rescue.png")

        # 2_beds.png: Live board -> Bed radar
        click_tab("Bed radar")
        page.screenshot(path=str(SHOTS / "2_beds.png"))
        print("captured 2_beds.png")

        # 3_doctors.png: Live board -> Doctor surge
        click_tab("Doctor surge")
        page.screenshot(path=str(SHOTS / "3_doctors.png"))
        print("captured 3_doctors.png")

        # 4_search.png: Live board -> Find a medicine
        click_tab("Find a medicine")
        page.screenshot(path=str(SHOTS / "4_search.png"))
        print("captured 4_search.png")

        # 6_integration_b.png: Live board -> Integration
        click_tab("Integration")
        page.screenshot(path=str(SHOTS / "6_integration_b.png"))
        print("captured 6_integration_b.png")

        # 7_foreign.png: Integration tab scrolled to foreign export demo
        page.evaluate("window.scrollTo(0, 520)")
        page.wait_for_timeout(600)
        page.screenshot(path=str(SHOTS / "7_foreign.png"))
        print("captured 7_foreign.png")

        # Verify all Streamlit shots are non-blank (> 25 KB)
        for fn in ["1_rescue.png", "2_beds.png", "3_doctors.png", "4_search.png", "6_integration_b.png", "7_foreign.png"]:
            sz = (SHOTS / fn).stat().st_size
            assert sz > 25_000, f"Screenshot {fn} looks blank ({sz} bytes)"

        # ml_streamlit.png: ML forecast sidebar page
        radios = page.locator('[data-testid="stSidebar"] label')
        for i in range(radios.count()):
            if "ML forecast" in radios.nth(i).inner_text():
                radios.nth(i).click()
                page.wait_for_timeout(1200)
                break
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        page.screenshot(path=str(SHOTS / "ml_streamlit.png"))
        print("captured ml_streamlit.png")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--no-sandbox", "--disable-gpu"])
        page = browser.new_page()
        capture_portal(page)
        browser.close()
    for fn in ["facility_top.png", "live.png", "pharmacy.png", "pharmacy_community.png",
               "radar.png", "supply.png", "waste.png", "ml.png", "method.png"]:
        sz = (SHOTS / fn).stat().st_size
        assert sz > 25_000, f"Screenshot {fn} looks blank ({sz} bytes)"
    print(f"all screenshots written to {SHOTS}")


if __name__ == "__main__":
    main()
