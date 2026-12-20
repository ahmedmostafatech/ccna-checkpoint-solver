#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_answers.py
================
Consolidates the CCNA 2 (SRWE) v7.0 *Checkpoint Exams* question banks for
Modules 7-9, 10-13 and 14-16 into a single ``answers.json`` file.

Sources (offline first)
-----------------------
Optional scraped ITExamAnswers HTML pages can be placed in the repository's
``sources/`` directory:

    sources/modules_07_09.html
    sources/modules_10_13.html
    sources/modules_14_16.html

Those pages are the three "Checkpoint Exam" answer keys published on
ITExamAnswers.net:
    * CCNA 2 v7 Modules 7 - 9: Available and Reliable Networks
    * CCNA 2 v7 Modules 10 - 13: L2 Security and WLANs
    * CCNA 2 v7 Modules 14 - 16: Routing Concepts and Configuration

Coverage check
--------------
The local HTML is parsed and compared against a live fetch of the three
ITExamAnswers URLs.  Only questions *missing* locally are scraped from the
network (``--scrape-missing``).  By default nothing is downloaded.

Usage
-----
    python build_answers.py                    # build from local files only
    python build_answers.py --scrape-missing   # verify/fill gaps from the network
    python build_answers.py --out other.json
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover
    BeautifulSoup = None  # type: ignore


HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "data" / "answers.json"

SOURCE_DIR = HERE / "sources"

EXAMS: List[Dict[str, Any]] = [
    {
        "key": "modules_7_9",
        "label": "Checkpoint Exam: Modules 7 - 9 (Available and Reliable Networks)",
        "modules": [7, 8, 9],
        "title": "CCNA 2 v7 Modules 7 - 9: Available and Reliable Networks Exam Answers",
        "url": ("https://itexamanswers.net/ccna-2-v7-modules-7-9-"
                "available-and-reliable-networks-exam-answers.html"),
        "local_html": SOURCE_DIR / "modules_07_09.html",
    },
    {
        "key": "modules_10_13",
        "label": "Checkpoint Exam: Modules 10 - 13 (L2 Security and WLANs)",
        "modules": [10, 11, 12, 13],
        "title": "CCNA 2 v7 Modules 10 - 13: L2 Security and WLANs Exam Answers",
        "url": ("https://itexamanswers.net/ccna-2-v7-modules-10-13-"
                "l2-security-and-wlans-exam-answers.html"),
        "local_html": SOURCE_DIR / "modules_10_13.html",
    },
    {
        "key": "modules_14_16",
        "label": "Checkpoint Exam: Modules 14 - 16 (Routing Concepts and Configuration)",
        "modules": [14, 15, 16],
        "title": "CCNA 2 v7 Modules 14 - 16: Routing Concepts and Configuration Exam Answers",
        "url": ("https://itexamanswers.net/ccna-2-v7-modules-14-16-"
                "routing-concepts-and-configuration-exam-answers.html"),
        "local_html": SOURCE_DIR / "modules_14_16.html",
    },
]

QUESTION_NUMBER_RE = re.compile(r"^\s*(\d{1,3})\s*[\.\)]\s*(.+)$", re.S)
TOPIC_RE = re.compile(r"Topic\s+(\d+\.\d+(?:\.\d+)?)")

def _ws_re_placeholder() -> None:  # pragma: no cover
    pass


_WS_RE = re.compile(r"\s+")


def display_path(path: Any) -> str:
    """ASCII-safe rendering of a path (the Windows console is cp1252)."""
    text = str(path).replace("\\", "/")
    try:
        return text.encode("ascii", "replace").decode("ascii")
    except Exception:
        return text


def clean_text(value: Optional[str]) -> str:
    """Normalise a scraped text fragment."""
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", value)
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = text.replace("\xa0", " ")
    text = _WS_RE.sub(" ", text)
    return text.strip()


def strip_numbering(prompt: str) -> str:
    """Remove a leading ``12.`` / ``12)`` item number from a prompt."""
    m = QUESTION_NUMBER_RE.match(prompt)
    if m:
        return clean_text(m.group(2))
    return clean_text(prompt)


def normalise_for_match(text: str) -> str:
    """Aggressive normalisation used for fuzzy comparison / fingerprinting."""
    text = clean_text(text).lower()
    text = unicodedata.normalize("NFKD", text)
    text = re.sub(r"[\u064b-\u0652\u0670]", "", text)   # Arabic harakat
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\b\d{1,3}\b", " ", text)            # standalone numbers
    text = _WS_RE.sub(" ", text).strip()
    return text


# --------------------------------------------------------------------------
# Question classification
# --------------------------------------------------------------------------

