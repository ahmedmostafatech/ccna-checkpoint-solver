"""Render SVGs to PNG and check text bounds with Playwright Chromium or Chrome."""
import os
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent / "images"

def main():
    candidates = (
        shutil.which("chrome.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    )
    chrome = next((path for path in candidates if path and Path(path).is_file()), None)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True, executable_path=chrome if chrome else None)
        page = browser.new_page(viewport={"width": 1600, "height": 900})
        for svg in sorted(ROOT.glob("*.svg")):
            page.goto(svg.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            issues = page.evaluate("""() => {
                const bounds = document.documentElement.viewBox.baseVal;
                const texts = [...document.querySelectorAll('text')];
                const boxes = texts.map(t => t.getBBox());
                const issues = [];
                texts.forEach((t, i) => {
                    const b = boxes[i];
                    if (b.x < 0 || b.y < 0 || b.x+b.width > bounds.width || b.y+b.height > bounds.height)
                        issues.push('out of bounds: '+t.textContent);
                    for (let j=0; j<i; j++) {
                        const a=boxes[j];
                        const dx=Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x);
                        const dy=Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y);
                        if (dx>2 && dy>2) issues.push('overlapping text: '+t.textContent);
                    }
                });
                return issues;
            }""")
            if issues:
                raise SystemExit(svg.name+": "+"; ".join(issues))
            page.screenshot(path=str(svg.with_suffix(".png")), full_page=True)
            print(svg.name+": text bounds and overlap checks passed")
        browser.close()

if __name__ == "__main__":
    main()
