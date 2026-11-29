"""Render slides/deck.html to a 12-page 16:9 PDF with the deck's own print CSS.

Playwright must use the system Chrome: the bundled Chromium build is missing on
this machine. Waits for fonts and the reveal classes so no slide prints blank.

    ./.venv/bin/python slides/mkpdf.py
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DECK = ROOT / "slides" / "deck.html"
OUT = ROOT / "slides" / "MEDINE_deck.pdf"

with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", args=["--no-sandbox", "--disable-gpu"])
    pg = br.new_page(viewport={"width": 1280, "height": 720})
    pg.goto(DECK.as_uri(), wait_until="load", timeout=90_000)
    # force every slide visible and stop the deck's JS from re-hiding them
    pg.evaluate("""() => {
        document.querySelectorAll('.slide').forEach(s => {
            s.classList.add('active');
            s.style.display = 'flex';
            s.style.position = 'relative';
            s.style.inset = 'auto';
        });
        const deck = document.querySelector('.deck');
        if (deck) { deck.style.height = 'auto'; deck.style.overflow = 'visible'; }
    }""")
    pg.wait_for_timeout(1_800)
    pg.emulate_media(media="print")
    pg.wait_for_timeout(800)
    pg.pdf(path=str(OUT), width="1280px", height="720px",
           print_background=True, prefer_css_page_size=False,
           margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
    br.close()

print(f"wrote {OUT}  ({OUT.stat().st_size / 1e6:.2f} MB)")