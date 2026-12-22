# CCNA Checkpoint Solver

A Windows desktop helper for the Cisco NetAcad **CCNA 2 v7 Switching, Routing, and Wireless Essentials (SRWE)** Checkpoint Exams for Modules **7–9, 10–13, and 14–16**. The local answer bank contains 213 question prompts. The solver matches visible questions in the NetAcad exam iframe over Chrome DevTools Protocol (CDP), reports progress, and saves uncertain questions for manual review.

> Use this tool as a study and review aid. Confirm that you are on the right exam, inspect every selected answer, complete skipped questions yourself, and submit manually only after review.

For a printable walkthrough, open the [GUI and terminal guide](docs/GUIDE.pdf).

## Easy Way: use the desktop app

![Polished desktop app mockup with status cards, numbered actions, progress, live log, and review toolbar](docs/images/gui-mockup.png)

The app supports a packaged Windows onedir folder and a source checkout. A packaged app runs without a separate Python installation; keep the whole extracted folder together, including its `_internal` and `solver` subfolders. Do not run files from inside the ZIP preview. If you have the source repository instead, use the developer setup below or build the same onedir folder with `build_exe.ps1`.

![Easy workflow from the packaged app or source checkout through Chrome, solver, and manual review](docs/images/easy-workflow.png)

1. **Open the app.** Run `CCNA Checkpoint Solver.exe` from the extracted packaged folder. In a source checkout, launch `gui.py` after installing the project requirements. The app's Setup card installs or checks the Python and Playwright environment; in the packaged app, solver dependencies are included.
2. **Open Chrome.** Select **Open Chrome (9222)**. Sign in, open the intended Checkpoint Exam, and leave that tab open. The status strip should show Chrome CDP as online.
3. **Start the solver.** Select **Start Solver**. Watch the live counters and log. The button changes to **Stop Solver** while a run is active; stop if the log pauses or asks for manual review.
4. **Review unmatched questions.** Select **Open unmatched.json**, return to each listed item in NetAcad, and answer it yourself. Check the other selections too.
5. **Submit manually.** Submit only after verifying the exam and all answers in Chrome.

The solver stays inside the expected Checkpoint Exam and `authoring-resources` iframe. It waits 3–6 seconds before each question Submit and leaves the final Submit page for you. Questions without usable choices or matching maps go into `runtime/unmatched.json`; `runtime/results.log` records run events. Stop and close use cooperative cancellation.

## Terminal / Developer Way

### Use Python from the source checkout

Windows 10/11, Python 3.10+, Google Chrome, and access to the intended Checkpoint Exam are required. From PowerShell:

```powershell
git clone https://github.com/ahmedmostafatech/ccna-checkpoint-solver.git
cd ccna-checkpoint-solver
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Launch the desktop app with:

```powershell
.\.venv\Scripts\python.exe gui.py
```

You can run the terminal solver directly instead:

```powershell
.\.venv\Scripts\python.exe -u solve_now.py
```

The `-u` option streams output as the runner works. `ACTION`, `[Q#]`, `MANUAL`, `UNMATCHED`, and `PAUSED` messages explain the current state. A question that cannot be handled safely is left for you to complete.

![PowerShell source setup, Chrome CDP launch, direct solver run, and review command](docs/images/terminal-fallback.png)

### Build the packaged app

From a source checkout with PowerShell and Python installed:

```powershell
.\build_exe.ps1
```

The onedir GUI is written to `dist\CCNA Checkpoint Solver\CCNA Checkpoint Solver.exe`; the matching console solver and its runtime files live under the adjacent `solver\` folder. Share or copy the complete onedir folder, not only the GUI executable.

## Chrome connection on port 9222

The GUI can open Chrome with the required debugging port. To start Chrome manually from PowerShell, close regular Chrome windows first and run:

```powershell
Start-Process "chrome.exe" "--remote-debugging-port=9222 --user-data-dir=C:\temp\chrome_debug https://www.netacad.com"
```

Sign in, open the intended **Checkpoint Exam**, and verify that Chrome DevTools Protocol responds:

```powershell
Invoke-RestMethod http://localhost:9222/json/version
```

The response includes fields such as `Browser`, `Protocol-Version`, and `webSocketDebuggerUrl`.

![Manual Chrome CDP command and port 9222 check](docs/images/terminal-cdp.png)

`C:\temp\chrome_debug` is a local browser profile for this session. Never commit browser profiles, cookies, account data, or credentials.

## Review before final Submit

Open `runtime/unmatched.json` from the GUI toolbar or in your editor. Return to every question listed there, especially image, topology, ordering, matching, and drag-and-drop items. Read `runtime/results.log` for a compact event trail. Verify that Chrome still shows the intended Checkpoint Exam and inspect every selection before using the page's final Submit control.

![Manual review example with a reminder to complete uncertain questions and submit yourself](docs/images/exam-review.png)

## Offline self-check

Check that the answer bank loads and the matcher resolves all prompts without connecting to Chrome:

```powershell
.\.venv\Scripts\python.exe solve_now.py --verify
```

A successful result reports **213/213 prompts re-matched**. This check verifies loading and prompt matching; it does not prove answer accuracy or validate the live NetAcad interface.

## Project structure

```text
ccna-checkpoint-solver/
├── gui.py                     # CustomTkinter desktop launcher
├── solve_now.py               # iframe-aware live runner and offline check entry
├── solver.py                  # reusable solver and verifier
├── build_exe.ps1              # Windows PyInstaller onedir build
├── build_answers.py           # answer-bank builder
├── data/answers.json          # consolidated 213-question bank
├── audits/                    # coverage reports
├── docs/
│   ├── GUIDE.pdf              # printable workflow guide
│   ├── build_guide.py         # PDF generator and layout checks
│   ├── build_visuals.py       # privacy-safe SVG mockups and diagrams
│   ├── render_images.py       # PNG render and SVG text-bound checks
│   └── images/                # README/PDF visuals
├── runtime/                   # generated results.log and unmatched.json
├── sources/                   # optional local HTML inputs
├── requirements.txt
└── README.md
```

Generated files under `runtime/`, build outputs, virtual environments, and browser session data stay local and are excluded from Git.

## Refresh the visuals and printable guide

Illustrations use fabricated example text and contain no account or exam captures. Regenerate and check them, then rebuild the PDF:

```powershell
.\.venv\Scripts\python.exe docs/build_visuals.py
.\.venv\Scripts\python.exe docs/render_images.py
.\.venv\Scripts\python.exe docs/build_guide.py
```

The renderer checks SVG text bounds and overlaps. The PDF build checks embedded images, page overflow, clipping, and footer clearance.

## Troubleshooting

**Chrome CDP is offline:** close all Chrome windows, reopen Chrome on port 9222, and check `http://localhost:9222/json/version`. Confirm that the GUI reports Chrome as online.

**No Checkpoint Exam is found:** keep the NetAcad launch tab open in the Chrome instance started with CDP. Navigate to the intended exam and wait for the `authoring-resources` iframe to load before starting the solver.

**The solver pauses or records unmatched questions:** read the live log and `runtime/unmatched.json`, then complete the listed items manually. The solver stops when its page, iframe, or control checks do not pass.

## Responsible use

Keep NetAcad credentials and browser state private. Follow your institution's assessment rules. This repository contains an offline answer bank and automation code; use it for study and review, verify the displayed exam and selected answers, and make the final submission yourself.
