"""Dark desktop launcher for the CCNA Checkpoint Solver."""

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
    for candidate in (
        shutil.which("chrome.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    ):
        if candidate and Path(candidate).is_file():
            return candidate
    return None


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
        self.geometry("900x650")
        self.minsize(720, 500)
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.solver_process: subprocess.Popen[str] | None = None
        self.stop_file: Path | None = None
        self.stop_requested = threading.Event()
        self.busy = False
        self.closing = False
        self.smoke_test = smoke_test
        self.cdp_online = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(self, corner_radius=12)
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="CCNA Checkpoint Solver",
                     font=ctk.CTkFont(size=24, weight="bold")).grid(
                         row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        self.status_badge = ctk.CTkLabel(header, text="READY", corner_radius=10,
                                         fg_color="#176b52", text_color="#e7fff5",
                                         padx=12, pady=5)
        self.status_badge.grid(row=0, column=1, sticky="e", padx=16, pady=(12, 4))
        indicators = ctk.CTkLabel(
            header,
            text=f"{'Packaged app' if FROZEN else '.venv: ' + ('ready' if (APP_DIR / '.venv').is_dir() else 'missing')}"
                 f"     •     Chrome CDP :9222: checking     •     answers.json: {answer_count()}",
            text_color="#aebbd0", anchor="w")
        self.indicator_label = indicators
        indicators.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(2, 12))
        self.update_indicators()

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=1, column=0, sticky="ew", padx=18, pady=6)
        actions.grid_columnconfigure((0, 1, 2), weight=1)
        self.setup_button = ctk.CTkButton(
            actions, text="Setup Environment", height=42, command=self.setup_environment)
        self.setup_button.grid(row=0, column=0, sticky="ew", padx=(0, 7))
        self.chrome_button = ctk.CTkButton(
            actions, text="Open Chrome (Port 9222)", height=42, command=self.open_chrome)
        self.chrome_button.grid(row=0, column=1, sticky="ew", padx=7)
        self.solver_button = ctk.CTkButton(
            actions, text="Start / Stop Solver", height=42, fg_color="#16805d",
            hover_color="#116548", command=self.toggle_solver)
        self.solver_button.grid(row=0, column=2, sticky="ew", padx=(7, 0))

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=2, column=0, sticky="ew", padx=18, pady=(4, 6))
        toolbar.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(toolbar, text="LIVE LOG", text_color="#9eb0ca",
                     font=ctk.CTkFont(size=12, weight="bold")).grid(
                         row=0, column=0, sticky="w")
        ctk.CTkButton(toolbar, text="Clear Log", width=90, command=self.clear_log).grid(
            row=0, column=1, padx=4)
        ctk.CTkButton(toolbar, text="Open unmatched.json", width=150,
                      command=self.open_unmatched).grid(row=0, column=2, padx=4)
        ctk.CTkButton(toolbar, text="Open Folder", width=95,
                      command=self.open_folder).grid(row=0, column=3, padx=4)
        ctk.CTkButton(toolbar, text="Refresh Status", width=110,
                      command=self.refresh_status).grid(row=0, column=4, padx=(4, 0))

        self.log = ctk.CTkTextbox(self, wrap="word", corner_radius=10,
                                  font=ctk.CTkFont(family="Consolas", size=12),
                                  activate_scrollbars=True)
        self.log.grid(row=3, column=0, sticky="nsew", padx=18, pady=(0, 18))
        self.log.tag_config("error", foreground="#ff7b8b")
        self.log.tag_config("success", foreground="#63e6be")
        self.log.tag_config("action", foreground="#72b7ff")
        self.log.tag_config("question", foreground="#ffc857")
        self.write_log("GUI ready. Check Chrome status, then start the solver.", "success")
        self.protocol("WM_DELETE_WINDOW", self.close_window)
        if smoke_test:
            self.withdraw()
        else:
            self.after(100, self.pump_events)
            self.after(250, self.refresh_status)
            self.after(3000, self.periodic_status)

    def write_log(self, message: str, tag: str = "") -> None:
        if self.closing:
            return
        prefix = time.strftime("%H:%M:%S  ")
        self.log.insert("end", prefix + message.rstrip() + "\n", tag)
        self.log.see("end")

    def pump_events(self) -> None:
        if self.closing:
            return
        try:
            while True:
                message, tag = self.events.get_nowait()
                if message.startswith("__status__:"):
                    self.cdp_online = message.endswith("1")
                    self.update_indicators()
                    continue
                if message.startswith("__worker_done__:"):
                    _, name, failed = message.split(":")
                    self.busy = False
                    code = None
                    if name == "solver":
                        code = self.solver_process.poll() if self.solver_process else None
                        self.solver_process = None
                        self.solver_button.configure(text="Start Solver", state="normal",
                                                     fg_color="#16805d", hover_color="#116548")
                    label = "ERROR" if failed == "1" else (
                        "STOPPED" if code == 130 else (
                            f"STOPPED ({code})" if code else "READY"))
                    self.status_badge.configure(text=label,
                                                fg_color="#176b52" if label == "READY" else "#825b20")
                    self.update_indicators()
                    continue
                if message == "__solver_started__":
                    self.solver_button.configure(text="Stop Solver", state="normal",
                                                 fg_color="#a13a49", hover_color="#7d2d39")
                    self.status_badge.configure(text="RUNNING", fg_color="#204d78")
                    continue
                self.write_log(message, tag)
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

    def update_indicators(self) -> None:
        env_label = "Packaged app" if FROZEN else (
            ".venv: ready" if (APP_DIR / ".venv").is_dir() else ".venv: missing")
        cdp_label = "Chrome CDP :9222: online" if self.cdp_online else "Chrome CDP :9222: offline"
        self.indicator_label.configure(
            text=f"{env_label}     •     {cdp_label}     •     answers.json: {answer_count()}")

    def setup_environment(self) -> None:
        self.run_worker("setup", self._setup_environment)

    def _setup_environment(self) -> None:
        self.events.put(("Checking/installing project requirements and CustomTkinter…", "action"))
        if not FROZEN:
            venv_python = APP_DIR / ".venv" / "Scripts" / "python.exe"
            if not venv_python.is_file():
                self._stream_command([sys.executable, "-m", "venv", str(APP_DIR / ".venv")])
            python = [str(venv_python)]
            requirements = APP_DIR / "requirements.txt"
            commands = [python + ["-m", "pip", "install", "-r", str(requirements)],
                        python + ["-m", "pip", "install", "customtkinter"],
                        python + ["-m", "playwright", "install", "chromium"]]
            for command in commands:
                self._stream_command(command, cwd=APP_DIR)
        else:
            py = shutil.which("py") or shutil.which("python")
            if py:
                requirements = RESOURCE_DIR / "requirements.txt"
                base = [py, "-3"] if Path(py).name.lower() == "py.exe" else [py]
                self._stream_command(base + ["-m", "pip", "install", "-r", str(requirements)])
                self._stream_command(base + ["-m", "pip", "install", "customtkinter"])
            else:
                self.events.put(("Python launcher unavailable; bundled GUI/solver dependencies are already present.", "success"))
            solver = self.solver_executable()
            if solver:
                self._stream_command([str(solver), "--install-chromium"])
            else:
                raise RuntimeError("Bundled solver executable is missing.")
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
        command = [executable, *CHROME_ARGS]
        self.events.put(("Launching Chrome with remote debugging on port 9222…", "action"))
        subprocess.Popen(command, cwd=str(Path(executable).parent),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            if cdp_ready():
                self.events.put(("Chrome CDP is ready at localhost:9222.", "success"))
                return
            time.sleep(0.5)
        raise RuntimeError("Chrome launched, but /json/version did not respond within 15 seconds.")

    def solver_executable(self) -> Path | None:
        candidate = APP_DIR / "solver" / "solve_now.exe"
        return candidate if candidate.is_file() else None

    def toggle_solver(self) -> None:
        if self.solver_process and self.solver_process.poll() is None:
            self.events.put(("Stopping solver…", "action"))
            self.request_solver_stop(self.solver_process)
            self.solver_button.configure(text="Stopping…", state="disabled")
            return
        if self.busy:
            self.events.put(("Another task is already running.", "error"))
            return
        self.stop_requested.clear()
        self.solver_button.configure(text="Starting…", state="disabled")
        self.run_worker("solver", self._start_solver)

    def _start_solver(self) -> None:
        env = os.environ.copy()
        if self.stop_requested.is_set():
            return
        RUNTIME.mkdir(parents=True, exist_ok=True)
        self.stop_file = RUNTIME / f"solver-stop-{uuid.uuid4().hex}.json"
        env["CCNA_SOLVER_RUNTIME"] = str(RUNTIME)
        env["CCNA_SOLVER_STOP_FILE"] = str(self.stop_file)
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        if FROZEN:
            exe = self.solver_executable()
            if not exe:
                raise RuntimeError("Bundled solver/solve_now.exe was not found beside the GUI.")
            command = [str(exe)]
            cwd = APP_DIR
        else:
            venv_python = APP_DIR / ".venv" / "Scripts" / "python.exe"
            command = [str(venv_python) if venv_python.is_file() else sys.executable,
                       "-u", str(APP_DIR / "solve_now.py")]
            cwd = APP_DIR
        self.events.put(("Starting solver…", "action"))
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
                self.events.put((line.rstrip(), self.log_tag(line)))
            code = proc.wait()
            self.events.put((f"Solver exited with code {code}.", "success" if code == 0 else "error"))
        finally:
            self.stop_file.unlink(missing_ok=True)

    @staticmethod
    def log_tag(line: str) -> str:
        lower = line.lower()
        if "error" in lower or "stop:" in lower or "paused:" in lower:
            return "error"
        if "action" in lower or "guard" in lower:
            return "action"
        if "[q" in lower or "manual" in lower or "unmatched" in lower:
            return "question"
        if "processed=" in lower or "ready" in lower:
            return "success"
        return ""

    def run_worker(self, name: str, work) -> None:
        if self.busy:
            self.events.put(("Another task is already running.", "error"))
            return
        self.busy = True
        self.status_badge.configure(text=name.upper(), fg_color="#204d78")

        def target() -> None:
            failed = False
            try:
                work()
            except Exception as exc:
                failed = True
                self.events.put((f"ERROR: {exc}", "error"))
            finally:
                self.events.put((f"__worker_done__:{name}:{int(failed)}", ""))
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
            self.write_log("runtime/unmatched.json has not been created yet.", "question")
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
        app.quit()
        return 0
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
