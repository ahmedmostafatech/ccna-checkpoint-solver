from pathlib import Path
from html import escape
from textwrap import wrap

OUT = Path(__file__).resolve().parent / "images"
OUT.mkdir(parents=True, exist_ok=True)

BG = "#0b1220"
TEXT = "#e8f0ff"
MUTED = "#9fb2cc"
CYAN = "#48d6c6"
BLUE = "#6ea8fe"
GOLD = "#ffc857"
GREEN = "#63e6be"
RED = "#ff7b8b"


def esc(value):
    return escape(str(value), quote=True)


def text(x, y, value, size=24, fill=TEXT, weight=400,
         family="Segoe UI,Arial,sans-serif", anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}px" '
            f'font-family="{family}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{esc(value)}</text>')


def terminal_svg(filename, heading, subheading, lines, accent):
    width, height = 1600, 900
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs><linearGradient id="g" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#16253b"/><stop offset="1" stop-color="#0b1220"/></linearGradient></defs>
<rect width="{width}" height="{height}" fill="{BG}"/><rect x="40" y="40" width="{width-80}" height="{height-80}" rx="24" fill="url(#g)" stroke="#243b5a" stroke-width="2"/>
<circle cx="82" cy="83" r="10" fill="#ff6b6b"/><circle cx="115" cy="83" r="10" fill="#ffd166"/><circle cx="148" cy="83" r="10" fill="#63e6be"/>
{text(190, 92, 'ccna-checkpoint-solver  •  PowerShell', 22, MUTED, 600)}
{text(82, 152, heading, 36, TEXT, 700)}
{text(82, 192, subheading, 21, MUTED, 400)}
<rect x="82" y="226" width="{width-164}" height="{height-286}" rx="14" fill="#08111e" stroke="#203552"/>
''']
    y = 278
    for prefix, value, color in lines:
        rows = wrap(value, width=98 - len(prefix), break_long_words=False,
                    break_on_hyphens=False) or ['']
        for index, row in enumerate(rows):
            out.append(text(116, y, prefix if index == 0 else '', 22, color, 700,
                            family="Cascadia Mono,Consolas,monospace"))
            out.append(text(116 + len(prefix) * 13.3, y, row, 22, TEXT, 400,
                            family="Cascadia Mono,Consolas,monospace"))
            y += 44
    if y > height - 105:
        raise ValueError(f'Too many terminal rows in {filename}')
    out.append(f'<rect x="82" y="{height-98}" width="260" height="8" rx="4" fill="{accent}" opacity=".9"/>')
    out.append(text(364, height - 88, "safe, reproducible, offline-first workflow", 18, MUTED, 500))
    out.append("</svg>")
    (OUT / filename).write_text("".join(out), encoding="utf-8")


def workflow_svg():
    width, height = 1600, 900
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs><linearGradient id="bg" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#0b1220"/><stop offset="1" stop-color="#101c30"/></linearGradient><filter id="shadow"><feDropShadow dx="0" dy="8" stdDeviation="12" flood-color="#02060d" flood-opacity=".45"/></filter></defs>
<rect width="{width}" height="{height}" fill="url(#bg)"/>
{text(80, 90, "Checkpoint exam workflow", 40, TEXT, 700)}
{text(80, 130, "Every action stays inside the guarded NetAcad view and authoring iframe.", 21, MUTED, 400)}
''']
    nodes = [
        (80, 230, 250, 170, "01", "Chrome", "CDP :9222\\nNetAcad tab", BLUE),
        (390, 230, 250, 170, "02", "Playwright", "connect_over_cdp\\npage + iframe", CYAN),
        (700, 230, 250, 170, "03", "Exam iframe", "authoring-resources\\nCheckpoint Exam", GOLD),
        (1010, 230, 250, 170, "04", "Answer bank", "answers.json\\nrapidfuzz match", GREEN),
        (1320, 230, 200, 170, "05", "Action", "3–6 s delay\\nsubmit / skip", RED),
    ]
    for x, y, nw, nh, num, title, body, color in nodes:
        out.append(
            f'<g filter="url(#shadow)"><rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="18" fill="#14243a" stroke="{color}" stroke-width="2"/><circle cx="{x+34}" cy="{y+34}" r="18" fill="{color}"/><text x="{x+34}" y="{y+41}" text-anchor="middle" fill="#07101d" font-size="16px" font-family="Segoe UI,Arial" font-weight="800">{num}</text>{text(x+68,y+41,title,23,TEXT,700)}'
        )
        for i, line in enumerate(body.split("\\n")):
            out.append(text(x + 28, y + 91 + i * 29, line, 18, MUTED, 500))
        out.append("</g>")
    for x1, x2 in [(330, 390), (640, 700), (950, 1010), (1260, 1320)]:
        y = 315
        out.append(f'<path d="M{x1} {y} H{x2-14}" stroke="#8aa3c0" stroke-width="3" fill="none"/><path d="M{x2-14} {y-8} L{x2} {y} L{x2-14} {y+8}" fill="none" stroke="#8aa3c0" stroke-width="3"/>')
    out.append(f'''<rect x="180" y="560" width="1240" height="190" rx="20" fill="#111c2e" stroke="#294665"/>
{text(220,615,"Outcome files",25,TEXT,700)}
{text(220,665,"unmatched.json",21,RED,700)}{text(430,665,"manual review queue",19,MUTED,400)}
{text(220,710,"results.log",21,GREEN,700)}{text(430,710,"question events + summary",19,MUTED,400)}
<path d="M880 620 V720" stroke="#294665" stroke-width="2"/>
{text(1130,665,"Submit Page",21,BLUE,700,anchor="middle")}{text(1130,710,"human confirms final state",19,MUTED,400,anchor="middle")}
{text(80,840,"Guard: page.url + view= | iframe only | Skip Question",19,MUTED,500)}
</svg>''')
    (OUT / "workflow.svg").write_text("".join(out), encoding="utf-8")