MATCHING_PATTERNS = (
    "match the", "match each", "matching", "match the description",
    "drag the", "match the type", "match the term", "match the protocol",
    "match the description to", "match the command", "match the function",
    "match the statement", "match the characteristic", "match the feature",
    "match each definition", "match the correct",
)

ORDERING_PATTERNS = (
    "place the options in the following order",
    "order the", "in the following order", "place the",
    "correct order", "sequence correctly identifies the order",
    "put the", "order of", "ordering", "drag and drop", "arrange",
)

FILL_PATTERNS = (
    "fill in the blank", "fill-in-the-blank", "____",
    "complete the sentence", "complete the statement", "type the",
    "enter the", "what command", "which command is used",
)


def classify_question(prompt: str, choices: List[str],
                      answers: List[str]) -> Tuple[str, bool]:
    """Return ``(question_type, auto_gradable)``.

    ``auto_gradable`` is False for matching / ordering (drag-and-drop) items:
    ITExamAnswers lists every option on its own line without a
    ``correct_answer`` class for those, so there is no key to click.
    """
    lowered = prompt.lower()

    is_matching = any(p in lowered for p in MATCHING_PATTERNS)
    is_ordering = any(p in lowered for p in ORDERING_PATTERNS)
    is_fill = any(p in lowered for p in FILL_PATTERNS)

    choose_n = re.search(r"choose\s+(?:two|three|four|2|3|4|all)", lowered)
    multi = bool(choose_n) or len(answers) > 1

    if is_matching:
        return "matching", False
    if is_ordering:
        return "drag_and_drop_ordering", False
    if is_fill and not choices:
        return "fill_in_the_blank", False
    if is_fill:
        return "fill_in_the_blank", bool(answers)
    if multi:
        return "multiple_choice_multi", bool(answers)
    return "multiple_choice_single", bool(answers)


# --------------------------------------------------------------------------
# HTML parsing
# --------------------------------------------------------------------------

def _node_text(node) -> str:
    """Text of a node, with <br> kept as newlines (used for code blocks)."""
    if node is None:
        return ""
    for br in node.find_all("br"):
        br.replace_with("\n")
    return node.get_text()


