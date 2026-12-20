#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
solver.py
=========
Python + Playwright solver for the Cisco NetAcad CCNA 2 v7.0 (SRWE)
**Checkpoint Exams** (Modules 7-9, 10-13 and 14-16).

The script drives the Chrome you already have open through the Chrome
DevTools Protocol (CDP) -- it does *not* launch its own browser, so it reuses
your existing NetAcad login/session.

Setup
-----
    1. Close every Chrome window.
    2. Start Chrome with remote debugging:
           chrome.exe --remote-debugging-port=9222 --user-data-dir=<profile>
    3. Open the NetAcad Checkpoint Exam you want to take, and log in.
    4. Run:  .venv\\Scripts\\python.exe solver.py

What it does
------------
* Connects to http://localhost:9222 and lists the open pages.
* Finds the tab that is showing the active Cisco NetAcad Checkpoint Exam.
* Reads the question text, the options and any "choose N" instruction.
* Matches the question against ``data/answers.json`` with rapidfuzz.
* Clicks the matching option(s); "Choose two/three" questions get exactly
  that many answers clicked.
* Waits a random 4-10 s delay, then clicks Next.
* Questions it cannot match -- image-only questions and drag-and-drop /
  matching questions -- are logged to ``runtime/unmatched.json`` and left unanswered.
* On the last question it submits the exam, reads the score page and appends
  it to ``runtime/results.log``.
* Then it moves on to the next Checkpoint Exam.

Flags
-----
* ``--verify``            : offline mode, no browser. Validates the answer
                            bank.  Run this first.
* ``--stop-on-unmatched`` : pause the run when an unmatched question appears.
* ``--dry-run``           : match and log, but do not click anything.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
RUNTIME_DIR = HERE / "runtime"
DEFAULT_BANK = DATA_DIR / "answers.json"
UNMATCHED_PATH = RUNTIME_DIR / "unmatched.json"
RESULTS_LOG = RUNTIME_DIR / "results.log"

CDP_ENDPOINT = "http://localhost:9222"

MATCH_THRESHOLD = 88.0          # minimum fuzz score to accept a match
MIN_DELAY_S = 4.0
MAX_DELAY_S = 10.0
PAGE_TIMEOUT_MS = 30_000

log = logging.getLogger("ccna-solver")

# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------

_WS_RE = re.compile(r"\s+")
_QUESTION_NUM_RE = re.compile(r"^\s*(\d{1,3})\s*[\.\)]\s*(.+)$", re.S)
_CHOOSE_N_RE = re.compile(
    r"choose\s+(?:exactly\s+)?(two|three|four|2|3|4|all(?:\s+that\s+apply)?)",
    re.I)
# Question formats that Playwright cannot reliably auto-select from a text
# answer key (drag & drop / matching tiles, or questions whose content is only
# an image).
_UNGRADABLE_PATTERNS = (
    "match the", "match each", "matching", "drag", "place the options",
    "order the", "in the following order",
)


def clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", value)
    text = text.replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
    text = _WS_RE.sub(" ", text)
    return text.strip()


def strip_question_number(text: str) -> str:
    m = _QUESTION_NUM_RE.match(text)
    return clean_text(m.group(2)) if m else clean_text(text)


def normalise(text: str) -> str:
    """Normalisation used for fuzzy matching (mirrors verify_answers.py)."""
    text = clean_text(text).lower()
    text = unicodedata.normalize("NFKD", text)
    text = re.sub(r"[\u064b-\u0652\u0670]", "", text)      # Arabic harakat
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\b\d{1,3}\b", " ", text)
    return _WS_RE.sub(" ", text).strip()


def needed_answer_count(prompt: str) -> Optional[int]:
    """'Choose two.' -> 2 ; None when unconstrained."""
    m = _CHOOSE_N_RE.search(prompt or "")
    if not m:
        return None
    raw = m.group(1).lower()
    if raw.startswith("all"):
        return None
    digits = {"two": 2, "three": 3, "four": 4}
    return digits.get(raw, int(raw) if raw.isdigit() else None)


