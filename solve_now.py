import json, random, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
RUNTIME = ROOT / 'runtime'
BANK = DATA / 'answers.json'
UNMATCHED = RUNTIME / 'unmatched.json'
RESULTS = RUNTIME / 'results.log'

def norm(value):
    return re.sub(r'\s+', ' ', value or '').strip().lower()

def visible_enabled(locator):
    for i in range(locator.count()):
        item = locator.nth(i)
        try:
            if item.is_visible() and not item.is_disabled():
                yield item
        except Exception:
            pass

def exam_context_ok(page, frame):
    """Guard every interaction against leaving the Adapt exam iframe."""
    if 'authoring-resources' not in frame.url.lower():
        return False
    haystack = ' '.join((page.url, frame.url)).lower()
    try:
        haystack += ' ' + frame.title().lower()
        haystack += ' ' + frame.locator('body').inner_text()[:3000].lower()
    except Exception:
        pass
    # NetAcad's iframe URL normally has no human-readable exam title; the
    # authoring document supplies the Checkpoint Exam text. Keep the stable
    # authoring-resources URL as the required URL boundary as well.
    return ('checkpoint' in haystack or 'exam' in haystack)

def question_text(frame):
    container = active_question_container(frame)
    scopes = (container,) if container else (frame,)
    for scope in scopes:
      for selector in ('.mcq__body-inner', '.component__body-inner',
                       '.question-body', '.component__body', '.article__content'):
       try:
        texts = [x.inner_text().strip()
                 for x in visible_enabled(scope.locator(selector))]
        texts = [x for x in texts if len(x) > 15]
        if texts:
            return max(texts, key=len)
       except Exception:
        pass
    return container.inner_text().strip() if container else ''

def active_question_container(frame):
    """Return the question component currently occupying the iframe viewport."""
    try:
        width = frame.locator('body').evaluate('(e) => window.innerWidth')
        height = frame.locator('body').evaluate('(e) => window.innerHeight')
        candidates = []
        for item in frame.locator('.component.is-question').all():
            if not item.is_visible():
                continue
            box = item.bounding_box()
            if not box:
                continue
            overlap = (box['x'] < width and box['x'] + box['width'] > 0 and
                       box['y'] < height and box['y'] + box['height'] > 0)
            if overlap:
                candidates.append((abs(box['x']), item))
        if candidates:
            return min(candidates, key=lambda pair: pair[0])[1]
    except Exception:
        pass
    return None

def active_options(frame):
    container = active_question_container(frame)
    if not container:
        return []
    return list(visible_enabled(container.locator('.mcq__item.js-mcq-item')))

def matching_pairs(container):
    """Return category/option button pairs for Adapt objectMatching blocks."""
    cats = list(visible_enabled(container.locator('.objectMatching-category-item')))
    opts = list(visible_enabled(container.locator('.objectMatching-option-item')))
    return cats, opts

def solve_matching(page, initial_url, frame, container, mapping):
    cats, opts = matching_pairs(container)
    for cat_text, option_text in mapping.items():
        cat = next((x for x in cats if norm(x.inner_text()).startswith(norm(cat_text))), None)
        opt = next((x for x in opts if norm(option_text) in norm(x.inner_text())), None)
        if not cat or not opt:
            return False
        click_inside_exam(page, initial_url, frame, cat, 'matching-category')
        click_inside_exam(page, initial_url, frame, opt, 'matching-option')
    return True

def active_number(frame):
    try:
        for item in frame.locator('button.block-button.active-block').all():
            match = re.search(r'\bQ\s*(\d+)\b', item.inner_text(), re.I)
            if match:
                return int(match.group(1))
    except Exception:
        pass
    return None

def progress(frame):
    try:
        text = frame.locator('body').inner_text()
        match = re.search(r'\b(\d+)\s+of\s+(\d+)\s+Questions?\b', text, re.I)
        return (int(match.group(1)), int(match.group(2))) if match else None
    except Exception:
        return None

def enabled_submit(frame):
    try:
        for item in visible_enabled(frame.locator('button.submit-button')):
            return item
    except Exception:
        pass
    return None

def skip_question(frame, page, initial_url):
    # Exact Skip Question only, and only within the iframe.
    for selector in ('button', 'label'):
        for item in visible_enabled(frame.locator(selector)):
            try:
                if re.fullmatch(r'\s*skip\s+question\s*', item.inner_text(), re.I):
                    click_inside_exam(page, initial_url, frame, item, 'skip-question')
                    return True
            except Exception:
                continue
    return False

