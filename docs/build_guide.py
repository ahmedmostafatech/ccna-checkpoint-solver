from base64 import b64encode
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT / "images"
OUT = ROOT / "GUIDE.pdf"


def uri(name: str) -> str:
    path = IMAGES / name
    return "data:image/svg+xml;base64," + b64encode(path.read_bytes()).decode("ascii")


def image(name: str, alt: str) -> str:
    return f'<img src="{uri(name)}" alt="{escape(alt)}">'


CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
body { margin:0; color:#182233; font-family:"Segoe UI",Arial,sans-serif; background:#e8edf4; }
.page { width:210mm; height:297mm; padding:18mm 17mm 15mm; position:relative; background:#fbfcfe; page-break-after:always; overflow:hidden; }
.page:last-child { page-break-after:auto; }
.cover { background:linear-gradient(145deg,#071426 0%,#102944 55%,#0b827f 100%); color:#f5f8ff; display:flex; flex-direction:column; justify-content:space-between; }
.kicker { color:#0b827f; letter-spacing:.14em; text-transform:uppercase; font-size:10px; font-weight:700; }
.cover .kicker { color:#53dfcf; }
h1 { font-size:39px; letter-spacing:-.04em; line-height:1.04; margin:12px 0; }
h2 { color:#0b827f; font-size:24px; margin:0 0 12px; letter-spacing:-.025em; }
h3 { color:#17263b; font-size:15px; margin:17px 0 6px; }
p, li { font-size:11.5px; line-height:1.55; }
ul, ol { padding-left:20px; margin-top:7px; }
.lead { font-size:16px; line-height:1.5; max-width:155mm; color:#d8e6f6; }
.meta { display:flex; gap:8px; flex-wrap:wrap; margin:18px 0; }
.pill { border:1px solid #3c6689; border-radius:99px; padding:6px 10px; color:#cce5f7; font-size:10px; }
img { max-width:100%; display:block; }
.hero-img { width:100%; border-radius:12px; margin-top:10px; box-shadow:0 11px 24px #03101c66; }
.grid > * { min-width:0; }
.grid { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
.card { border:1px solid #d6e0eb; border-radius:10px; background:#fff; padding:12px; }
.card strong { color:#087d79; }
.code { border-radius:8px; background:#0b1422; color:#dceaff; padding:11px 13px; font:10px/1.6 Consolas,monospace; white-space:pre-wrap; overflow-wrap:anywhere; margin:8px 0 12px; }
.note, .tip { padding:9px 12px; margin:12px 0; font-size:11px; line-height:1.45; }
.note { border-left:4px solid #f3bd4d; background:#fff7de; }
.tip { border-left:4px solid #43cbb8; background:#e8fbf7; }
.small { font-size:9.5px; color:#627186; }
.page img { width:100%; border-radius:10px; margin:8px 0; border:1px solid #d6e0eb; }
.cover img { border:0; box-shadow:0 11px 24px #03101c66; }
.footer { position:absolute; bottom:8mm; left:17mm; right:17mm; border-top:1px solid #dce4ee; padding-top:5px; color:#758397; display:flex; justify-content:space-between; font-size:9px; }
.cover .footer { color:#b5c8db; border-color:#385879; }
.toc td { padding:7px 5px; border-bottom:1px solid #e4eaf1; font-size:11px; }
.toc td:first-child { color:#087d79; font-weight:700; width:24px; }
"""


def page(num: int, body: str, cover: bool = False) -> str:
    cls = "page cover" if cover else "page"
    return f'<section class="{cls}">{body}<div class="footer"><span>CCNA Checkpoint Solver · Visual Guide</span><span>{num:02d}</span></div></section>'


pages = [
    page(1, f'''<div><div class="kicker">CCNA 2 · SRWE · CHECKPOINT WORKFLOW</div>
<h1>Checkpoint Solver<br><span style="color:#53dfcf">Visual Guide</span></h1>
<p class="lead">A practical Windows guide for preparing the local answer bank, attaching Playwright to Chrome over CDP, reviewing safe automated selections, and completing manual items before Submit.</p>
<div class="meta"><span class="pill">Modules 7–9 · 10–13 · 14–16</span><span class="pill">213 questions</span><span class="pill">Python + Playwright</span><span class="pill">Iframe-aware guards</span></div></div>
{image('workflow.svg','Architecture workflow')}<div><p style="color:#cce5f7;font-size:11px">Study aid · Human review required for image, matching, and drag-and-drop questions.</p><p style="color:#9fc3d8;font-size:10px">نسخة مختصرة: راجع كل سؤال يدويًا قبل الإرسال النهائي.</p></div>''', True),
    page(2, '''<div class="kicker">ORIENTATION</div><h2>What you will do</h2>
<table class="toc" width="100%" cellspacing="0"><tr><td>01</td><td>Prepare the folder and Python environment</td></tr><tr><td>02</td><td>Start Chrome with Remote Debugging on port 9222</td></tr><tr><td>03</td><td>Run the solver and read its guardrails</td></tr><tr><td>04</td><td>Review unmatched items and submit safely</td></tr><tr><td>05</td><td>Troubleshoot common stops and run the offline check</td></tr></table>
<p><b>Prerequisites:</b> Windows 10/11, Python 3.10+, Google Chrome, Playwright, and access to your intended Checkpoint Exam.</p><h3>What is included</h3><div class="grid"><div class="card"><strong>Offline first</strong><p>The consolidated bank is loaded from <code>data/answers.json</code>. The matcher can be checked without opening Chrome.</p></div><div class="card"><strong>Bounded automation</strong><p>Clicks stay inside the expected NetAcad page and <code>authoring-resources</code> iframe. A changed URL stops the run.</p></div><div class="card"><strong>Human checkpoints</strong><p>Items without options or a usable matching map are logged for review. Image questions with text options can still be matched; inspect their diagrams yourself.</p></div><div class="card"><strong>Local evidence</strong><p><code>runtime/results.log</code> records actions; <code>runtime/unmatched.json</code> records items needing attention.</p></div></div>
<div class="tip"><b>Egyptian Arabic tip:</b> خلي Chrome مفتوح على الامتحان نفسه، وما تغيّرش التاب أثناء التشغيل.</div>'''),
    page(3, f'''<div class="kicker">01 · PREPARE</div><h2>Download and install</h2>
<div class="grid"><div class="card"><h3>Option A · Git</h3><div class="code">git clone https://github.com/ahmedmostafatech/ccna-checkpoint-solver.git\ncd ccna-checkpoint-solver</div></div><div class="card"><h3>Option B · ZIP</h3><ol><li>Open the repository page on GitHub.</li><li>Choose <b>Code → Download ZIP</b>.</li><li>Use <b>Extract all</b> in File Explorer.</li><li>Open the extracted folder in PowerShell.</li></ol></div></div>
<h2 style="margin-top:18px">Create the environment</h2><div class="code">py -m venv .venv\n.\\.venv\\Scripts\\Activate.ps1\npython -m pip install --upgrade pip\npython -m pip install -r requirements.txt\nplaywright install chromium</div>{image('terminal-setup.svg','PowerShell setup commands')}
<div class="note"><b>PowerShell activation:</b> if execution policy blocks activation, run <code>Set-ExecutionPolicy -Scope CurrentUser RemoteSigned</code> once, then activate the environment again.</div>'''),
    page(4, f'''<div class="kicker">02 · CONNECT</div><h2>Start Chrome with CDP</h2><p>Close regular Chrome windows first. Start a separate profile on port <b>9222</b> using this exact PowerShell command:</p>
<div class="code">Start-Process "chrome.exe" "--remote-debugging-port=9222 --user-data-dir=C:\\temp\\chrome_debug https://www.netacad.com"</div><p>Sign in, open the intended Checkpoint Exam, and verify the endpoint from another PowerShell window:</p><div class="code">Invoke-RestMethod http://localhost:9222/json/version</div>{image('terminal-cdp.svg','Chrome CDP command and endpoint check')}
<div class="tip"><b>Guard expectation:</b> the page URL must contain a launch view and a <code>view=</code> value; the exam content must expose the <code>authoring-resources</code> iframe.</div>'''),
    page(5, f'''<div class="kicker">03 · RUN</div><h2>Run and understand</h2><div class="code">.\\.venv\\Scripts\\python.exe solve_now.py</div><p>The terminal shows the current question, selected option count, and guarded actions. Matching questions use stored mappings when available. A normal run uses a human-paced 3–6 second pause before Submit.</p>{image('terminal-run.svg','Solver terminal output')}<h3>Useful output</h3><div class="grid"><div class="card"><strong>[Qn]</strong><p>Question progress and fuzzy-match score.</p></div><div class="card"><strong>ACTION option / submit</strong><p>The exact element action inside the iframe.</p></div><div class="card"><strong>Skip Question</strong><p>Safe path when a question cannot be represented by MCQ clicks.</p></div><div class="card"><strong>GUARD / STOP</strong><p>Run ended because page, iframe, or control state changed.</p></div></div>'''),
    page(6, f'''<div class="kicker">04 · REVIEW</div><h2>Review before Submit</h2><p>Open the generated runtime files and return to every skipped question in the exam UI:</p><div class="grid"><div class="card"><h3>runtime/unmatched.json</h3><p>Contains question text, index, score where available, and the reason needing attention.</p></div><div class="card"><h3>runtime/results.log</h3><p>Compact event history for the current run, including processed and matched counts.</p></div></div>{image('exam-review.svg','Manual review and final submit')}<div class="note"><b>Final checklist:</b> answer image and drag-and-drop items manually · check every selected option · confirm the correct exam title · then use the page’s final Submit control.</div><p class="small">Never commit browser profiles, cookies, tokens, runtime logs, or personal account screenshots.</p>'''),
    page(7, '''<div class="kicker">05 · VERIFY</div><h2>Offline check and troubleshooting</h2><div class="code">.\\.venv\\Scripts\\python.exe solve_now.py --verify</div><p>A successful check ends with <b>RESULT: PASS</b> after loading <code>data/answers.json</code> and resolving the bank prompts through the matcher.</p><h3>Common stops</h3><div class="grid"><div class="card"><strong>Port 9222 refused</strong><p>Close all Chrome windows, rerun the CDP command, and check <code>/json/version</code>.</p></div><div class="card"><strong>Wrong page</strong><p>Open the actual Checkpoint Exam launch URL; dashboards are rejected.</p></div><div class="card"><strong>selected=0</strong><p>The wording may differ, the answer may be visual, or content may still be loading.</p></div><div class="card"><strong>Iframe unavailable</strong><p>Wait for Adapt content to load; the runner stops instead of clicking outside the iframe.</p></div></div><h3>Project map</h3><div class="code">solve_now.py          live iframe-aware runner\nsolver.py             reusable runner + offline verifier\nbuild_answers.py      answer-bank builder\ndata/answers.json     consolidated bank\naudits/               coverage reports\ndocs/GUIDE.pdf        this printable guide\nruntime/              generated local logs</div><p class="small">Builder inputs are optional local HTML files under sources/; see sources/README.md. Missing inputs stop the builder without replacing the bank. Use --scrape-missing only for an intentional network fetch. The offline check validates prompt matching, not answer accuracy or live UI behavior. Rebuild this PDF with python docs/build_guide.py.</p>'''),
]

html = '<!doctype html><html><head><meta charset="utf-8"><style>' + CSS + '</style></head><body>' + ''.join(pages) + '</body></html>'
temp = ROOT / '_guide_render.html'
temp.write_text(html, encoding='utf-8')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    page_obj = browser.new_page(viewport={"width": 1240, "height": 1754})
    page_obj.goto(temp.as_uri(), wait_until="networkidle")
    page_obj.evaluate('document.fonts.ready')
    issues = page_obj.evaluate('''() => {
        const issues = [];
        for (const img of document.images) {
            if (!img.complete || !img.naturalWidth) issues.push('broken image: ' + img.alt);
        }
        document.querySelectorAll('.page').forEach((section, i) => {
            const bounds = section.getBoundingClientRect();
            const footer = section.querySelector('.footer').getBoundingClientRect();
            for (const child of section.children) {
                if (child.classList.contains('footer')) continue;
                const box = child.getBoundingClientRect();
                if (box.bottom > footer.top - 4) issues.push('page '+(i+1)+': content overlaps footer');
            }
            for (const element of section.querySelectorAll('*')) {
                const box = element.getBoundingClientRect();
                if (box.left < bounds.left - 1 || box.right > bounds.right + 1)
                    issues.push('page '+(i+1)+': horizontal overflow in '+element.tagName);
                if (element.clientWidth && element.scrollWidth > element.clientWidth + 2)
                    issues.push('page '+(i+1)+': clipped content in '+element.tagName);
            }
        });
        return [...new Set(issues)];
    }''')
    if issues:
        browser.close()
        raise SystemExit('PDF layout check failed: ' + '; '.join(issues))
    print(f'PDF layout checks passed for {len(pages)} pages and 5 embedded illustrations')
    page_obj.pdf(path=str(OUT), format="A4", print_background=True, prefer_css_page_size=True)
    browser.close()
temp.unlink(missing_ok=True)
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