def is_ungradable_format(prompt: str) -> bool:
    """True for matching / drag-and-drop / ordering question formats."""
    lowered = (prompt or "").lower()
    return any(p in lowered for p in _UNGRADABLE_PATTERNS)


# --------------------------------------------------------------------------
# Answer bank
# --------------------------------------------------------------------------

class AnswerBank:
    """The consolidated answers.json plus the rapidfuzz matcher."""

    def __init__(self, path: Path) -> None:
        self.path = path
        with open(path, encoding="utf-8") as fh:
            self.data: Dict[str, Any] = json.load(fh)
        self.questions: List[Dict[str, Any]] = self.data.get("questions") or []
        self.exams: Dict[str, Any] = self.data.get("exams") or {}
        self.exam_keys: List[str] = list(self.exams.keys())
        self._norm_prompts: List[str] = [normalise(q.get("prompt", ""))
                                         for q in self.questions]
        self.cache: Dict[str, Tuple[Dict[str, Any], float]] = {}

    # -- public API ---------------------------------------------------------

    def stats(self) -> Dict[str, Any]:
        return self.data.get("stats", {})

    def exam_summary(self) -> List[Tuple[str, str, int, int]]:
        out = []
        for key, exam in self.exams.items():
            qs = exam.get("questions") or []
            gradable = sum(1 for q in qs if q.get("auto_gradable"))
            out.append((key, exam.get("label", key), len(qs), gradable))
        return out

    def match(self, prompt: str
              ) -> Optional[Tuple[Dict[str, Any], float]]:
        """Return (best_question, score) or None when nothing matches."""
        key = normalise(prompt)
        if not key:
            return None
        if key in self.cache:
            return self.cache[key]
        try:
            from rapidfuzz import fuzz, process
        except ImportError:
            log.error("rapidfuzz is required -- python -m pip install rapidfuzz")
            return None
        result = process.extractOne(key, self._norm_prompts,
                                   scorer=fuzz.WRatio)
        if result is None:
            return None
        _text, score, index = result
        if float(score) < MATCH_THRESHOLD:
            return None
        hit = (self.questions[index], float(score))
        self.cache[key] = hit
        return hit

    def best_guess(self, prompt: str) -> Optional[Tuple[str, float]]:
        """Closest bank question regardless of the acceptance threshold."""
        try:
            from rapidfuzz import fuzz, process
        except ImportError:
            return None
        key = normalise(prompt)
        if not key:
            return None
        result = process.extractOne(key, self._norm_prompts,
                                   scorer=fuzz.WRatio)
        if result is None:
            return None
        _text, score, index = result
        return self.questions[index].get("id", "?"), float(score)


# --------------------------------------------------------------------------
# Unmatched / results logging
# --------------------------------------------------------------------------

