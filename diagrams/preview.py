"""Render diagrams the way the blog draws them, as PNGs, to check by eye.

Each SVG is put on a page of its own with the site's real stylesheet and
fonts, in the light scheme and the dark one, and screenshotted with headless
Chromium. Nothing here is published; it exists because a hand-written SVG is
easy to get subtly wrong (a label wider than its box, two labels touching)
and the only reliable check is to look at it.

    python3 diagrams/preview.py OUT_DIR [diagrams/domain-model-vs-erd/*.svg]

With no SVGs named, it renders every SVG under diagrams/. Set CHROME to the
browser to use; otherwise it looks for Playwright's headless shell under
~/.cache/ms-playwright.
"""
import os, pathlib, subprocess, sys, tempfile

root = pathlib.Path(__file__).resolve().parent.parent
fonts = (root / "static/assets/fonts").as_uri() + "/"
css = (root / "styles/site.css").read_text().replace("/assets/fonts/", fonts)


def chrome():
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    found = sorted(pathlib.Path.home().glob(
        ".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))
    if not found:
        sys.exit("No headless Chromium found. Set CHROME to a Chrome or Chromium binary.")
    return str(found[-1])


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    svgs = [pathlib.Path(p) for p in sys.argv[2:]] or sorted((root / "diagrams").rglob("*.svg"))
    browser = chrome()
    with tempfile.TemporaryDirectory() as tmp:
        for svg in svgs:
            for theme in ("light", "dark"):
                page = pathlib.Path(tmp) / "page.html"
                page.write_text(
                    f'<!DOCTYPE html><html lang="en" data-theme="{theme}"><head><meta charset="utf-8">'
                    f'<style>{css}</style></head><body><div class="page"><article>'
                    f'<figure class="fig"><div class="scroll">{svg.read_text()}</div></figure>'
                    f'</article></div></body></html>')
                png = out / f"{svg.stem}-{theme}.png"
                subprocess.run([browser, "--no-sandbox", "--hide-scrollbars", "--window-size=820,460",
                                f"--screenshot={png}", page.as_uri()], capture_output=True, timeout=60)
                print(png)


if __name__ == "__main__":
    main()