def view_id(url):
    match = re.search(r'[?&]view=([^&#]+)', url or '', re.I)
    return match.group(1) if match else None

def guard(page, initial_url, frame):
    """Raise before any click if Chrome left the original exam view."""
    if page.url != initial_url or view_id(page.url) != view_id(initial_url):
        raise RuntimeError(f'page URL changed: {initial_url} -> {page.url}')
    if 'authoring-resources' not in frame.url.lower():
        raise RuntimeError(f'exam iframe changed: {frame.url}')
    if not exam_context_ok(page, frame):
        raise RuntimeError('Checkpoint Exam context is no longer active')

def click_inside_exam(page, initial_url, frame, element, action):
    """Safely click an iframe element, never forcing through an overlay."""
    guard(page, initial_url, frame)
    try:
        tag = element.evaluate('(e) => e.tagName')
    except Exception:
        tag = 'UNKNOWN'
    cls = element.get_attribute('class') or ''
    text = re.sub(r'\s+', ' ', element.inner_text() or '').strip()[:120]
    print(f'ACTION {action}: <{tag.lower()}> class={cls!r} text={text!r} frame={frame.url}')
    element.scroll_into_view_if_needed(timeout=2000)
    element.wait_for(state='visible', timeout=2000)
    if element.is_disabled():
        raise RuntimeError(f'{action} element became disabled')
    guard(page, initial_url, frame)
    element.click(timeout=3000)
    guard(page, initial_url, frame)

def wait_for_next(page, initial_url, frame, before_text, before_progress, seconds=5):
    end = time.monotonic() + seconds
    last = None
    stable = 0
    while time.monotonic() < end:
        guard(page, initial_url, frame)
        text = question_text(frame)
        now = progress(frame)
        active = active_number(frame)
        state = (norm(text), now, active)
        if state == last:
            stable += 1
        else:
            stable = 0
            last = state
        changed = (text and norm(text) != norm(before_text))
        advanced = (before_progress and now and now[0] > before_progress[0])
        advanced = advanced or (active and before_progress and active > before_progress[0])
        if stable >= 2 and (changed or advanced):
            return text, now or ((active, before_progress[1]) if active and before_progress else None)
        time.sleep(.15)
    return '', progress(frame)