def parse_exam_html(html: str, exam: Dict[str, Any]) -> Dict[str, Any]:
    """Parse one scraped ITExamAnswers checkpoint-exam page.

    Page structure (verified against the local scrapes):
        <p><strong>1. Question text ...</strong></p>
        [optional <div class="cbc-code-wrapper"><pre>...</pre></div>]
        [optional <p><strong>What is the administrator trying ...</strong></p>]
        [optional <p><img .../></p>]
        <ul><li class="correct_answer">...</li><li>...</li></ul>
        <div class="message_box success"><p><b>Explanation:</b> Topic 7.1.3 ...</p></div>
    """
    soup = BeautifulSoup(html, "lxml")

    container = (
        soup.select_one("div.post-single-content.box.mark-links.entry-content")
        or soup.select_one("div.thecontent")
        or soup.select_one("div.entry-content")
    )
    if container is None:
        raise RuntimeError("Could not locate the answer-content div in "
                           f"{exam['key']}")

    # The questions themselves live inside <div class="thecontent clearfix">,
    # which is a *child* of the entry-content wrapper.
    body = container.select_one("div.thecontent") or container

    questions: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    prompt_parts: List[str] = []

    def flush() -> None:
        nonlocal current, prompt_parts
        if current is None:
            return
        current["prompt_raw"] = clean_text(" ".join(prompt_parts))
        current["prompt"] = strip_numbering(current["prompt_raw"])
        qtype, gradable = classify_question(
            current["prompt"], current["choices"], current["answers"])
        current["type"] = qtype
        current["auto_gradable"] = gradable
        current["number_of_answers"] = len(current["answers"])
        current["answer_text"] = list(current["answers"])
        current["has_image"] = bool(current["has_image"] or current["images"])
        if qtype in ("matching", "drag_and_drop_ordering"):
            current["ordered_options"] = list(current["choices"])
        questions.append(current)
        current = None
        prompt_parts = []

    def start_question(number: int, text: str) -> None:
        nonlocal current, prompt_parts
        flush()
        current = {
            "id": f"{exam['key']}-{number}",
            "exam": exam["key"],
            "exam_label": exam["label"],
            "modules": exam["modules"],
            "number": number,
            "prompt_raw": "",
            "prompt": "",
            "choices": [],
            "answers": [],
            "choice_is_correct": [],
            "topic": None,
            "has_image": False,
            "images": [],
            "explanation": "",
        }
        prompt_parts = [text]

    for node in body.find_all(recursive=False):
        name = (node.name or "").lower()
        classes = node.get("class") or []

        # ---- headings / ads --------------------------------------------
        if name in ("h2", "h3", "h4", "h5"):
            if current is None:
                continue
            text = clean_text(node.get_text())
            if text:
                prompt_parts.append(text)
            continue
        if name == "div" and any(c in classes for c in ("topad", "shareit")):
            continue

        # ---- a new numbered question -----------------------------------
        if name == "p":
            if current is not None:
                for img in node.find_all("img"):
                    src = img.get("src") or img.get("data-src") or ""
                    if src:
                        current["images"].append(src)
                    current["has_image"] = True
            raw = clean_text(node.get_text())
            m = QUESTION_NUMBER_RE.match(raw)
            if m:
                # ITExamAnswers is inconsistent: some questions are wrapped in
                # <strong>, others are a plain <p>.  Both start with "N.".
                # Guard against exhibit text such as "172.16.0.0 is subnetted"
                # being mistaken for a new question: a real question number is
                # <= 200 AND the sentence must not start with a bare number
                # followed by another dot-number/IP-like token.
                number = int(m.group(1))
                body_text = clean_text(m.group(2))
                is_ipish = bool(re.match(r"^\d+\.\d+(\.\d+)?(\.\d+)?", body_text))
                if number > 200 or is_ipish:
                    # exhibit text such as "172.16.0.0 is subnetted..."
                    if current is not None and raw:
                        prompt_parts.append(raw)
                    continue
                start_question(number, body_text)
                continue
            # continuation of the current prompt (e.g. the second half of a
            # "command output" question, or exhibit text such as a table)
            if current is not None and raw:
                prompt_parts.append(raw)
            continue

        # ---- tables / lists inside the prompt --------------------------
        if name in ("table", "ol", "dl"):
            if current is not None:
                prompt_parts.append(clean_text(node.get_text()))
                for img in node.find_all("img"):
                    current["has_image"] = True
                    current["images"].append(img.get("src") or "")
            continue

        # ---- code blocks (CLI output) ----------------------------------
        if name == "div" and "cbc-code-wrapper" in classes:
            if current is not None:
                pre = node.find("pre")
                if pre is not None:
                    prompt_parts.append(clean_text(pre.get_text()))
            continue

        # ---- the answer <ul> -------------------------------------------
        if name == "ul":
            if current is None:
                # A <ul> before any question, or a list inside the prompt.
                continue
            # Only treat it as the option list when the items look like
            # options (short, single-line entries) rather than prose.
            items = node.find_all("li", recursive=False)
            if items and all(len(clean_text(li.get_text())) <= 300
                             for li in items):
                for li in items:
                    text = clean_text(li.get_text())
                    if not text:
                        continue
                    is_correct = "correct_answer" in (li.get("class") or [])
                    current["choices"].append(text)
                    current["choice_is_correct"].append(is_correct)
                    if is_correct:
                        current["answers"].append(text)
                continue

        # ---- explanation box -------------------------------------------
        if name == "div" and any("message_box" in c for c in classes):
            if current is None:
                continue
            body = node.select_one("p") or node
            explanation = clean_text(body.get_text())
            current["explanation"] = explanation
            topic = TOPIC_RE.search(explanation)
            if topic:
                current["topic"] = topic.group(1)
            continue

        # ---- images / anything else ------------------------------------
        if name == "div" and any(c in classes for c in ("topad", "shareit")):
            continue
        if current is not None and hasattr(node, "find_all"):
            for img in node.find_all("img"):
                src = img.get("src") or img.get("data-src") or ""
                if src:
                    current["images"].append(src)
                current["has_image"] = True

    flush()

    page_title = clean_text(soup.title.get_text()) if soup.title else ""
    return {
        "key": exam["key"],
        "label": exam["label"],
        "title": page_title or exam["title"],
        "modules": exam["modules"],
        "source_url": exam["url"],
        "source_file": display_path(exam["local_html"]),
        "question_count": len(questions),
        "questions": questions,
    }


# --------------------------------------------------------------------------
# Coverage verification / optional scraping
# --------------------------------------------------------------------------