def review_svg():
    width, height = 1600, 900
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs><linearGradient id="bg" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#0b1220"/><stop offset="1" stop-color="#14243a"/></linearGradient></defs>
<rect width="{width}" height="{height}" fill="url(#bg)"/>
{text(72,82,"Manual review checkpoint",38,TEXT,700)}
{text(72,122,"Illustration only — no account or exam data is included.",21,MUTED,400)}
<rect x="72" y="170" width="1456" height="600" rx="20" fill="#f5f8fc"/>
<rect x="72" y="170" width="1456" height="64" rx="20" fill="#dbe7f5"/><rect x="72" y="214" width="1456" height="20" fill="#dbe7f5"/>
<circle cx="110" cy="202" r="9" fill="#ef6c6c"/><circle cx="138" cy="202" r="9" fill="#f5c451"/><circle cx="166" cy="202" r="9" fill="#69c98c"/>
{text(215,211,"NetAcad  ›  Checkpoint Exam  ›  Question 18",18,"#32506f",600)}
<rect x="116" y="278" width="1368" height="415" rx="12" fill="#ffffff" stroke="#cbd8e6"/>
{text(160,330,"Question 18 of 33",22,"#1d3650",700)}
{text(160,378,"Which statement describes the displayed network topology?",25,"#1d3650",600)}
<rect x="160" y="412" width="420" height="190" rx="10" fill="#e7eef7" stroke="#bfd0e2"/><circle cx="370" cy="506" r="46" fill="#6ea8fe"/><circle cx="270" cy="506" r="24" fill="#63e6be"/><circle cx="470" cy="506" r="24" fill="#ffc857"/><path d="M294 506 H324 M416 506 H446" stroke="#32506f" stroke-width="5"/>
{text(650,446,"Image / drag-and-drop question",22,"#32506f",700)}
{text(650,484,"The solver records the prompt and pauses",19,"#536b83",400)}
{text(650,516,"for a human to complete the interaction.",19,"#536b83",400)}
<rect x="650" y="554" width="250" height="52" rx="8" fill="#eaf1f8" stroke="#b6c9dc"/><text x="775" y="588" text-anchor="middle" fill="#32506f" font-size="19px" font-family="Segoe UI,Arial" font-weight="700">Skip Question</text>
<rect x="1190" y="554" width="200" height="52" rx="8" fill="#1e7d65"/><text x="1290" y="588" text-anchor="middle" fill="#ffffff" font-size="19px" font-family="Segoe UI,Arial" font-weight="700">Submit</text>
<rect x="116" y="730" width="1368" height="28" rx="14" fill="#dbe7f5"/><rect x="116" y="730" width="352" height="28" rx="14" fill="#48d6c6"/>
{text(72,840,"Complete manual questions, then review the final Submit Page.",19,MUTED,500)}
</svg>''']
    (OUT / "exam-review.svg").write_text("".join(out), encoding="utf-8")


terminal_svg("terminal-setup.svg", "1  Download and prepare the workspace",
             "Windows PowerShell • clean install example", [
    ("PS> ", "git clone https://github.com/ahmedmostafatech/ccna-checkpoint-solver.git", BLUE),
    ("PS> ", "cd ccna-checkpoint-solver", CYAN),
    ("PS> ", "py -m venv .venv", CYAN),
    ("PS> ", " .\\.venv\\Scripts\\Activate.ps1", CYAN),
    ("(.venv) PS> ", "python -m pip install -r requirements.txt", GOLD),
    ("(.venv) PS> ", "playwright install chromium", GOLD),
    ("ready  ", "5 packages installed • browser runtime available", GREEN),
], BLUE)
terminal_svg("terminal-cdp.svg", "2  Launch Chrome with CDP",
             "Keep the same profile open for the whole run", [
    ("PS> ", 'Start-Process "chrome.exe" "--remote-debugging-port=9222 --user-data-dir=C:\\temp\\chrome_debug https://www.netacad.com"', BLUE),
    ("PS> ", "Invoke-RestMethod http://localhost:9222/json/version", CYAN),
    ("JSON  ", "Browser: Chrome/<version> • webSocketDebuggerUrl: ws://...", GREEN),
    ("guard  ", "port=9222  •  profile=C:\\temp\\chrome_debug  •  status=200", GOLD),
    ("tip   ", "Sign in manually, open the Checkpoint Exam, leave tab focused", MUTED),
], CYAN)
terminal_svg("terminal-run.svg", "3  Run the solver and review its trail",
             "Illustrative output • question count varies by exam state", [
    ("(.venv) PS> ", "python solve_now.py", BLUE),
    ("GUARD ", "initial page URL=.../launch?view=checkpoint-7 view=checkpoint-7", GOLD),
    ("[Q1] ", "score=97.4 selected=1", GREEN),
    ("ACTION ", "option …  •  ACTION submit …  •  wait 3–6 seconds", CYAN),
    ("[Q2] ", "score=100.0 selected=2  …  [Q17] score=100.0 selected=1", GREEN),
    ("[Q18] ", "MANUAL (image/drag-and-drop/no MCQ options)", RED),
    ("ACTION ", "skip-question …  •  continue after manual review", CYAN),
    ("[Q33] ", "score=100.0 selected=1; review skipped items before final Submit", GREEN),
    ("done  ", "processed=33 matched=31 unmatched=2; iframe-only run", GREEN),
], GREEN)
workflow_svg()
review_svg()
print("generated", ", ".join(sorted(p.name for p in OUT.iterdir())))