def main():
    RUNTIME.mkdir(parents=True, exist_ok=True)
    data = json.loads(BANK.read_text(encoding='utf8'))
    answers = [q for exam in data.get('exams', {}).values()
               for q in exam.get('questions', [])]
    unmatched, events = [], []
    processed = matched = 0
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.connect_over_cdp('http://localhost:9222')
        except Exception as exc:
            print('ERROR CDP:', exc); return 2
        page = next((pg for ctx in browser.contexts for pg in ctx.pages
                     if 'netacad.com' in pg.url), None)
        if not page:
            print('ERROR: NetAcad tab not found'); return 2
        initial_url = page.url
        initial_view = view_id(initial_url)
        if not initial_view or 'launch' not in initial_url.lower():
            print(f'ERROR: initial tab is not a Checkpoint Exam view URL: {initial_url}')
            return 2
        frame = next((fr for fr in page.frames
                      if 'authoring-resources' in fr.url.lower()), None)
        if not frame:
            print('ERROR: authoring-resources iframe not found'); return 2
        if not exam_context_ok(page, frame):
            print('ERROR: iframe is not visibly inside a Checkpoint Exam; stopped safely'); return 2
        print(f'GUARD initial page URL={initial_url} view={initial_view}')

        number, total = 1, 213
        while number <= total:
            try:
                guard(page, initial_url, frame)
            except Exception as exc:
                print(f'STOP: {exc}')
                break
            current = question_text(frame)
            if not current:
                time.sleep(.2); continue
            p = progress(frame); active = active_number(frame)
            if p: number, total = p
            elif active: number = active
            options = active_options(frame)
            container = active_question_container(frame)
            matching = data.get('matching_map') if container else None
            if container and 'objectmatching' in (container.get_attribute('class') or '').lower():
                # Matchings are stored on the canonical bank record by prompt.
                best_match = max(answers, key=lambda q: fuzz.token_set_ratio(norm(q.get('prompt')), norm(current)))
                matching = best_match.get('matching_map')
                if matching and solve_matching(page, initial_url, frame, container, matching):
                    line = f'[Q{number}] MATCHING selected={len(matching)}'
                    events.append(line); print(line); processed += 1
                    time.sleep(random.uniform(3, 6))
                    submit = enabled_submit(frame)
                    if not submit:
                        unmatched.append({'q_index': number, 'question': current, 'reason': 'submit_disabled_after_matching'})
                        break
                    before_progress = progress(frame)
                    try:
                        click_inside_exam(page, initial_url, frame, submit, 'submit')
                        changed, after_progress = wait_for_next(page, initial_url, frame, current, before_progress, 8)
                    except Exception as exc:
                        print(f'STOP matching Submit: {exc}'); break
                    if changed or (before_progress and after_progress and after_progress[0] > before_progress[0]):
                        number = after_progress[0] if after_progress else number + 1
                        if after_progress: total = after_progress[1]
                        continue
                else:
                    unmatched.append({'q_index': number, 'question': current, 'reason': 'matching_not_solved'})
                    if not skip_question(frame, page, initial_url): break
                    processed += 1
                continue
            if not options:
                unmatched.append({'q_index': number, 'question': current,
                                  'reason': 'image_or_drag_drop_or_no_options'})
                line = f'[Q{number}] MANUAL (image/drag-and-drop/no MCQ options)'
                events.append(line); print(line)
                if not skip_question(frame, page, initial_url):
                    print('PAUSED: Skip Question unavailable; solve manually inside the iframe, then rerun.')
                    break
                processed += 1
                continue
            else:
                best = max(answers, key=lambda q: fuzz.token_set_ratio(
                    norm(q.get('prompt')), norm(current)))
                score = fuzz.token_set_ratio(norm(best.get('prompt')), norm(current))
                expected = [norm(a) for a in best.get('answers', [])]
                selected = 0
                if score >= 80 and expected:
                    for option in options:
                        text = norm(option.inner_text())
                        if any(fuzz.ratio(text, answer) >= 82 or answer in text
                               or text in answer for answer in expected):
                            try:
                                click_inside_exam(page, initial_url, frame, option, 'option')
                                selected += 1
                            except Exception:
                                pass
                if score < 80 or not expected or not selected:
                    unmatched.append({'q_index': number, 'question': current,
                                      'score': score, 'reason': 'unmatched_or_not_selected'})
                    line = f'[Q{number}] UNMATCHED score={score:.1f} selected={selected}'
                    events.append(line); print(line)
                    if not skip_question(frame, page, initial_url):
                        print('PAUSED: Skip Question unavailable; solve manually inside the iframe.')
                        break
                    processed += 1
                    continue
                else:
                    matched += 1
                    line = f'[Q{number}] score={score:.1f} selected={selected}'
                    events.append(line); print(line)
            processed += 1
            try:
                guard(page, initial_url, frame)
            except Exception as exc:
                print(f'STOP: {exc}'); break
            time.sleep(random.uniform(3, 6))
            submit = enabled_submit(frame)
            if not submit:
                print(f'[Q{number}] Submit disabled/unavailable; paused for manual review')
                break
            before_progress = progress(frame)
            try:
                click_inside_exam(page, initial_url, frame, submit, 'submit')
                changed, after_progress = wait_for_next(page, initial_url, frame, current, before_progress, 8)
            except Exception as exc:
                print(f'STOP before/after Submit: {exc}'); break
            if changed or (before_progress and after_progress and after_progress[0] > before_progress[0]):
                number = after_progress[0] if after_progress else number + 1
                if after_progress: total = after_progress[1]
                continue
            if number >= total:
                print('Final Submit reached; stopping inside the exam iframe.')
                break
            print(f'[Q{number}] no new question appeared; paused safely')
            break
    UNMATCHED.write_text(json.dumps(unmatched, ensure_ascii=False, indent=2), encoding='utf8')
    summary = f'processed={processed} matched={matched} unmatched={len(unmatched)}; iframe-only run'
    RESULTS.write_text('\n'.join(events + [summary]) + '\n', encoding='utf8')
    print(summary)
    return 0

if __name__ == '__main__':
    if '--verify' in sys.argv[1:]:
        from solver import AnswerBank, verify_offline
        raise SystemExit(verify_offline(AnswerBank(BANK)))
    raise SystemExit(main())