def _http_get(url: str, timeout: int = 45) -> Optional[str]:
    """Fetch a URL with plain requests (no browser needed)."""
    try:
        import requests
    except ImportError:
        return None
    try:
        resp = requests.get(
            url,
            timeout=timeout,
            headers={
                "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                               "AppleWebKit/537.36 (KHTML, like Gecko) "
                               "Chrome/124.0 Safari/537.36"),
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        if resp.status_code == 200:
            resp.encoding = resp.encoding or "utf-8"
            return resp.text
        print(f"    ! HTTP {resp.status_code} for {url}")
    except Exception as exc:  # pragma: no cover - network dependent
        print(f"    ! network error for {url}: {exc}")
    return None


def verify_coverage(parsed: Dict[str, Any],
                    do_scrape: bool) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Compare the locally parsed bank against the live page.

    Returns ``(questions, report)``.  When ``do_scrape`` is True, any question
    number missing locally is filled in from the network copy.
    """
    report: Dict[str, Any] = {
        "exam": parsed["key"],
        "label": parsed["label"],
        "url": parsed["source_url"],
        "local_source": display_path(parsed["source_file"]),
        "local_exists": os.path.exists(parsed["source_file"]),
        "local_question_count": parsed["question_count"],
        "remote_question_count": None,
        "missing_locally": [],
        "scraped_from_url": [],
        "status": "local_only",
    }

    if not parsed["questions"]:
        report["status"] = "local_parse_empty"

    if not do_scrape:
        return parsed["questions"], report

    html = _http_get(parsed["source_url"])
    if not html:
        report["status"] = "network_unavailable_used_local"
        return parsed["questions"], report

    exam = next(e for e in EXAMS if e["key"] == parsed["key"])
    remote = parse_exam_html(html, exam)
    report["remote_question_count"] = remote["question_count"]
    report["remote_source"] = "live fetch of ITExamAnswers.net"

    by_number = {q["number"]: q for q in parsed["questions"]}
    missing = [q for q in remote["questions"] if q["number"] not in by_number]
    if missing:
        report["missing_locally"] = [q["number"] for q in missing]
        parsed["questions"].extend(missing)
        parsed["questions"].sort(key=lambda q: q["number"])
        parsed["question_count"] = len(parsed["questions"])
        report["scraped_from_url"] = [q["number"] for q in missing]
        report["status"] = "supplemented_from_url"
    else:
        report["status"] = "local_complete_matches_url"
    return parsed["questions"], report


# --------------------------------------------------------------------------
# Stats
# --------------------------------------------------------------------------

def build_stats(exams_parsed: List[Dict[str, Any]]) -> Dict[str, Any]:
    stats: Dict[str, Any] = {
        "total_questions": 0,
        "auto_gradable_questions": 0,
        "not_auto_gradable_questions": 0,
        "questions_with_images": 0,
        "questions_without_published_answer": 0,
        "by_type": {},
        "by_exam": {},
        "by_topic": {},
        "by_module": {},
    }
    for exam in exams_parsed:
        per = {
            "label": exam["label"],
            "modules": exam["modules"],
            "questions": len(exam["questions"]),
            "auto_gradable": 0,
            "not_auto_gradable": 0,
            "with_images": 0,
            "no_answer": 0,
            "types": {},
            "topics": {},
        }
        for q in exam["questions"]:
            stats["total_questions"] += 1
            qtype = q.get("type", "unknown")
            stats["by_type"][qtype] = stats["by_type"].get(qtype, 0) + 1
            per["types"][qtype] = per["types"].get(qtype, 0) + 1
            if q.get("has_image"):
                stats["questions_with_images"] += 1
                per["with_images"] += 1
            if not q.get("answers"):
                stats["questions_without_published_answer"] += 1
                per["no_answer"] += 1
            if q.get("auto_gradable"):
                stats["auto_gradable_questions"] += 1
                per["auto_gradable"] += 1
            else:
                stats["not_auto_gradable_questions"] += 1
                per["not_auto_gradable"] += 1
            topic = q.get("topic") or "unlabelled"
            stats["by_topic"][topic] = stats["by_topic"].get(topic, 0) + 1
            per["topics"][topic] = per["topics"].get(topic, 0) + 1
            module = (topic.split(".")[0] if topic and topic != "unlabelled"
                      else "unlabelled")
            stats["by_module"][module] = stats["by_module"].get(module, 0) + 1
        stats["by_exam"][exam["key"]] = per
    return stats


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Consolidate the CCNA 2 v7 SRWE Checkpoint Exam answer "
                    "banks (Modules 7-9 / 10-13 / 14-16) into answers.json")
    ap.add_argument("--out", default=str(DEFAULT_OUT),
                    help="output JSON path (default: answers.json)")
    ap.add_argument("--scrape-missing", "--check-urls", dest="scrape_missing",
                    action="store_true",
                    help="fetch the ITExamAnswers URLs, verify coverage and "
                         "fill in any question missing from the local scrapes")
    ap.add_argument("--no-check-urls", action="store_true",
                    help="do not fetch the ITExamAnswers URLs for verification")
    ap.add_argument("--compact", action="store_true",
                    help="write compact JSON instead of indented")
    args = ap.parse_args(list(argv) if argv is not None else None)

    if BeautifulSoup is None:
        print("beautifulsoup4 + lxml are required for parsing.")
        print("    python -m pip install beautifulsoup4 lxml")
        return 2

    # The Windows console defaults to cp1252, which cannot render the Arabic
    # folder names in the source paths.
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    print("=" * 74)
    print("CCNA 2 v7.0 (SRWE) Checkpoint Exam answer-bank consolidation")
    print("=" * 74)

    exams_parsed: List[Dict[str, Any]] = []
    coverage_reports: List[Dict[str, Any]] = []
    total_remote_checked = False

    for exam in EXAMS:
        print(f"[*] {exam['label']}")
        print(f"    url  : {exam['url']}")
        path = exam["local_html"]
        html = ""
        if path.exists():
            print(f"    local: {display_path(path)}")
            html = path.read_text(encoding="utf-8", errors="replace")
        else:
            print(f"    local: NOT FOUND -> {display_path(path)}")

        if html.strip():
            parsed = parse_exam_html(html, exam)
        else:
            if args.scrape_missing:
                print("    nothing to parse locally; fetching from URL")
                html = _http_get(exam["url"]) or ""
            else:
                print("    no local source; pass --scrape-missing to fetch it")
                return 2
            parsed = parse_exam_html(html, exam) if html else {
                "key": exam["key"], "label": exam["label"],
                "title": exam["title"], "modules": exam["modules"],
                "source_url": exam["url"], "source_file": str(path),
                "question_count": 0, "questions": []}

        questions, report = verify_coverage(parsed, args.scrape_missing)
        if not questions:
            print("No questions parsed for this exam; existing output is unchanged.")
            return 2
        total_remote_checked |= bool(report.get("remote_question_count"))
        parsed["questions"] = questions
        parsed["question_count"] = len(questions)
        exams_parsed.append(parsed)
        coverage_reports.append(report)

        with_answers = sum(1 for q in questions if q.get("answers"))
        gradable = sum(1 for q in questions if q.get("auto_gradable"))
        print(f"    questions parsed        : {len(questions)}")
        print(f"    with a published answer : {with_answers}")
        print(f"    auto-gradable (MCQ)     : {gradable}")
        print(f"    matching / drag-drop    : "
              f"{sum(1 for q in questions if not q.get('auto_gradable'))}")
        print(f"    containing images       : "
              f"{sum(1 for q in questions if q.get('has_image'))}")
        print(f"    coverage status         : {report['status']}")

    flat: List[Dict[str, Any]] = []
    order = {e["key"]: i for i, e in enumerate(EXAMS)}
    for exam in exams_parsed:
        flat.extend(exam["questions"])
    flat.sort(key=lambda q: (order.get(q["exam"], 99), q["number"]))

    if not flat:
        print("No questions were parsed; refusing to write an empty answer bank.")
        return 2

    stats = build_stats(exams_parsed)

    payload = {
        "generated_at": _dt.datetime.now(_dt.timezone.utc)
                            .replace(microsecond=0).isoformat(),
        "course": "CCNA 2 v7.0 (SRWE) - Switching, Routing, and Wireless "
                  "Essentials",
        "exam_urls": {e["key"]: e["url"] for e in EXAMS},
        "coverage_checked_against_urls": total_remote_checked,
        "exams": {e["key"]: e for e in exams_parsed},
        "questions": flat,
        "coverage": coverage_reports,
        "stats": stats,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False,
                  indent=None if args.compact else 2)
        fh.write("\n")

    print("\n" + "=" * 74)
    print(f"Wrote {display_path(out_path)}")
    print(f"  total questions          : {stats['total_questions']}")
    print(f"  auto-gradable            : {stats['auto_gradable_questions']}")
    print(f"  not auto-gradable        : {stats['not_auto_gradable_questions']}")
    print(f"  with images              : {stats['questions_with_images']}")
    print(f"  without published answer : {stats['questions_without_published_answer']}")
    print("  by type                  :")
    for k, v in sorted(stats["by_type"].items(), key=lambda kv: -kv[1]):
        print(f"      {k:<32} {v}")
    print("  by exam                  :")
    for k, v in stats["by_exam"].items():
        print(f"      {k:<16} questions={v['questions']:<4} "
              f"answerable={v['auto_gradable']:<4} "
              f"matching/dnd={v['not_auto_gradable']:<4} "
              f"images={v['with_images']:<4}")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main())
