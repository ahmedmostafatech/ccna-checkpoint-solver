# CCNA Checkpoint Solver

A Playwright based helper for the **Cisco NetAcad CCNA 2 v7 Switching, Routing, and Wireless Essentials (SRWE)** Checkpoint Exams. It combines the three local answer banks for Modules **7–9, 10–13, and 14–16** (213 questions), matches the visible question with `rapidfuzz`, and works through the NetAcad `authoring-resources` iframe over Chrome DevTools Protocol (CDP).

The runner waits **3–6 seconds** before each question Submit. Every interaction is guarded by the original `page.url`, its `view=` value, the `authoring-resources` iframe, and visible Checkpoint Exam text. Questions without MCQ options or a usable matching map are logged for manual review. Image questions that also have text options can still be matched automatically; review their diagrams and selected answers yourself.

> **Use this as a study and review aid.** Check every answer in NetAcad yourself and submit only when the page and your selections are correct.
>
> **ملاحظة سريعة:** لو السؤال فيه صورة أو سحب وإفلات، سيظهر في `runtime/unmatched.json` ويفضل تراجعه يدويًا قبل الإرسال.

## What the project does

- Loads the consolidated answer bank from `data/answers.json`.
- Matches question text with `rapidfuzz` and selects visible MCQ answers.
- Handles Adapt Learning content inside the `authoring-resources` iframe.
- Supports matching questions when a stored `matching_map` is available.
- Uses a safe `page.url` / `view=` guard before and after each click.
- Prints progress such as `[Q1]`, `ACTION option`, `ACTION submit`, and `Skip Question`.
- Writes questions that need attention to `runtime/unmatched.json` and a run summary to `runtime/results.log`.
- Leaves the final Submit page in Chrome so you can inspect the complete attempt.

## Prerequisites

- Windows 10/11 with PowerShell.
- Python **3.10 or newer**.
- Google Chrome signed in to your NetAcad account.
- A NetAcad Checkpoint Exam already available to you.
- Playwright and the packages listed in `requirements.txt`.

## Download the repository

### Option A: Git

```powershell
git clone https://github.com/ahmedmostafatech/ccna-checkpoint-solver.git
cd ccna-checkpoint-solver
```

### Option B: GitHub ZIP on Windows

1. Open `https://github.com/ahmedmostafatech/ccna-checkpoint-solver` in Chrome.
2. Select **Code** and then **Download ZIP**.
3. Open the downloaded ZIP in File Explorer.
4. Select **Extract all**, choose a working folder such as `D:\Coding\Scripts`, and extract it.
5. Open the extracted `ccna-checkpoint-solver` folder in PowerShell or VS Code.

Do not run the scripts from inside the ZIP preview. Extract the complete folder first.

## Set up Python

From the repository folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation for the current user, run this once in a PowerShell window you control and then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Install the Playwright browser binary if this machine has not used Playwright before:

```powershell
playwright install chromium
```

You can also call the project interpreter directly without activating the environment:

```powershell
.\.venv\Scripts\python.exe --version
```

![Download and environment setup in PowerShell](docs/images/terminal-setup.svg)

## Start Chrome with CDP on port 9222

Close normal Chrome windows first so the new process uses the requested profile. Then run this exact PowerShell command:

```powershell
Start-Process "chrome.exe" "--remote-debugging-port=9222 --user-data-dir=C:\temp\chrome_debug https://www.netacad.com"
```

Sign in, open the intended **Checkpoint Exam**, and leave that exam tab active. Verify that CDP is live in another PowerShell window:

```powershell
Invoke-RestMethod http://localhost:9222/json/version
```

A working response contains fields such as `Browser`, `Protocol-Version`, and `webSocketDebuggerUrl`. You can also open `http://localhost:9222/json/version` in Chrome and confirm it returns JSON.

The `C:\temp\chrome_debug` profile is only for this debugging session. It is excluded from version control; never commit browser profiles, cookies, tokens, or account data.

![Chrome CDP launch and version check](docs/images/terminal-cdp.svg)

## Desktop GUI

Launch the dark CustomTkinter interface after installing requirements:

```powershell
.\.venv\Scripts\python.exe gui.py
```

Use **Setup Environment** to install requirements and Playwright Chromium, **Open Chrome (Port 9222)** to launch NetAcad, and **Start / Stop Solver** to control the solver with live highlighted logs. The status row shows the environment, Chrome connection, and answer-bank count. **Open unmatched.json** opens the manual review list.

Build the Windows onedir application with `.\build_exe.ps1`. Launch `dist\CCNA Checkpoint Solver\CCNA Checkpoint Solver.exe` and keep its entire folder together, including the bundled `solver` folder. Python is not required to launch the packaged application.

## Run the solver

With Chrome still open on the Checkpoint Exam:

```powershell
.\.venv\Scripts\python.exe solve_now.py
```

You should see output similar to:

```text
GUARD initial page URL=https://www.netacad.com/... view=launch
[Q1] score=100.0 selected=1
ACTION option: <button> ... frame=...authoring-resources...
ACTION submit: <button> ...
[Q2] score=96.4 selected=2
...
[Q33] MANUAL (image/drag-and-drop/no MCQ options)
ACTION skip-question: <button> ... text='Skip Question'
processed=33 matched=31 unmatched=2; iframe-only run
```

