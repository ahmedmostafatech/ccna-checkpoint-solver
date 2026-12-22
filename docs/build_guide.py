"""Build and validate the printable getting-started guide."""

from base64 import b64encode
from html import escape
import os
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT / "images"
OUT = ROOT / "GUIDE.pdf"


def image(name: str, alt: str, extra: str = "") -> str:
    path = IMAGES / name
    if not path.is_file():
        raise FileNotFoundError(f"Guide image is missing: {path}")
    encoded = b64encode(path.read_bytes()).decode("ascii")
    return (f'<img class="{extra}" src="data:image/png;base64,{encoded}" '
            f'alt="{escape(alt)}">')


def code(value: str) -> str:
    return f'<pre class="code">{escape(value)}</pre>'


def page(number: int, title: str, body: str, cover: bool = False) -> str:
    class_name = "page cover" if cover else "page"
    return f'''<section class="{class_name}">
<main class="content">{body}</main>
<footer><span>CCNA Checkpoint Solver · Getting Started</span><span>{number:02d}</span></footer>
</section>'''


CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; color: #182438; font-family: "Segoe UI", Arial, sans-serif; }
body { background: #e6ebf2; }
.page { position: relative; width: 210mm; height: 297mm; padding: 14mm 15mm 17mm;
        overflow: hidden; background: #fbfcfe; page-break-after: always; }
.page:last-child { page-break-after: auto; }
.content { height: 100%; overflow: hidden; }
.cover { color: #eef5ff; background: linear-gradient(145deg,#071426 0%,#102944 58%,#087c78 100%); }
footer { position: absolute; left: 15mm; right: 15mm; bottom: 7mm; display: flex;
         justify-content: space-between; border-top: 1px solid #d9e1ec; padding-top: 3mm;
         color: #718096; font-size: 8.5pt; }
.cover footer { color: #b9ccdf; border-color: #385879; }
.eyebrow { color: #087e79; text-transform: uppercase; letter-spacing: .13em;
           font-size: 9pt; font-weight: 700; margin: 0 0 3mm; }
.cover .eyebrow { color: #56dfcf; }
h1 { font-size: 30pt; line-height: 1.05; letter-spacing: -.04em; margin: 2mm 0 4mm; }
h2 { color: #087e79; font-size: 21pt; line-height: 1.13; margin: 0 0 4mm; }
h3 { color: #182438; font-size: 12pt; margin: 3mm 0 1.5mm; }
p, li { font-size: 10.1pt; line-height: 1.42; margin: 1.5mm 0; }
ul, ol { padding-left: 6mm; margin: 1.5mm 0 3mm; }
.lead { font-size: 13pt; line-height: 1.42; color: #dbe8f5; max-width: 175mm; }
.small { color: #607187; font-size: 8.7pt; }
.pills { display: flex; gap: 2mm; flex-wrap: wrap; margin: 4mm 0 5mm; }
.pill { border: 1px solid #45728e; border-radius: 10mm; padding: 1.5mm 3mm; color: #d5edf4; font-size: 8.6pt; }
.hero { width: 100%; height: auto; display: block; border-radius: 3mm; border: 1px solid #30445f; }
.figure { width: 100%; height: auto; display: block; border-radius: 2mm; border: 1px solid #d6e0eb; margin: 3mm 0; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 3mm; }
.card { border: 1px solid #d5dfeb; border-radius: 2.5mm; background: #fff; padding: 3mm; }
.card p { font-size: 9.5pt; }
.card strong { color: #087e79; }
.code { background: #0b1422; color: #dceaff; border-radius: 2mm; padding: 3mm 3.5mm;
        margin: 2mm 0 3mm; font: 8.5pt/1.5 Consolas, "Courier New", monospace;
        white-space: pre-wrap; overflow-wrap: anywhere; }
.note { border-left: 1.2mm solid #e4b348; background: #fff6dc; padding: 2.5mm 3mm;
        margin: 3mm 0; font-size: 9.4pt; line-height: 1.4; }
.tip { border-left: 1.2mm solid #31b9a2; background: #e8faf6; padding: 2.5mm 3mm;
       margin: 3mm 0; font-size: 9.4pt; line-height: 1.4; }
.step { display: grid; grid-template-columns: 8mm 1fr; column-gap: 2mm; margin: 2.5mm 0; }
.num { width: 7mm; height: 7mm; line-height: 7mm; text-align: center; background: #e6f4f0;
       color: #087e62; border-radius: 5mm; font-weight: 700; font-size: 10pt; }
.step b { color: #17263b; }
.cover .cover-note { margin-top: 5mm; font-size: 9.4pt; color: #d7e5f1; }
"""


pages = [
    page(1, "Start safely and review every answer", f'''<div class="eyebrow">CCNA 2 · SRWE · MODULES 7–16</div>
<h1>CCNA Checkpoint<br><span style="color:#56dfcf">Solver Guide</span></h1>
<p class="lead">A beginner-friendly Windows walkthrough for the desktop app, Chrome connection, live solver progress, and manual review.</p>
<div class="pills"><span class="pill">213 question prompts</span><span class="pill">Chrome CDP :9222</span><span class="pill">GUI and terminal workflows</span></div>
{image('gui-mockup.png','Illustration of the refreshed three-step desktop app','hero')}
<p class="cover-note"><b>Review aid:</b> confirm the intended exam, inspect selected answers, complete skipped questions yourself, and use NetAcad's final Submit control manually.</p>''', True),
    page(2, "Choose how to start", f'''<div class="eyebrow">01 · DOWNLOAD OR PREPARE</div><h2>Choose a launch path</h2>
{image('easy-workflow.png','Packaged app and source paths leading to Chrome, solver, and manual review','figure')}
<div class="two">
 <div class="card"><h3>Easy Way · packaged app</h3><ol><li>Download the packaged onedir folder when it is provided.</li><li>Extract the complete folder in File Explorer.</li><li>Run <b>CCNA Checkpoint Solver.exe</b>.</li></ol><p>Keep the adjacent <code>_internal</code> and <code>solver</code> folders beside the executable. Do not launch it inside a ZIP preview.</p></div>
 <div class="card"><h3>Source / developer</h3><p>Clone the repository and create the Python environment:</p>{code('git clone https://github.com/ahmedmostafatech/ccna-checkpoint-solver.git\ncd ccna-checkpoint-solver\npy -m venv .venv\n.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt\n.\\.venv\\Scripts\\python.exe -m playwright install chromium')}</div>
</div>
<div class="tip"><b>Next:</b> both paths use the same Chrome connection and review steps. In a source checkout, launch the GUI with <code>.\\.venv\\Scripts\\python.exe gui.py</code>.</div>
<p class="small">The packaged app includes solver dependencies. The source path requires Python 3.10+, Google Chrome, and a NetAcad Checkpoint Exam you are allowed to access.</p>'''),
    page(3, "Follow the three GUI steps", f'''<div class="eyebrow">02 · DESKTOP APP</div><h2>Open Chrome, then start the solver</h2>
{image('gui-mockup.png','The GUI shows environment, CDP and answer bank status, three actions, counters, and live log','figure')}
<div class="step"><div class="num">1</div><div><b>Setup Environment.</b> In source mode, this installs/checks Python and Playwright dependencies. In packaged mode it is marked Included.</div></div>
<div class="step"><div class="num">2</div><div><b>Open Chrome (9222).</b> Sign in, navigate to the intended Checkpoint Exam, and keep that tab open. Confirm the Chrome status card says Online.</div></div>
<div class="step"><div class="num">3</div><div><b>Start Solver.</b> Watch Processed, Matched, and Unmatched / Skipped. The main button becomes Stop Solver during a run.</div></div>
<p>The header badge shows READY, RUNNING, CHROME OFFLINE, STOPPED, or ERROR. The live log highlights question numbers, actions, manual items, pauses, and errors. Use the secondary toolbar to clear the log, open <code>runtime/unmatched.json</code>, open the app folder, or refresh status.</p>
<div class="note"><b>Stop when review is needed.</b> The solver uses cooperative cancellation and leaves the exam's final submission to you.</div>'''),
    page(4, "Connect Chrome on port 9222", f'''<div class="eyebrow">03 · BROWSER CONNECTION</div><h2>Use the app button or launch Chrome manually</h2>
<p>The GUI's <b>Open Chrome (9222)</b> button starts Chrome with the remote debugging port and a separate local profile. If you prefer PowerShell, close regular Chrome windows first and run:</p>
{code('Start-Process "chrome.exe" "--remote-debugging-port=9222 --user-data-dir=C:\\temp\\chrome_debug https://www.netacad.com"')}
<p>Sign in, open the intended Checkpoint Exam, then confirm that the local endpoint responds:</p>
{code('Invoke-RestMethod http://localhost:9222/json/version')}
{image('terminal-cdp.png','PowerShell command and port 9222 endpoint check','figure')}
<div class="tip"><b>Keep the exam tab open.</b> The runner checks the initial exam URL and expected <code>authoring-resources</code> iframe before interacting.</div>
<p class="small">The <code>C:\\temp\\chrome_debug</code> profile is local browser state. Keep cookies, account data, and credentials private; never commit the profile.</p>'''),
    page(5, "Review skipped and uncertain items", f'''<div class="eyebrow">04 · MANUAL REVIEW</div><h2>Review unmatched.json before final Submit</h2>
{image('exam-review.png','Illustrative manual review flow for an uncertain question','figure')}
<div class="two">
 <div class="card"><h3>runtime/unmatched.json</h3><p>Lists questions needing attention, with their prompt and reason where available. Open it from the GUI toolbar or in an editor.</p></div>
 <div class="card"><h3>runtime/results.log</h3><p>Records a compact trail of run events and progress for troubleshooting.</p></div>
</div>
<ol><li>Return to each listed question in NetAcad and complete it yourself.</li><li>Pay special attention to image, topology, ordering, matching, and drag-and-drop content.</li><li>Check every selected answer and confirm the exam title.</li><li>Use NetAcad's final Submit control only after your review.</li></ol>
<div class="note"><b>Safety boundary:</b> the solver is limited to the expected exam page and iframe, waits 3–6 seconds before each question Submit, and does not click the final exam Submit control.</div>'''),
    page(6, "Terminal fallback and checks", f'''<div class="eyebrow">05 · TERMINAL / DEVELOPER</div><h2>Run directly from PowerShell</h2>
{image('terminal-fallback.png','Terminal setup, Chrome connection, direct solver run, and review','figure')}
<p>After creating the source environment (page 2), start the terminal runner with:</p>
{code('.\\.venv\\Scripts\\python.exe -u solve_now.py')}
<p>To check the answer bank and prompt matcher without connecting to Chrome:</p>
{code('.\\.venv\\Scripts\\python.exe solve_now.py --verify')}
<p>A successful offline check reports <b>213/213 prompts re-matched</b>. This verifies loading and prompt matching; it does not validate answer accuracy or the live NetAcad interface.</p>
<div class="two"><div class="card"><strong>Chrome CDP is offline</strong><p>Close Chrome windows, reopen on port 9222, then check <code>/json/version</code>.</p></div><div class="card"><strong>Solver pauses</strong><p>Read the GUI log and <code>runtime/unmatched.json</code>. Finish the item manually.</p></div></div>
<h3>Build the packaged app from source</h3>{code('.\\build_exe.ps1')}
<p class="small">The app is built as a complete onedir folder under <code>dist\\CCNA Checkpoint Solver</code>. Share the whole folder, not only the executable. Build outputs, virtual environments, and generated runtime files stay local.</p>'''),
]


def chrome_path() -> str | None:
    paths = (
        shutil.which("chrome.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    )
    return next((path for path in paths if path and Path(path).is_file()), None)


def main() -> None:
    html = '<!doctype html><html><head><meta charset="utf-8"><style>' + CSS + '</style></head><body>' + ''.join(pages) + '</body></html>'
    temp = ROOT / "_guide_render.html"
    temp.write_text(html, encoding="utf-8")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome_path())
        page_obj = browser.new_page(viewport={"width": 1240, "height": 1754}, device_scale_factor=1)
        page_obj.goto(temp.as_uri(), wait_until="load")
        page_obj.evaluate("document.fonts.ready")
        issues = page_obj.evaluate("""() => {
          const errors = [];
          const pages = [...document.querySelectorAll('.page')];
          pages.forEach((section, i) => {
            const body = section.querySelector('.content');
            if (body.scrollHeight > body.clientHeight + 2) errors.push(`page ${i + 1}: content overflow`);
            for (const el of section.querySelectorAll('*')) {
              if (el.clientWidth && el.scrollWidth > el.clientWidth + 3)
                errors.push(`page ${i + 1}: horizontal clipping in ${el.tagName.toLowerCase()}`);
            }
            for (const img of section.querySelectorAll('img'))
              if (!img.complete || !img.naturalWidth) errors.push(`page ${i + 1}: broken image ${img.alt}`);
            const footer = section.querySelector('footer').getBoundingClientRect();
            if (body.getBoundingClientRect().bottom > footer.top + 1) errors.push(`page ${i + 1}: footer overlap`);
          });
          return errors;
        }""")
        if issues:
            browser.close()
            temp.unlink(missing_ok=True)
            raise SystemExit("Guide layout check failed: " + "; ".join(issues))
        page_obj.pdf(path=str(OUT), format="A4", print_background=True,
                     prefer_css_page_size=True, margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        browser.close()
    temp.unlink(missing_ok=True)
    print(f"PDF layout checks passed for {len(pages)} pages and all embedded visuals")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