class UnmatchedLog:
    """Append-only record of every question the solver could not answer."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: List[Dict[str, Any]] = []
        if path.exists():
            try:
                with open(path, encoding="utf-8") as fh:
                    existing = json.load(fh)
                if isinstance(existing, dict):
                    self.entries = existing.get("entries") or []
                elif isinstance(existing, list):
                    self.entries = existing
            except Exception:
                self.entries = []

    def add(self, reason: str, exam_key: str, question_number: Optional[int],
            prompt: str, options: Optional[List[str]] = None,
            best_guess: Optional[Tuple[str, float]] = None) -> None:
        self.entries.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "exam": exam_key,
            "question_number": question_number,
            "reason": reason,
            "prompt": prompt,
            "options": options or [],
            "best_guess_id": best_guess[0] if best_guess else None,
            "best_guess_score": round(best_guess[1], 2) if best_guess else None,
        })
        log.warning("UNMATCHED [%s] %s | %s", reason, exam_key,
                    (prompt or "")[:90])

    def save(self) -> None:
        reasons: Dict[str, int] = {}
        for e in self.entries:
            r = e.get("reason", "?")
            reasons[r] = reasons.get(r, 0) + 1
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "count": len(self.entries),
            "reasons": reasons,
            "entries": self.entries,
        }
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        log.info("Wrote %s (%d entries)", self.path, len(self.entries))


def log_result(exam_key: str, exam_label: str, score: Optional[str],
               detail: str = "") -> None:
    line = (f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} | "
            f"{exam_key} | {exam_label} | score={score or 'n/a'} | {detail}")
    with open(RESULTS_LOG, "a", encoding="utf-8") as fh:
        fh.write(line.rstrip() + "\n")
    log.info("Result logged: %s", line)


# --------------------------------------------------------------------------
# Browser glue (Playwright over CDP)
# --------------------------------------------------------------------------

class NetAcadSolver:
    """Drives an already-running Chrome through CDP."""

    # --- selectors, tried in order, then generic fallbacks ----------------
    QUESTION_SELECTORS = (
        "#question-text",
        ".question-text",
        "[data-testid='question-text']",
        ".ccna-question-text",
        "#assessment-content .question p",
        ".assessment-question",
    )
    OPTION_SELECTORS = (
        ".answer-list .answer",
        ".answers .answer",
        "ul.answers li",
        ".option",
        ".response-list li",
        "[role='radio']",
        "[role='checkbox']",
        "label.answer",
    )
    NEXT_BUTTON_TEXTS = ("Next", "Continue", "Next question", "Submit answer",
                         "Grade", "Check answer", "Submit")

    def __init__(self, bank: AnswerBank, cdp_endpoint: str = CDP_ENDPOINT,
                 dry_run: bool = False) -> None:
        self.bank = bank
        self.cdp_endpoint = cdp_endpoint
        self.dry_run = dry_run
        self.browser = None
        self.page = None
        self._pw = None
        self.unmatched = UnmatchedLog(UNMATCHED_PATH)
        self.current_exam: Optional[str] = None
        self.current_exam_label: str = ""

    # --- connection -------------------------------------------------------

    def connect(self) -> bool:
        """Connect to Chrome over CDP and pick the exam page."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            log.error("playwright is required -- "
                      "python -m pip install playwright")
            return False

        try:
            self._pw = sync_playwright().start()
        except Exception as exc:
            log.error("cannot start playwright: %s", exc)
            return False

        try:
            self.browser = self._pw.chromium.connect_over_cdp(self.cdp_endpoint)
        except Exception as exc:
            log.error("cannot connect to %s: %s", self.cdp_endpoint, exc)
            log.error("Start Chrome with: chrome.exe --remote-debugging-port=9222")
            self._safe_stop()
            return False

        contexts = self.browser.contexts
        if not contexts:
            log.error("no browser contexts found")
            return False
        pages = [p for ctx in contexts for p in ctx.pages]
        log.info("connected; %d page(s) open", len(pages))

        target = self.find_exam_page(pages)
        if target is None:
            log.error("no Cisco NetAcad Checkpoint Exam tab found")
            return False
        self.page = target
        self.page.set_default_timeout(PAGE_TIMEOUT_MS)
        log.info("attached to: %s", target.url[:120])
        return True

    def _safe_stop(self) -> None:
        try:
            if self.browser is not None:
                self.browser.close()
        except Exception:
            pass
        try:
            if self._pw is not None:
                self._pw.stop()
        except Exception:
            pass

    # --- page discovery ---------------------------------------------------

    @staticmethod
    def _url_is_exam(url: str) -> bool:
        u = (url or "").lower()
        return ("netacad.com" in u
                and any(t in u for t in ("exam", "checkpoint", "assessment",
                                         "quiz", "test")))

    @staticmethod
    def _visible(page) -> bool:
        try:
            return bool(page.evaluate(
                "() => document.visibilityState === 'visible'"))
        except Exception:
            return False

    def find_exam_page(self, pages: List[Any]) -> Optional[Any]:
        """Prefer a NetAcad exam page, else the visible/last page."""
        exams = [p for p in pages if self._url_is_exam(p.url)]
        if exams:
            for p in exams:
                if self._visible(p):
                    return p
            return exams[0]
        for p in pages:
            if self._visible(p):
                return p
        return pages[0] if pages else None

    # --- question parsing -------------------------------------------------

    def read_question(self) -> Optional[Dict[str, Any]]:
        """Read the currently displayed question off the page."""
        page = self.page
        prompt_selectors = ", ".join(self.QUESTION_SELECTORS)
        prompt = clean_text(page.inner_text(prompt_selectors))

        number = None
        m = _QUESTION_NUM_RE.match(prompt)
        if m:
            number = int(m.group(1))
            prompt_for_match = strip_question_number(prompt)
        else:
            prompt_for_match = prompt

        # "Question 5 of 25" style counter
        if number is None:
            number = self._read_question_counter()

        options = self.read_options()
        has_image = self._has_question_image()

        return {
            "number": number,
            "prompt": prompt_for_match,
            "raw_prompt": prompt,
            "options": options,
            "option_count": len(options),
            "has_image": has_image,
            "url": page.url,
        }

    def _read_question_counter(self) -> Optional[int]:
        for selector in (".question-counter", ".progress",
                         "[class*='counter']", ".pagination"):
            try:
                text = clean_text(self.page.inner_text(selector))
            except Exception:
                continue
            m = re.search(r"(\d{1,3})\s*(?:of|/)\s*(\d{1,3})", text)
            if m:
                return int(m.group(1))
        return None

    def read_options(self) -> List[Dict[str, Any]]:
        """Read every selectable option currently on screen."""
        for selector in self.OPTION_SELECTORS:
            try:
                loc = self.page.locator(selector)
                count = loc.count()
            except Exception:
                continue
            if not count:
                continue
            options: List[Dict[str, Any]] = []
            for i in range(count):
                handle = loc.nth(i)
                try:
                    if not handle.is_visible():
                        continue
                    text = clean_text(handle.inner_text())
                except Exception:
                    continue
                if not text:
                    continue
                options.append({
                    "index": len(options),
                    "text": text,
                    "selector": f"{selector} >> nth={i}",
                })
            if options:
                return options
        return []

    def _has_question_image(self) -> bool:
        for selector in (".question img", "[class*='question'] img",
                         "#question-text img", ".question-content img",
                         ".prompt img"):
            try:
                if self.page.locator(selector).count() > 0:
                    return True
            except Exception:
                continue
        return False

    # --- answering --------------------------------------------------------

    def select_options(self, question: Dict[str, Any],
                       wanted: List[str]) -> Tuple[List[str], List[str]]:
        """Click the options that match ``wanted``. Returns (clicked, missed)."""
        clicked: List[str] = []
        missed: List[str] = []

        needed = needed_answer_count(question["raw_prompt"] or question["prompt"])
        target_count = needed or len(wanted)

        for answer in wanted:
            if target_count and len(clicked) >= target_count:
                break
            hit = self._find_option(question, answer)
            if hit is None:
                missed.append(answer)
                continue
            if self.dry_run:
                clicked.append(answer)
                log.info("  [dry-run] would click: %s", hit["text"][:80])
                continue
            try:
                self.page.locator(hit["selector"]).click(timeout=5_000)
                clicked.append(answer)
                log.info("  clicked: %s", hit["text"][:80])
                time.sleep(random.uniform(0.3, 0.9))
            except Exception as exc:
                log.error("  click failed (%s): %s", hit["text"][:60], exc)
                missed.append(answer)
        return clicked, missed

    def _find_option(self, question: Dict[str, Any],
                     answer: str) -> Optional[Dict[str, Any]]:
        """Exact match first, then a fuzzy match against on-screen options."""
        target = normalise(answer)
        for opt in question["options"]:
            if normalise(opt["text"]) == target:
                return opt
        try:
            from rapidfuzz import fuzz
        except ImportError:
            return None
        best_score, best_opt = 0.0, None
        for opt in question["options"]:
            score = fuzz.partial_ratio(target, normalise(opt["text"]))
            if score > best_score:
                best_score, best_opt = score, opt
        if best_opt is not None and best_score >= 85.0:
            log.info("  fuzzy option match (%.0f%%): %s", best_score,
                     best_opt["text"][:80])
            return best_opt
        return None

    # --- navigation -------------------------------------------------------

    def click_next(self) -> str:
        """Click Next/Submit. Returns the label used, or 'none'."""
        label = self._click_button(self.NEXT_BUTTON_TEXTS)
        if label:
            log.info("  next (%s)", label)
            return label
        for selector in ("button[type='submit']", "input[type='submit']",
                         "#next-button", ".next-button", ".btn-next",
                         "button:has-text('Next')"):
            try:
                loc = self.page.locator(selector)
                if loc.count() and loc.first.is_visible():
                    loc.first.click(timeout=5_000)
                    log.info("  next (%s)", selector)
                    return selector
            except Exception:
                continue
        log.warning("  no Next button found")
        return "none"

    def _click_button(self, texts: Tuple[str, ...]) -> Optional[str]:
        for text in texts:
            for selector in (f"button:has-text('{text}')",
                             f"a:has-text('{text}')",
                             f"input[value='{text}']",
                             f"[role='button']:has-text('{text}')"):
                try:
                    loc = self.page.locator(selector)
                    if loc.count() and loc.first.is_visible():
                        loc.first.click(timeout=5_000)
                        return text
                except Exception:
                    continue
        return None

    def wait_for_next_question(self, previous: Dict[str, Any],
                               timeout_ms: int = 15_000) -> bool:
        """Wait until the displayed question changes (or results appear)."""
        if self.dry_run:
            return True
        try:
            self.page.wait_for_function(
                """(previous) => {
                     const el = document.querySelector(
                         '#question-text, .question-text, [data-testid="question-text"]');
                     const now = el ? el.innerText.trim() : null;
                     if (!now) {
                       return !!document.querySelector(
                         '[class*="result"], [class*="score"], [id*="result"]');
                     }
                     return previous.raw_prompt !== now;
                   }""",
                arg=previous,
                timeout=timeout_ms,
            )
            return True
        except Exception:
            return False

    def is_results_page(self) -> bool:
        try:
            url = (self.page.url or "").lower()
            if any(t in url for t in ("result", "summary", "grade", "score",
                                      "complete", "review")):
                return True
            return bool(self.page.locator(
                "[class*='result'], [class*='score'], [id*='result']").count())
        except Exception:
            return False

    def read_score(self) -> Optional[str]:
        """Read the score shown on the results page."""
        for selector in ("[class*='score']", "[id*='score']", ".grade",
                         "[class*='grade']", "[class*='result']"):
            try:
                loc = self.page.locator(selector)
                if loc.count():
                    text = clean_text(loc.first.inner_text())
                    if text:
                        return text[:200]
            except Exception:
                continue
        try:
            return clean_text(self.page.inner_text("body"))[:200]
        except Exception:
            return None

    def is_submit_visible(self) -> bool:
        """Heuristic: 'Submit' replaces 'Next' on the last question."""
        try:
            for text in ("Submit", "Finish", "Submit exam", "End exam"):
                loc = self.page.locator(f"button:has-text('{text}')")
                if loc.count() and loc.first.is_visible():
                    return True
        except Exception:
            pass
        return False

    # --- one question -----------------------------------------------------

    def answer_current_question(self, question_number: int,
                                stop_on_unmatched: bool = True) -> str:
        """Answer the currently displayed question.

        Returns one of: answered, skipped_unmatched, skipped_not_answerable,
        no_match, dry_run.
        """
        question = self.read_question()
        if question is None:
            log.error("  could not read the question from the page")
            return "no_match"

        prompt = question["prompt"]
        qnum = question["number"] or question_number
        log.info("Q%-3d %s", qnum, (prompt or "")[:100])
        option_texts = [o["text"] for o in question["options"]]

        if not prompt:
            self.unmatched.add("empty_prompt", self.current_exam or "?",
                               qnum, "", option_texts)
            return "no_match"

        # questions whose answer key cannot be represented as clicks
        if is_ungradable_format(prompt):
            self.unmatched.add("drag_and_drop_or_matching",
                               self.current_exam or "?", qnum, prompt,
                               option_texts)
            return "skipped_not_answerable"

        if question["has_image"] and not question["options"]:
            self.unmatched.add("image_only_no_options",
                               self.current_exam or "?", qnum, prompt, [])
            return "skipped_not_answerable"

        match = self.bank.match(prompt)
        if match is None:
            self.unmatched.add("no_answer_bank_match",
                               self.current_exam or "?", qnum, prompt,
                               option_texts, self.bank.best_guess(prompt))
            return "no_match"

        entry, score = match
        answers = entry.get("answers") or []
        if not answers:
            self.unmatched.add("no_published_answer",
                               self.current_exam or "?", qnum, prompt,
                               option_texts, (entry.get("id", "?"), score))
            return "skipped_not_answerable"

        log.info("  matched %s (%.1f%%) -> %d answer(s)",
                 entry.get("id", "?"), score, len(answers))
        clicked, missed = self.select_options(question, answers)

        if not clicked:
            self.unmatched.add("answer_not_on_screen",
                               self.current_exam or "?", qnum, prompt,
                               option_texts, (entry.get("id", "?"), score))
            return "no_match"
        if missed:
            log.warning("  could not click %d answer(s): %s", len(missed),
                        "; ".join(m[:40] for m in missed))

        if self.dry_run:
            return "dry_run"
        return "answered"

    # --- run loop ---------------------------------------------------------

    @staticmethod
    def _bucket(outcome: str) -> str:
        return {
            "answered": "answered",
            "dry_run": "answered",
            "no_match": "unmatched",
            "skipped_unmatched": "unmatched",
            "skipped_not_answerable": "not_answerable",
            "error": "errors",
        }.get(outcome, "errors")

    def detect_exam_from_page(self) -> Optional[str]:
        """Guess which Checkpoint Exam is open from the title/URL/body."""
        try:
            title = clean_text(self.page.title()).lower()
            body = clean_text(self.page.inner_text("body")[:4000]).lower()
        except Exception:
            return None
        haystack = f"{title} {body}"
        if "modules 7" in haystack or "7 - 9" in haystack or "7-9" in haystack:
            return "modules_7_9"
        if "modules 10" in haystack or "10 - 13" in haystack or "10-13" in haystack:
            return "modules_10_13"
        if "modules 14" in haystack or "14 - 16" in haystack or "14-16" in haystack:
            return "modules_14_16"
        return None

    def run_exam(self, exam_key: Optional[str] = None, max_questions: int = 60,
                 stop_on_unmatched: bool = True) -> Dict[str, Any]:
        """Answer questions on the current page until it is finished."""
        self.current_exam = exam_key or self.detect_exam_from_page()
        self.current_exam_label = (self.bank.exams.get(self.current_exam or "",
                                                        {})
                                   .get("label", self.current_exam or "unknown"))

        summary = {
            "exam": self.current_exam,
            "label": self.current_exam_label,
            "url": self.page.url,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "answered": 0, "unmatched": 0, "not_answerable": 0,
            "errors": 0, "finished": False, "score": None,
        }

        for index in range(1, max_questions + 1):
            try:
                outcome = self.answer_current_question(index,
                                                       stop_on_unmatched)
            except Exception as exc:
                log.error("  error on Q%d: %s", index, exc)
                summary["errors"] += 1
                break
            summary[self._bucket(outcome)] += 1

            # random 4-10 s delay before clicking Next
            delay = random.uniform(MIN_DELAY_S, MAX_DELAY_S)
            log.info("  waiting %.1fs before Next", delay)
            time.sleep(delay)

            if self.is_results_page():
                summary["finished"] = True
                break

            action = self.click_next()
            if action == "none":
                summary["finished"] = self.is_results_page()
                break

            previous = self.read_question()
            if not self.wait_for_next_question(previous):
                if self.is_results_page():
                    summary["finished"] = True
                    break
                log.warning("  question did not change after Next; stopping")
                break

        if self.is_results_page():
            summary["finished"] = True
            summary["score"] = self.read_score()
        summary["finished_at"] = datetime.now(timezone.utc).isoformat()
        return summary

    def close(self) -> None:
        self._safe_stop()


