"""Build clean, privacy-safe illustrations used by the README and PDF guide."""

from html import escape
from pathlib import Path
from textwrap import wrap

OUT = Path(__file__).resolve().parent / "images"
OUT.mkdir(parents=True, exist_ok=True)

BG = "#0b1220"
PANEL = "#111d30"
CARD = "#16253b"
TEXT = "#eef4ff"
MUTED = "#a8b8cf"
LINE = "#30445f"
BLUE = "#72a9f8"
CYAN = "#50d7c8"
GREEN = "#55d6a1"
RED = "#f27886"
GOLD = "#f2c15c"
MONO = "Cascadia Mono,Consolas,monospace"
SANS = "Segoe UI,Arial,sans-serif"


def txt(x, y, value, size=24, color=TEXT, weight=400, family=SANS,
        anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}px" '
            f'font-family="{family}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(str(value))}</text>')


def rect(x, y, w, h, fill=CARD, stroke=LINE, radius=14, width=2):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')


def start_svg(width, height, title, subtitle):
    return [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" fill="{BG}"/>
<defs><linearGradient id="wash" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#14243b"/><stop offset="1" stop-color="{BG}"/></linearGradient></defs>
<rect x="24" y="24" width="{width-48}" height="{height-48}" rx="24" fill="url(#wash)" stroke="{LINE}"/>
{txt(64, 88, title, 38, TEXT, 700)}
{txt(64, 126, subtitle, 20, MUTED)}
''']


def save_svg(name, parts):
    parts.append("</svg>")
    (OUT / name).write_text("".join(parts), encoding="utf-8")


def gui_mockup():
    width, height = 1600, 1080
    out = start_svg(width, height, "CCNA Checkpoint Solver",
                    "CCNA 2 SRWE  •  Modules 7–16")
    out += [rect(1340, 50, 194, 48, "#163b31", GREEN, 24),
            txt(1437, 81, "READY", 19, GREEN, 700, anchor="middle"),
            txt(64, 184, "A simple three-step launcher with live progress and review tools", 22, MUTED)]
    stat_cards = [(64, "MODE", "Packaged (.exe)", BLUE),
                  (568, "CHROME CDP :9222", "Online", GREEN),
                  (1072, "QUESTION BANK", "213 questions loaded", GOLD)]
    for x, label, value, color in stat_cards:
        out += [rect(x, 218, 464, 102, "#101b2b", LINE, 12),
                txt(x + 22, 255, label, 15, MUTED, 700),
                f'<circle cx="{x+31}" cy="287" r="7" fill="{color}"/>',
                txt(x + 50, 294, value, 21, TEXT, 600)]
    cards = [
        (64, "1", "Setup", "Setup Environment", "Installs Python & Playwright", "Included", BLUE),
        (568, "2", "Browser", "Open Chrome (9222)", "Opens NetAcad for login", "OPEN BROWSER", CYAN),
        (1072, "3", "Solve", "Start Solver", "Auto-solves active exam", "START SOLVER", GREEN),
    ]
    for x, number, title, button, hint, action, color in cards:
        out += [rect(x, 346, 464, 184, "#121f32", LINE, 14),
                f'<circle cx="{x+30}" cy="382" r="17" fill="{color}"/>',
                txt(x + 30, 388, number, 16, BG, 700, anchor="middle"),
                txt(x + 60, 390, title, 20, TEXT, 700),
                rect(x + 22, 410, 420, 54,
                     "#183b32" if number == "3" else "#17283e", color, 9, 1),
                txt(x + 232, 445, button, 18, color if number != "3" else GREEN,
                    700, anchor="middle"),
                txt(x + 22, 502, hint, 16, MUTED),
                txt(x + 441, 390, action, 11, MUTED, 600, anchor="end")]
    out += [rect(64, 556, 1472, 128, "#101b2b", LINE, 12),
            txt(86, 590, "LIVE PROGRESS", 14, MUTED, 700),
            txt(86, 630, "Processed  08", 18, TEXT, 600),
            txt(376, 630, "Matched  07", 18, GREEN, 600),
            txt(670, 630, "Unmatched / Skipped  01", 18, GOLD, 600),
            rect(86, 650, 1428, 10, "#26354a", "#26354a", 5, 0),
            '<rect x="86" y="650" width="350" height="10" rx="5" fill="#55d6a1"/>',
            txt(64, 732, "LIVE LOG", 17, MUTED, 700),
            rect(64, 752, 1472, 238, "#08111e", "#253650", 12),
            txt(88, 798, "09:42:03  GUARD  Connected to active Checkpoint Exam", 17, BLUE, 500, MONO),
            txt(88, 839, "09:42:10  [Q8]  score=98.4  selected=1", 17, GREEN, 500, MONO),
            txt(88, 880, "09:42:14  ACTION submit  •  waiting for next question", 17, CYAN, 500, MONO),
            txt(88, 921, "09:42:20  [Q9]  MANUAL — review unmatched.json", 17, GOLD, 500, MONO),
            txt(88, 962, "09:42:20  PAUSED  Safe stop; review the question in NetAcad", 17, RED, 500, MONO),
            rect(822, 1010, 170, 38, "#111d30", LINE, 8, 1),
            rect(1006, 1010, 210, 38, "#111d30", LINE, 8, 1),
            rect(1230, 1010, 140, 38, "#111d30", LINE, 8, 1),
            rect(1384, 1010, 152, 38, "#111d30", LINE, 8, 1),
            txt(907, 1035, "Clear Log", 14, MUTED, anchor="middle"),
            txt(1111, 1035, "Open unmatched.json", 14, MUTED, anchor="middle"),
            txt(1300, 1035, "Open Folder", 14, MUTED, anchor="middle"),
            txt(1460, 1035, "Refresh", 14, MUTED, anchor="middle")]
    save_svg("gui-mockup.svg", out)


def easy_workflow():
    width, height = 1600, 900
    out = start_svg(width, height, "Easy Way: run, review, then submit",
                    "Start with the packaged app or the source checkout; the same safety steps apply.")
    branches = [(70, "A  Packaged app", "Download ZIP → extract → open the .exe", BLUE),
                (820, "B  Source / developer", "git clone → install requirements → run gui.py", CYAN)]
    for x, title, body, color in branches:
        out += [rect(x, 180, 700, 114, "#111d30", color, 14),
                txt(x + 24, 222, title, 21, color, 700),
                txt(x + 24, 263, body, 18, TEXT)]
    out += ['<path d="M420 294 V350 H800 M1170 294 V350 H800" fill="none" stroke="#7890ad" stroke-width="3"/>',
            '<path d="M800 350 V378" stroke="#7890ad" stroke-width="3"/>']
    steps = [
        (90, "1", "Open Chrome", "Port 9222", "Sign in and open the intended exam", BLUE),
        (585, "2", "Start Solver", "Follow live progress", "Stop safely if it needs your review", GREEN),
        (1080, "3", "Review unmatched", "Return to NetAcad", "Check selections before final Submit", GOLD),
    ]
    for x, number, title, sub, body, color in steps:
        out += [rect(x, 390, 430, 182, "#142238", color, 14),
                f'<circle cx="{x+36}" cy="{426}" r="19" fill="{color}"/>',
                txt(x + 36, 432, number, 17, BG, 700, anchor="middle"),
                txt(x + 70, 435, title, 23, TEXT, 700),
                txt(x + 26, 485, sub, 19, color, 700),
                txt(x + 26, 526, body, 16, MUTED)]
    for x1, x2 in [(520, 585), (1015, 1080)]:
        out += [f'<path d="M{x1} 481 H{x2-12}" stroke="#7890ad" stroke-width="3"/>',
                f'<path d="M{x2-20} 472 L{x2-8} 481 L{x2-20} 490" fill="none" stroke="#7890ad" stroke-width="3"/>']
    out += [rect(190, 650, 1220, 120, "#101b2b", LINE, 14),
            txt(225, 696, "Before Submit", 22, GREEN, 700),
            txt(225, 739, "Review unmatched.json  •  answer skipped items  •  verify every selection  •  submit manually", 18, TEXT)]
    save_svg("easy-workflow.svg", out)


def terminal_fallback():
    width, height = 1600, 900
    out = start_svg(width, height, "Terminal / developer fallback",
                    "Run the same solver directly from PowerShell after preparing the Python environment.")
    out += [rect(64, 176, 1472, 596, "#07111f", "#263650", 14),
            txt(100, 223, "1  Create the environment and install requirements", 20, BLUE, 700, MONO),
            txt(100, 269, "PS>  py -m venv .venv", 19, TEXT, family=MONO),
            txt(100, 313, "PS>  .\\.venv\\Scripts\\Activate.ps1", 19, TEXT, family=MONO),
            txt(100, 357, "PS>  python -m pip install -r requirements.txt", 19, TEXT, family=MONO),
            txt(100, 401, "PS>  playwright install chromium", 19, TEXT, family=MONO),
            txt(100, 463, "2  Start Chrome on port 9222 and open the Checkpoint Exam", 20, CYAN, 700, MONO),
            txt(100, 509, 'PS>  Start-Process "chrome.exe" "--remote-debugging-port=9222 --user-data-dir=C:\\temp\\chrome_debug https://www.netacad.com"', 16, TEXT, family=MONO),
            txt(100, 553, "PS>  Invoke-RestMethod http://localhost:9222/json/version", 18, TEXT, family=MONO),
            txt(100, 615, "3  Run, monitor, and check unmatched items", 20, GREEN, 700, MONO),
            txt(100, 661, "PS>  python -u solve_now.py", 19, TEXT, family=MONO),
            txt(100, 705, "[Q8] score=98.4 selected=1     ACTION submit     [Q9] MANUAL", 17, GOLD, family=MONO),
            txt(100, 749, "Open runtime\\unmatched.json; review in NetAcad before submitting.", 17, MUTED, family=MONO),
            txt(64, 835, "The packaged app is optional; the source and terminal workflow remain available.", 19, MUTED)]
    save_svg("terminal-fallback.svg", out)


def workflow_svg():
    width, height = 1600, 900
    out = start_svg(width, height, "What happens while the solver runs",
                    "Each action remains within the guarded Checkpoint Exam page and iframe.")
    nodes = [(70, "01", "Chrome CDP", "Port 9222", BLUE),
             (380, "02", "Exam iframe", "authoring-resources", CYAN),
             (690, "03", "Question bank", "213 prompts", GOLD),
             (1000, "04", "Match + review", "Live counters", GREEN),
             (1310, "05", "Human check", "unmatched.json", RED)]
    for x, number, title, sub, color in nodes:
        out += [rect(x, 245, 220, 144, CARD, color, 14),
                txt(x + 22, 282, number, 16, color, 700),
                txt(x + 22, 330, title, 21, TEXT, 700),
                txt(x + 22, 366, sub, 15, MUTED)]
    for x in (290, 600, 910, 1220):
        out += [f'<path d="M{x} 317 H{x+80}" stroke="#8da2bd" stroke-width="3"/>',
                f'<path d="M{x+69} 308 L{x+82} 317 L{x+69} 326" fill="none" stroke="#8da2bd" stroke-width="3"/>']
    out += [rect(130, 500, 1340, 180, "#101b2b", LINE, 16),
            txt(174, 550, "Safety checks", 24, TEXT, 700),
            txt(174, 600, "Original page URL + view ID", 19, BLUE, 600),
            txt(174, 640, "Expected exam iframe only", 19, CYAN, 600),
            txt(810, 600, "Human review for skipped or uncertain questions", 19, GOLD, 600),
            txt(810, 640, "Final Submit stays manual", 19, GREEN, 600),
            txt(70, 795, "Study and review aid  •  Verify the exam and all selected answers before submission", 20, MUTED)]
    save_svg("workflow.svg", out)


def review_svg():
    width, height = 1600, 900
    out = start_svg(width, height, "Review uncertain questions before Submit",
                    "Illustrative screen only; the solver does not submit the exam for you.")
    out += [rect(72, 180, 1456, 530, "#f3f7fc", "#d4dfeb", 18),
            rect(72, 180, 1456, 70, "#dce7f3", "#dce7f3", 18, 0),
            txt(112, 226, "NetAcad  ›  Checkpoint Exam  ›  Question 18", 19, "#34506e", 600),
            txt(130, 315, "Question 18 of 33", 22, "#203750", 700),
            txt(130, 365, "Complete this item manually in the exam.", 23, "#203750", 600),
            rect(130, 400, 510, 180, "#e4edf7", "#bfcede", 10),
            txt(385, 490, "Image / drag-and-drop", 22, "#4f6882", 700, anchor="middle"),
            rect(700, 400, 720, 180, "#ffffff", "#d2ddea", 10),
            txt(735, 451, "Open runtime\\unmatched.json", 20, "#1c5267", 700),
            txt(735, 496, "Read the reason and question prompt.", 18, "#526a83"),
            txt(735, 537, "Return here, answer, and verify the selection.", 18, "#526a83"),
            rect(735, 598, 190, 52, "#e9f0f8", "#adbed2", 8),
            txt(830, 632, "Manual review", 17, "#36516e", 700, anchor="middle"),
            rect(1200, 598, 190, 52, "#147a5b", "#147a5b", 8),
            txt(1295, 632, "Submit manually", 17, "#ffffff", 700, anchor="middle"),
            txt(72, 804, "Check the right exam, answer every skipped item, and submit only after your review.", 19, MUTED)]
    save_svg("exam-review.svg", out)


def terminal_run_svg():
    width, height = 1600, 900
    out = start_svg(width, height, "Terminal output at a glance",
                    "Example only; question numbers and totals vary by exam state.")
    out += [rect(64, 180, 1472, 590, "#07111f", "#263650", 14),
            txt(100, 235, "(.venv) PS>  python -u solve_now.py", 19, BLUE, 600, MONO),
            txt(100, 289, "GUARD  initial page URL=.../launch?view=checkpoint-7", 18, GOLD, family=MONO),
            txt(100, 343, "[Q1]   score=97.4 selected=1", 18, GREEN, family=MONO),
            txt(100, 397, "ACTION option  •  ACTION submit  •  human-paced wait", 18, CYAN, family=MONO),
            txt(100, 451, "[Q2]   score=100.0 selected=2", 18, GREEN, family=MONO),
            txt(100, 505, "[Q3]   MANUAL (image / matching / no options)", 18, GOLD, family=MONO),
            txt(100, 559, "PAUSED  review unmatched items before continuing", 18, RED, family=MONO),
            txt(100, 629, "processed=3 matched=2 unmatched=1", 18, TEXT, family=MONO),
            txt(100, 683, "runtime\\unmatched.json  +  runtime\\results.log", 18, MUTED, family=MONO),
            txt(64, 835, "The live GUI shows the same events with colored log highlights and counters.", 19, MUTED)]
    save_svg("terminal-run.svg", out)


if __name__ == "__main__":
    gui_mockup()
    easy_workflow()
    terminal_fallback()
    terminal_run_svg()
    workflow_svg()
    review_svg()
    print("generated", ", ".join(sorted(path.name for path in OUT.glob("*.svg"))))
