"""Screenshot every slide of the rendered deck as a 1280x720 PNG.

Usage:  .venv/bin/python -m pipeline.screenshot

Output: out/screenshots/slide-NN.png (zero-padded slide number)

Why: lets Claude (or anyone) visually-QA the rendered output before declaring done.
Closes the "I can't see what I rendered" gap.
"""

import asyncio
from pathlib import Path

from playwright.async_api import async_playwright


PIPELINE_DIR = Path(__file__).resolve().parent
DECK_DIR = PIPELINE_DIR.parent
OUT = DECK_DIR / "out"
SHOTS = OUT / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)


async def main():
    deck_path = OUT / "deck.html"
    if not deck_path.exists():
        raise SystemExit(f"deck not found: {deck_path}. Run render_html first.")

    # Clean old screenshots
    for f in SHOTS.glob("slide-*.png"):
        f.unlink()

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        ctx = await browser.new_context(viewport={"width": 1280, "height": 720},
                                         device_scale_factor=2)
        page = await ctx.new_page()
        await page.goto(f"file://{deck_path.absolute()}")
        await page.wait_for_load_state("networkidle")

        slide_count = await page.evaluate("document.querySelectorAll('.slide').length")
        print(f"Screenshotting {slide_count} slides → {SHOTS}")

        for i in range(slide_count):
            # Use the JS navigation we already have — scrolls to slide i (0-indexed)
            await page.evaluate(f"""
                const slides = document.querySelectorAll('.slide');
                slides[{i}].scrollIntoView({{behavior: 'instant', block: 'start'}});
            """)
            await page.wait_for_timeout(150)  # let fonts settle
            out = SHOTS / f"slide-{i+1:02d}.png"
            await page.screenshot(path=str(out), clip={
                "x": 0, "y": 0, "width": 1280, "height": 720,
            })
            print(f"  → {out.name}")

        await browser.close()

    print()
    print(f"Done. Inspect: ls {SHOTS}")


if __name__ == "__main__":
    asyncio.run(main())