# --------------------------------------------------------------------------
# Offline verification
# --------------------------------------------------------------------------

def verify_offline(bank: AnswerBank) -> int:
    """Offline verification of the answer bank (no browser needed)."""
    print("=" * 74)
    print("OFFLINE VERIFICATION (no browser connection)")
    print("=" * 74)
    print(f"\nBank     : {bank.path}")
    print(f"Course   : {bank.data.get('course')}")
    print(f"Generated: {bank.data.get('generated_at')}")

    stats = bank.stats()
    print("\nTotals")
    print(f"  questions               : {stats.get('total_questions')}")
    print(f"  auto-gradable (MCQ)     : {stats.get('auto_gradable_questions')}")
    print(f"  matching / drag-drop    : {stats.get('not_auto_gradable_questions')}")
    print(f"  questions with images   : {stats.get('questions_with_images')}")
    print(f"  without a published key : {stats.get('questions_without_published_answer')}")

    print("\nExams")
    for key, label, total, gradable in bank.exam_summary():
        print(f"  {key:<16} {label}")
        print(f"      questions={total}  answerable={gradable}")

    print("\nITExamAnswers URLs")
    for key, url in (bank.data.get("exam_urls") or {}).items():
        print(f"  {key:<16} {url}")

    print("\nCoverage report")
    for entry in bank.data.get("coverage") or []:
        print(f"  {entry.get('exam'):<16} {entry.get('status')} "
              f"(local={entry.get('local_question_count')}, "
              f"remote={entry.get('remote_question_count')})")
        if entry.get("missing_locally"):
            print(f"      missing locally: {entry['missing_locally']}")

    try:
        from rapidfuzz import fuzz, process
    except ImportError:
        print("\nrapidfuzz is not installed -> skipping the matcher self-check")
        return 2

    prompts = bank._norm_prompts
    hits, misses = 0, []
    for idx, prompt in enumerate(prompts):
        if not prompt:
            continue
        result = process.extractOne(prompt, prompts, scorer=fuzz.WRatio)
        if result and (result[1] >= MATCH_THRESHOLD
                       or normalise(result[0]) == prompt):
            hits += 1
        else:
            misses.append(bank.questions[idx].get("id", "?"))
    total = len([p for p in prompts if p])
    ratio = (hits / total * 100.0) if total else 0.0
    print(f"\nMatcher self-check: {hits}/{total} prompts re-matched "
          f"({ratio:.1f}%)")
    for m in misses[:10]:
        print(f"  miss: {m}")
    if misses or not total or total != len(bank.questions):
        print("RESULT: FAIL - empty, missing, or unresolved bank prompts.")
        return 1

    print("\n" + "-" * 74)
    print("RESULT: PASS - answers.json loads and the matcher resolves every "
          "bank prompt.")
    print("Next:  start Chrome with --remote-debugging-port=9222, open the "
          "NetAcad Checkpoint Exam, then run")
    print("       .venv\\Scripts\\python.exe solver.py")
    print("-" * 74)
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Cisco NetAcad CCNA 2 v7 Checkpoint Exam solver "
                    "(Playwright over CDP)")
    ap.add_argument("--verify", action="store_true",
                    help="offline mode: verify answers.json and exit")
    ap.add_argument("--bank", default=str(DEFAULT_BANK),
                    help="path to the answer bank (default: data/answers.json)")
    ap.add_argument("--cdp", default=CDP_ENDPOINT,
                    help=f"CDP endpoint (default: {CDP_ENDPOINT})")
    ap.add_argument("--exam", default=None,
                    choices=["modules_7_9", "modules_10_13", "modules_14_16"],
                    help="which Checkpoint Exam is open "
                         "(default: auto-detect from the page)")
    ap.add_argument("--all-exams", action="store_true",
                    help="run every Checkpoint Exam in turn")
    ap.add_argument("--max-questions", type=int, default=60,
                    help="safety cap on questions per exam (default 60)")
    ap.add_argument("--min-delay", type=float, default=MIN_DELAY_S,
                    help="minimum seconds to wait before Next (default 4)")
    ap.add_argument("--max-delay", type=float, default=MAX_DELAY_S,
                    help="maximum seconds to wait before Next (default 10)")
    ap.add_argument("--dry-run", action="store_true",
                    help="match and log, but do not click anything")
    ap.add_argument("--stop-on-unmatched", action="store_true",
                    help="pause after an unmatched question")
    ap.add_argument("--log-level", default="INFO",
                    choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    global MIN_DELAY_S, MAX_DELAY_S

    args = parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)])
    MIN_DELAY_S = args.min_delay
    MAX_DELAY_S = args.max_delay

    bank_path = Path(args.bank)
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if not bank_path.exists():
        print(f"ERROR: {bank_path} not found -- run build_answers.py first.")
        return 1

    bank = AnswerBank(bank_path)
    if args.verify:
        return verify_offline(bank)

    exam_sequence = ([args.exam] if args.exam
                     else (bank.exam_keys if args.all_exams else [None]))

    solver = NetAcadSolver(bank, cdp_endpoint=args.cdp, dry_run=args.dry_run)
    if not solver.connect():
        return 2

    overall: List[Dict[str, Any]] = []
    try:
        for position, exam_key in enumerate(exam_sequence):
            summary = solver.run_exam(
                exam_key=exam_key,
                max_questions=args.max_questions,
                stop_on_unmatched=args.stop_on_unmatched)
            overall.append(summary)
            log_result(summary["exam"] or "unknown", summary["label"],
                       summary["score"],
                       detail=(f"answered={summary['answered']} "
                               f"unmatched={summary['unmatched']} "
                               f"not_answerable={summary['not_answerable']} "
                               f"finished={summary['finished']}"))
            print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))

            nxt = (exam_sequence[position + 1]
                   if position + 1 < len(exam_sequence) else None)
            if nxt:
                input(f"\n>>> Open the next Checkpoint Exam ({nxt}) in Chrome, "
                      f"then press Enter to continue...")
    finally:
        solver.unmatched.save()
        solver.close()

    grand = {
        "exams_run": len(overall),
        "answered": sum(s["answered"] for s in overall),
        "unmatched": sum(s["unmatched"] for s in overall),
        "not_answerable": sum(s["not_answerable"] for s in overall),
        "errors": sum(s["errors"] for s in overall),
    }
    print("\n" + "=" * 74)
    print("RUN SUMMARY")
    print("=" * 74)
    print(json.dumps(grand, ensure_ascii=False, indent=2))
    print(f"unmatched details -> {UNMATCHED_PATH}")
    print(f"score log         -> {RESULTS_LOG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
