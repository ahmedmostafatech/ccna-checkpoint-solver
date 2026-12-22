"""Dark, beginner-friendly desktop launcher for the CCNA solver."""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import customtkinter as ctk


FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR)) if FROZEN else APP_DIR
BANK = RESOURCE_DIR / "data" / "answers.json"
RUNTIME = APP_DIR / "runtime"
PORT_URL = "http://127.0.0.1:9222/json/version"
CHROME_ARGS = [
    "--remote-debugging-port=9222",
    r"--user-data-dir=C:\temp\chrome_debug",
    "https://www.netacad.com",
]
TOTAL_QUESTIONS = 213


def answer_count() -> int:
    try:
        bank = json.loads(BANK.read_text(encoding="utf-8"))
        if isinstance(bank.get("questions"), list):
            return len(bank["questions"])
        return sum(len(exam.get("questions", []))
                   for exam in bank.get("exams", {}).values())
    except (OSError, ValueError, AttributeError):
        return 0


def chrome_executable() -> str | None:
    candidates = (
        shutil.which("chrome.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    )
    return next((path for path in candidates if path and Path(path).is_file()), None)


def cdp_ready() -> bool:
    try:
        with urllib.request.urlopen(PORT_URL, timeout=0.6) as response:
            return response.status == 200 and bool(json.loads(response.read()))
    except (OSError, ValueError, urllib.error.URLError):
        return False


class SolverGUI(ctk.CTk):
    def __init__(self, smoke_test: bool = False) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title("CCNA Checkpoint Solver")
        self.geometry("960x800")
        self.minsize(780, 660)
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.solver_process: subprocess.Popen[str] | None = None
        self.stop_file: Path | None = None
        self.stop_requested = threading.Event()
        self.busy = False
        self.closing = False
        self.smoke_test = smoke_test
        self.cdp_online = False
        self.solver_running = False
        self.solver_exit_code = 0
        self.last_status = "READY"
        self.processed: set[int] = set()
        self.matched: set[int] = set()
        self.unmatched: set[int] = set()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)
        self._build_header()
        self._build_status_strip()
        self._build_steps()
        self._build_progress()
        self._build_log()
        self._build_toolbar()
        self._apply_status()
        self.protocol("WM_DELETE_WINDOW", self.close_window)
        if not smoke_test:
            self.after(100, self.pump_events)
            self.after(250, self.refresh_status)
            self.after(5000, self.periodic_status)

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(22, 12))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="CCNA Checkpoint Solver",
                     font=ctk.CTkFont(size=27, weight="bold"),
                     anchor="w").grid(row=0, column=0, sticky="w")
        self.status_badge = ctk.CTkLabel(
            header, text="READY", corner_radius=16, fg_color="#176b52",
            text_color="#e8fff5", padx=15, pady=6,
            font=ctk.CTkFont(size=12, weight="bold"))
        self.status_badge.grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 0))
        ctk.CTkLabel(header, text="CCNA 2 SRWE  •  Modules 7–16",
                     text_color="#aab8ca", font=ctk.CTkFont(size=13),
                     anchor="w").grid(row=1, column=0, sticky="w", pady=(3, 0))

    def _build_status_strip(self) -> None:
        strip = ctk.CTkFrame(self, fg_color="transparent")
        strip.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 16))
        strip.grid_columnconfigure((0, 1, 2), weight=1, uniform="status")
        cards = [ctk.CTkFrame(strip, corner_radius=10, fg_color="#182231")
                 for _ in range(3)]
        for index, card in enumerate(cards):
            card.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 5,
                                                               0 if index == 2 else 5))
            card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(cards[0], text="MODE", text_color="#8494aa",
                     font=ctk.CTkFont(size=10, weight="bold")).grid(
                         row=0, column=0, sticky="w", padx=13, pady=(10, 2))
        self.mode_value = ctk.CTkLabel(
            cards[0], text="Packaged (.exe)" if FROZEN else "Source (.venv)",
            font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
        self.mode_value.grid(row=1, column=0, sticky="w", padx=13, pady=(0, 10))
        ctk.CTkLabel(cards[1], text="CHROME CDP :9222", text_color="#8494aa",
                     font=ctk.CTkFont(size=10, weight="bold")).grid(
                         row=0, column=0, sticky="w", padx=13, pady=(10, 2))
        self.chrome_value = ctk.CTkLabel(cards[1], text="●  Offline",
                                         text_color="#ff7b8b",
                                         font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
        self.chrome_value.grid(row=1, column=0, sticky="w", padx=13, pady=(0, 10))
        ctk.CTkLabel(cards[2], text="QUESTION BANK", text_color="#8494aa",
                     font=ctk.CTkFont(size=10, weight="bold")).grid(
                         row=0, column=0, sticky="w", padx=13, pady=(10, 2))
        ctk.CTkLabel(cards[2], text=f"{answer_count()} questions loaded",
                     font=ctk.CTkFont(size=13, weight="bold"), anchor="w").grid(
                         row=1, column=0, sticky="w", padx=13, pady=(0, 10))

    def _build_steps(self) -> None:
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 15))
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="step")
        self.setup_button = self._step_card(
            row, 0, "1", "Setup", "Setup Environment", "Installs Python & Playwright",
            self.setup_environment)
        self.chrome_button = self._step_card(
            row, 1, "2", "Browser", "Open Chrome (9222)", "Opens NetAcad for login",
            self.open_chrome)
        self.solver_button = self._step_card(
            row, 2, "3", "Solve", "Start Solver", "Auto-solves active exam",
            self.toggle_solver, primary=True)
        if FROZEN:
            self.setup_button.configure(text="Included", state="disabled",
                                        fg_color="#283343", text_color="#8290a3",
                                        hover=False)

    @staticmethod
    def _step_card(parent, column: int, number: str, heading: str,
                   button_text: str, hint: str, command, primary: bool = False):
        card = ctk.CTkFrame(parent, corner_radius=12, fg_color="#182231")
        card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 5,
                                                              0 if column == 2 else 5))
        card.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=(11, 5))
        top.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(top, text=number, width=23, height=23, corner_radius=12,
                     fg_color="#24405b", text_color="#b9d8ff",
                     font=ctk.CTkFont(size=12, weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(top, text=heading.upper(), text_color="#93a4ba",
                     font=ctk.CTkFont(size=11, weight="bold")).grid(
                         row=0, column=1, sticky="w", padx=8)
        button = ctk.CTkButton(
            card, text=button_text, height=37, command=command,
            fg_color="#15805e" if primary else "#263649",
            hover_color="#116b4e" if primary else "#32475f",
            font=ctk.CTkFont(size=12, weight="bold"))
        button.grid(row=1, column=0, sticky="ew", padx=12, pady=(3, 4))
        ctk.CTkLabel(card, text=hint, text_color="#91a0b3",
                     font=ctk.CTkFont(size=10), anchor="center").grid(
                         row=2, column=0, sticky="ew", padx=8, pady=(0, 10))
        return button

    def _build_progress(self) -> None:
        panel = ctk.CTkFrame(self, corner_radius=11, fg_color="#182231")
        panel.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 12))
        panel.grid_columnconfigure(0, weight=1)
        counts = ctk.CTkFrame(panel, fg_color="transparent")
        counts.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 3))
        counts.grid_columnconfigure((0, 1, 2), weight=1, uniform="counter")
        self.processed_label = self._counter(counts, 0, "PROCESSED")
        self.matched_label = self._counter(counts, 1, "MATCHED")
        self.unmatched_label = self._counter(counts, 2, "UNMATCHED / SKIPPED")
        self.progress_bar = ctk.CTkProgressBar(panel, height=6, corner_radius=4,
                                               progress_color="#28b98a",
                                               fg_color="#2a3546", mode="determinate")
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=14, pady=(5, 11))
        self.progress_bar.set(0)

    @staticmethod
    def _counter(parent, column: int, title: str):
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        cell.grid(row=0, column=column, sticky="w")
        ctk.CTkLabel(cell, text=title, text_color="#8494aa",
                     font=ctk.CTkFont(size=9, weight="bold")).grid(row=0, column=0, sticky="w")
        value = ctk.CTkLabel(cell, text="0", font=ctk.CTkFont(size=16, weight="bold"))
        value.grid(row=1, column=0, sticky="w", pady=(1, 0))
        return value

    def _build_log(self) -> None:
        heading = ctk.CTkFrame(self, fg_color="transparent")
        heading.grid(row=4, column=0, sticky="ew", padx=24, pady=(0, 6))
        ctk.CTkLabel(heading, text="LIVE ACTIVITY", text_color="#aebbd0",
                     font=ctk.CTkFont(size=11, weight="bold")).pack(side="left")
        ctk.CTkLabel(heading, text="Solver output appears here",
                     text_color="#748398", font=ctk.CTkFont(size=10)).pack(side="right")
        self.log = ctk.CTkTextbox(
            self, wrap="word", corner_radius=10, fg_color="#101720",
            font=ctk.CTkFont(family="Consolas", size=11), activate_scrollbars=True)
        self.log.grid(row=5, column=0, sticky="nsew", padx=24, pady=(0, 9))
        self.log.tag_config("error", foreground="#ff7b8b")
        self.log.tag_config("success", foreground="#63e6be")
        self.log.tag_config("action", foreground="#72b7ff")
        self.log.tag_config("question", foreground="#ffc857")
        self.log.tag_config("muted", foreground="#8b9ab0")
        self.write_log("Ready. Follow steps 1, 2, and 3 to start.", "success")

    def _build_toolbar(self) -> None:
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=6, column=0, sticky="ew", padx=24, pady=(0, 16))
        toolbar.grid_columnconfigure(0, weight=1)
        actions = (
            ("Clear Log", 84, self.clear_log),
            ("Open unmatched.json", 148, self.open_unmatched),
            ("Open Folder", 92, self.open_folder),
            ("Refresh Status", 105, self.refresh_status),
        )
        for column, (label, width, command) in enumerate(actions, start=1):
            ctk.CTkButton(toolbar, text=label, width=width, height=29, command=command,
                          fg_color="transparent", hover_color="#263343",
                          border_width=1, border_color="#354255", text_color="#aab8cb",
                          font=ctk.CTkFont(size=10)).grid(row=0, column=column, padx=(6, 0))

    def _apply_status(self) -> None:
        if self.solver_running:
            label, color = "RUNNING", "#234c76"
        elif self.last_status == "ERROR":
            label, color = "ERROR", "#873b47"
        elif self.last_status == "STOPPED":
            label, color = "STOPPED", "#765522"
        elif not self.cdp_online:
            label, color = "CHROME OFFLINE", "#765522"
        else:
            label, color = "READY", "#176b52"
        self.status_badge.configure(text=label, fg_color=color)

    def _set_cdp(self, online: bool) -> None:
        self.cdp_online = online
        self.chrome_value.configure(
            text="●  Online" if online else "●  Offline",
            text_color="#63e6be" if online else "#ff7b8b")
        self._apply_status()

    def _refresh_counters(self) -> None:
        self.processed_label.configure(text=str(len(self.processed)))
        self.matched_label.configure(text=str(len(self.matched)))
        self.unmatched_label.configure(text=str(len(self.unmatched)))
        self.progress_bar.set(min(len(self.processed) / max(answer_count(), 1), 1.0))

    def _record_solver_line(self, line: str) -> None:
        self.write_log(line, self.log_tag(line))
        import re

        match = re.search(r"\[Q(\d+)\]", line)
        if not match:
            if line.startswith("processed="):
                values = re.search(r"processed=(\d+) matched=(\d+) unmatched=(\d+)", line)
                if values:
                    processed, matched, unmatched = map(int, values.groups())
                    self.processed = set(range(1, processed + 1))
                    self.matched = set(range(1, matched + 1))
                    self.unmatched = set(range(1, unmatched + 1))
                    self._refresh_counters()
            return
        number = int(match.group(1))
        self.processed.add(number)
        upper = line.upper()
        if "UNMATCHED" in upper or "MANUAL" in upper or "SKIP" in upper:
            self.unmatched.add(number)
            self.matched.discard(number)
        elif "SCORE=" in upper or "MATCHING" in upper:
            self.matched.add(number)
            self.unmatched.discard(number)
        self._refresh_counters()

    def write_log(self, message: str, tag: str = "") -> None:
        if self.closing:
            return
        self.log.insert("end", time.strftime("%H:%M:%S  ") + message.rstrip() + "\n", tag)
        self.log.see("end")

    def pump_events(self) -> None:
        if self.closing:
            return
        try:
            while True:
                message, tag = self.events.get_nowait()
                if message.startswith("__status__:"):
                    self._set_cdp(message.endswith("1"))
                    continue
                if message.startswith("__worker_done__:"):
                    _, name, failed, code_text = message.split(":")
                    self.busy = False
                    if name == "solver":
                        self.solver_running = False
                        self.solver_process = None
                        self.solver_button.configure(text="Start Solver", state="normal",
                                                     fg_color="#15805e", hover_color="#116b4e")
                        code = int(code_text)
                        self.last_status = "ERROR" if failed == "1" or code not in (0, 130) else (
                            "STOPPED" if code == 130 else "READY")
                    elif failed == "1":
                        self.last_status = "ERROR"
                    self._apply_status()
                    continue
                if message == "__solver_started__":
                    self.solver_running = True
                    self.last_status = "READY"
                    self.solver_button.configure(text="Stop Solver", state="normal",
                                                 fg_color="#a33c4c", hover_color="#82313f")
                    self._apply_status()
                    continue
                self._record_solver_line(message) if tag == "solver" else self.write_log(message, tag)
        except queue.Empty:
            pass
        self.after(100, self.pump_events)

    def periodic_status(self) -> None:
        if self.closing:
            return
        self.refresh_status()
        self.after(5000, self.periodic_status)

    def refresh_status(self) -> None:
        def check() -> None:
            ready = cdp_ready()
            self.events.put(("__status__:" + ("1" if ready else "0"), ""))
        threading.Thread(target=check, daemon=True).start()

    def setup_environment(self) -> None:
        if FROZEN:
            self.write_log("Python and solver dependencies are included in this packaged app.", "muted")
            return
        self.run_worker("setup", self._setup_environment)

    def _setup_environment(self) -> None:
        self.events.put(("Checking/installing project requirements and CustomTkinter...", "action"))
        venv_python = APP_DIR / ".venv" / "Scripts" / "python.exe"
        if not venv_python.is_file():
            self._stream_command([sys.executable, "-m", "venv", str(APP_DIR / ".venv")])
        commands = [
            [str(venv_python), "-m", "pip", "install", "-r", str(APP_DIR / "requirements.txt")],
            [str(venv_python), "-m", "pip", "install", "customtkinter"],
            [str(venv_python), "-m", "playwright", "install", "chromium"],
        ]
        for command in commands:
            self._stream_command(command, cwd=APP_DIR)
        self.events.put(("Environment setup completed.", "success"))

    def _stream_command(self, command: list[str], cwd: Path | None = None) -> None:
        self.events.put(("$ " + subprocess.list2cmdline(command), "action"))
        proc = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                errors="replace", bufsize=1,
                                creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0))
        assert proc.stdout is not None
        for line in proc.stdout:
            self.events.put((line.rstrip(), self.log_tag(line)))
        code = proc.wait()
        if code:
            raise RuntimeError(f"Command failed with exit code {code}: {command[0]}")

    def open_chrome(self) -> None:
        self.run_worker("chrome", self._open_chrome)

    def _open_chrome(self) -> None:
        executable = chrome_executable()
        if not executable:
            raise RuntimeError("chrome.exe was not found. Install Chrome or add it to PATH.")
        self.events.put(("Launching Chrome with remote debugging on port 9222...", "action"))
        subprocess.Popen([executable, *CHROME_ARGS], cwd=str(Path(executable).parent),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            if cdp_ready():
                self.events.put(("Chrome CDP is ready at localhost:9222.", "success"))
                self.events.put(("__status__:1", ""))
                return
            time.sleep(0.5)
        raise RuntimeError("Chrome launched, but /json/version did not respond within 15 seconds.")

    def solver_executable(self) -> Path | None:
        candidate = APP_DIR / "solver" / "solve_now.exe"
        return candidate if candidate.is_file() else None

    def toggle_solver(self) -> None:
        if self.solver_process and self.solver_process.poll() is None:
            self.events.put(("Stop requested; waiting for a safe shutdown...", "action"))
            self.request_solver_stop(self.solver_process)
            self.solver_button.configure(text="Stopping...", state="disabled",
                                         fg_color="#765522")
            return
        if self.busy:
            self.events.put(("Another task is already running.", "error"))
            return
        self.stop_requested.clear()
        self.processed.clear()
        self.matched.clear()
        self.unmatched.clear()
        self.solver_exit_code = 0
        self._refresh_counters()
        self.solver_button.configure(text="Starting...", state="disabled")
        self.run_worker("solver", self._start_solver)

    def _start_solver(self) -> None:
        if self.stop_requested.is_set():
            return
        RUNTIME.mkdir(parents=True, exist_ok=True)
        self.stop_file = RUNTIME / f"solver-stop-{uuid.uuid4().hex}.json"
        env = os.environ.copy()
        env["CCNA_SOLVER_RUNTIME"] = str(RUNTIME)
        env["CCNA_SOLVER_STOP_FILE"] = str(self.stop_file)
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        if FROZEN:
            executable = self.solver_executable()
            if not executable:
                self.stop_file.unlink(missing_ok=True)
                raise RuntimeError("Bundled solver executable is missing from the app folder.")
            command, cwd = [str(executable)], APP_DIR
        else:
            venv_python = APP_DIR / ".venv" / "Scripts" / "python.exe"
            command = [str(venv_python) if venv_python.is_file() else sys.executable,
                       "-u", str(APP_DIR / "solve_now.py")]
            cwd = APP_DIR
        self.events.put(("Starting solver...", "action"))
        try:
            proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                    errors="replace", bufsize=1,
                                    creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0))
            self.solver_process = proc
            if self.stop_requested.is_set():
                self.request_solver_stop(proc)
            self.events.put(("__solver_started__", ""))
            assert proc.stdout is not None
            for line in proc.stdout:
                self.events.put((line.rstrip(), "solver"))
            code = proc.wait()
            self.solver_exit_code = code
            self.events.put((f"Solver exited with code {code}.", "success" if code == 0 else "error"))
        finally:
            self.stop_file.unlink(missing_ok=True)

    @staticmethod
    def log_tag(line: str) -> str:
        upper = line.upper()
        if "ERROR" in upper or "TRACEBACK" in upper:
            return "error"
        if "PAUSED" in upper or "STOP:" in upper:
            return "error"
        if "UNMATCHED" in upper or "MANUAL" in upper or "SKIP QUESTION" in upper:
            return "question"
        if "ACTION" in upper or "GUARD" in upper:
            return "action"
        if "PROCESSED=" in upper or "RESULT: PASS" in upper or "READY" in upper:
            return "success"
        if "[Q" in upper:
            return "question"
        return ""

    def run_worker(self, name: str, work) -> None:
        if self.busy:
            self.events.put(("Another task is already running.", "error"))
            return
        self.busy = True
        self.last_status = "READY"
        self._apply_status()

        def target() -> None:
            failed = False
            try:
                work()
            except Exception as exc:
                failed = True
                if name == "solver":
                    self.solver_exit_code = 1
                self.events.put((f"ERROR: {exc}", "error"))
            finally:
                code = self.solver_exit_code if name == "solver" else 0
                self.events.put((f"__worker_done__:{name}:{int(failed)}:{code}", ""))
        threading.Thread(target=target, daemon=(name != "solver")).start()

    def clear_log(self) -> None:
        self.log.delete("1.0", "end")

    def request_solver_stop(self, proc: subprocess.Popen[str]) -> None:
        self.stop_requested.set()
        stop_file = self.stop_file

        def stop() -> None:
            try:
                if proc.poll() is not None:
                    return
                if stop_file is not None:
                    stop_file.write_text("{}", encoding="utf-8")
                proc.wait(timeout=8)
            except (OSError, subprocess.TimeoutExpired):
                if proc.poll() is None:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       creationflags=subprocess.CREATE_NO_WINDOW, check=False)
                    else:
                        proc.kill()
                    proc.wait()
            finally:
                if stop_file is not None:
                    stop_file.unlink(missing_ok=True)
        threading.Thread(target=stop, daemon=False).start()

    def open_unmatched(self) -> None:
        path = RUNTIME / "unmatched.json"
        if not path.exists():
            self.write_log("runtime/unmatched.json has not been created yet.", "muted")
            return
        os.startfile(str(path))

    def open_folder(self) -> None:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        os.startfile(str(APP_DIR))

    def close_window(self) -> None:
        self.closing = True
        self.stop_requested.set()
        if self.solver_process and self.solver_process.poll() is None:
            self.request_solver_stop(self.solver_process)
        self.destroy()


def main() -> int:
    smoke_test = "--smoke-test" in sys.argv[1:]
    app = SolverGUI(smoke_test=smoke_test)
    if smoke_test:
        app.update()
        app.destroy()
        return 0
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