The exact scores and question numbers depend on the exam copy and the current answer bank. The runner waits 3–6 seconds before Submit, stops if the URL or iframe leaves the original exam, and never clicks through an overlay. When a question cannot be answered safely, it records the reason and uses the exact **Skip Question** control when available.

![Illustrated solver run with question progress](docs/images/terminal-run.svg)

![Solver architecture and guarded workflow](docs/images/workflow.svg)

Before the final Submit:

1. Open `runtime/unmatched.json` and review every question marked `image_or_drag_drop_or_no_options`, `matching_not_solved`, or `unmatched_or_not_selected`.
2. Return to each skipped question in NetAcad and answer image, topology, ordering, matching, and drag-and-drop items manually.
3. Review all selected options in the exam UI.
4. Submit only after the page shows the expected exam and every manual item is complete.

`runtime/results.log` contains the compact event history. `runtime/unmatched.json` is a generated local file and is ignored by Git.

![Manual review before the final Submit](docs/images/exam-review.svg)

For the complete printable walkthrough, open [docs/GUIDE.pdf](docs/GUIDE.pdf).

## Offline self-check

The answer bank and fuzzy matcher can be checked without Chrome or NetAcad:

```powershell
.\.venv\Scripts\python.exe solve_now.py --verify
```

A successful check ends with:

```text
RESULT: PASS - answers.json loads and the matcher resolves every bank prompt.
```

This command checks loading and prompt matching; it does not prove the answers are correct or validate the live NetAcad UI. It does not open a browser or click anything.

The ready-to-use bank is included. To rebuild it, place the three optional HTML inputs described in [sources/README.md](sources/README.md) under `sources/`, then run:

```powershell
.\.venv\Scripts\python.exe build_answers.py
```

If the source HTML is absent, the builder stops without replacing the included bank. Use `--scrape-missing` only when you intentionally want to fetch the configured public sources. Review regenerated answers against the audit report before replacing the bank.

## Rebuild the visual guide

The terminal and exam visuals are labeled illustrations with example output. They contain no live account data. Raw audit captures stay local under `audits/images/` and are ignored by Git.

```powershell
.\.venv\Scripts\python.exe docs/build_visuals.py
.\.venv\Scripts\python.exe docs/render_images.py
.\.venv\Scripts\python.exe docs/build_guide.py
```

The PDF builder checks image loading, page bounds, code wrapping, and footer clearance with Playwright. The PNG renderer checks SVG text bounds. These are automated layout checks; the images have not been visually inspected.

## Project structure

```text
ccna-checkpoint-solver/
├── solve_now.py             # iframe aware live runner
├── solver.py                # reusable runner and offline verifier
├── build_answers.py         # answer bank builder
├── data/
│   └── answers.json         # consolidated 213 question bank
├── audits/
│   ├── audit_7_9.json
│   ├── audit_10_13.json
│   ├── audit_14_16.json
│   └── audit_report.md
├── docs/
│   ├── GUIDE.pdf            # printable visual guide
│   └── images/              # README/PDF screenshots and diagrams
├── scripts/
│   └── debug/               # retained one off inspection helpers
├── runtime/                 # generated results.log and unmatched.json
├── sources/                 # optional local HTML inputs; see its README
├── requirements.txt
├── .gitignore
└── README.md
```

Generated runtime files (`runtime/unmatched.json`, `runtime/results.log`) remain local. Temporary HTML captures, backup answer banks, Python caches, virtual environments, and Chrome debug profiles are excluded from Git.

## Troubleshooting

### `ERROR CDP` or port 9222 is refused

Close every Chrome window and run the `Start-Process` command again. Confirm that `C:\temp\chrome_debug` is writable and that `Invoke-RestMethod http://localhost:9222/json/version` returns JSON. A corporate policy or another process may already be using port 9222; check with:

```powershell
Get-NetTCPConnection -LocalPort 9222 -ErrorAction SilentlyContinue
```

### `NetAcad tab not found`

The solver only attaches to a tab whose URL contains `netacad.com`. Keep the exam tab open in the same Chrome process started with `--remote-debugging-port=9222`.

### `initial tab is not a Checkpoint Exam view URL`

Navigate to the actual Checkpoint Exam launch page before running the script. The URL must include a launch view and a `view=` value. A course overview, dashboard, or practice page is not enough.

### `authoring-resources iframe not found` / exam context stopped

Wait for the exam content to finish loading, then run the command again. Do not switch tabs or navigate while the solver is processing a question. The guard stops intentionally if the iframe or page URL changes.

### `selected=0`, `UNMATCHED`, or `Skip Question unavailable`

The visible wording may differ from the local bank, the answer may be represented by an image or drag and drop, or the question may still be loading. Read the reason in `runtime/unmatched.json`, answer that item manually, and continue from the exam UI. Never force a click through a disabled control.

### The command finishes early

Check `runtime/results.log` for the last action and inspect `runtime/unmatched.json`. The runner pauses when Submit is disabled, the next question does not appear, or a safety guard fails. Refreshing the exam can lose the current state, so review the page before retrying.

## Responsible use

Keep NetAcad credentials and browser session data private. This repository contains an offline answer bank and automation code; follow your institution's assessment rules and use it for study, review, and accessibility support.
