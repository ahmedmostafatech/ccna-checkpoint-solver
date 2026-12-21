import json, os, random, re, sys, time, unicodedata
from pathlib import Path
from playwright.sync_api import sync_playwright
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
RUNTIME = Path(os.environ.get('CCNA_SOLVER_RUNTIME', ROOT / 'runtime'))
BANK = DATA / 'answers.json'
UNMATCHED = RUNTIME / 'unmatched.json'
RESULTS = RUNTIME / 'results.log'
STOP_FILE = os.environ.get('CCNA_SOLVER_STOP_FILE')

class SolverStopped(KeyboardInterrupt):
    """Cooperative cancellation requested by the desktop launcher."""

def check_stop():
    if STOP_FILE and Path(STOP_FILE).exists():
        raise SolverStopped

def pause(seconds):
    deadline = time.monotonic() + seconds
    while True:
        check_stop()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        time.sleep(min(0.1, remaining))

def norm(value):
    text = unicodedata.normalize('NFKC', value or '')
    text = ''.join(char for char in text
                   if unicodedata.category(char) != 'Cf')
    text = re.sub(r'(?:\W|_)*\d+\s+of\s+\d+(?:\W|_)*$', '', text, flags=re.I)
    text = re.sub(r'[^\w\s]', ' ', text, flags=re.UNICODE)
    return re.sub(r'\s+', ' ', text).strip().lower()

def option_matches(option_text, answer_text):
    option, answer = norm(option_text), norm(answer_text)
    if not option or not answer:
        return False
    return (fuzz.token_set_ratio(option, answer) >= 80 or
            fuzz.partial_ratio(option, answer) >= 85)

def best_option_matches(options, answers):
    """Find a highest scoring one-to-one assignment for multi-select keys."""
    answer_scores = []
    for answer in answers:
        answer_norm = norm(answer)
        scores = []
        for option in options:
            option_norm = norm(option.inner_text())
            ratio_score = fuzz.ratio(option_norm, answer_norm) if option_norm and answer_norm else 0
            token_score = fuzz.token_set_ratio(option_norm, answer_norm) if option_norm and answer_norm else 0
            partial_score = fuzz.partial_ratio(option_norm, answer_norm) if option_norm and answer_norm else 0
            scores.append((ratio_score * 1_000_000 + token_score * 1000 + partial_score)
                          if token_score >= 80 or partial_score >= 85 else None)
        answer_scores.append(scores)

    order = sorted(range(len(answers)),
                   key=lambda i: sum(score is not None for score in answer_scores[i]))
    best_key = (-1, -1.0)
    optimal = []

    def search(position, used, chosen, matched, score_sum):
        nonlocal best_key, optimal
        if position == len(order):
            key = (matched, score_sum)
            if key > best_key:
                best_key, optimal = key, [tuple(chosen)]
            elif key == best_key and len(optimal) < 64:
                optimal.append(tuple(chosen))
            return
        answer_index = order[position]
        search(position + 1, used, chosen, matched, score_sum)
        for option_index, score in enumerate(answer_scores[answer_index]):
            if score is None or option_index in used:
                continue
            search(position + 1, used | {option_index},
                   chosen + [option_index], matched + 1, score_sum + score)

    search(0, set(), [], 0, 0.0)
    if not optimal:
        return []
    # Click only options present in every equally good assignment.
    common = set(optimal[0])
    for assignment in optimal[1:]:
        common.intersection_update(assignment)
    return [options[index] for index in sorted(common)]

def visible_enabled(locator):
    for i in range(locator.count()):
        item = locator.nth(i)
        try:
            if item.is_visible() and not item.is_disabled():
                yield item
        except Exception:
            pass

def overlaps_viewport(element):
    try:
        return bool(element.evaluate('''e => {
            const w = e.ownerDocument.defaultView;
            const r = e.getBoundingClientRect();
            if (r.width <= 0 || r.height <= 0 || r.right <= 0 || r.bottom <= 0 ||
                r.left >= w.innerWidth || r.top >= w.innerHeight) return false;
            let node = e;
            while (node) {
                if (node.nodeType === 1) {
                    const style = w.getComputedStyle(node);
                    if (node.getAttribute('aria-hidden') === 'true' ||
                        style.display === 'none' || style.visibility === 'hidden' ||
                        Number(style.opacity) === 0) return false;
                    node = node.parentElement || node.getRootNode().host || null;
                } else node = node.host || null;
            }
            return true;
        }'''))
    except Exception:
        return False

def visible_in_component(element):
    """Check render visibility without discarding below-fold child controls."""
    try:
        if not element.is_visible():
            return False
        return bool(element.evaluate('''e => {
            const w = e.ownerDocument.defaultView;
            let node = e;
            while (node) {
                if (node.nodeType === 1) {
                    const style = w.getComputedStyle(node);
                    if (node.getAttribute('aria-hidden') === 'true' ||
                        style.display === 'none' || style.visibility === 'hidden' ||
                        Number(style.opacity) === 0) return false;
                    node = node.parentElement || node.getRootNode().host || null;
                } else node = node.host || null;
            }
            return true;
        }'''))
    except Exception:
        return False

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

def question_text(frame, container=None):
    container = container or active_question_container(frame)
    if not container:
        return ''
    for selector in ('.mcq__body-inner', '.component__body-inner',
                     '.question-body', '.component__body', '.article__content'):
        try:
            texts = [item.inner_text().strip()
                     for item in container.locator(selector).all()
                     if overlaps_viewport(item)]
            texts = [text for text in texts if len(text) > 15]
            if texts:
                return max(texts, key=len)
        except Exception:
            pass
    return container.inner_text().strip()

def active_question_container(frame):
    """Return only the component belonging to the active question button."""
    try:
        number = active_number(frame)
        if number is None:
            return None
        blocks = frame.locator('.component.is-question')
        if blocks.count() < number:
            return None
        item = blocks.nth(number - 1)
        if overlaps_viewport(item):
            return item
    except Exception:
        pass
    return None

def wait_for_active_question(frame, expected_number=None, seconds=6):
    """Wait until the selected question's matching component settles onscreen."""
    end = time.monotonic() + seconds
    last_state = None
    stable = 0
    while time.monotonic() < end:
        number = active_number(frame)
        container = active_question_container(frame)
        if (container and number is not None and
                (expected_number is None or number == expected_number)):
            box = container.bounding_box()
            text = question_text(frame, container)
            state = (number, norm(text), round(box['x'], 0), round(box['y'], 0))
            if state == last_state:
                stable += 1
            else:
                last_state, stable = state, 0
            if text and stable >= 2:
                return container
        else:
            last_state, stable = None, 0
        pause(.15)
    return None

def active_options(frame, container=None):
    container = container or active_question_container(frame)
    if not container:
        return []
    options = []
    for item in container.locator('.mcq__item.js-mcq-item').all():
        if visible_in_component(item):
            options.append(item)
    return options

def matching_pairs(container):
    """Return category/option button pairs for Adapt objectMatching blocks."""
    cats = list(visible_enabled(container.locator('.objectMatching-category-item')))
    opts = list(visible_enabled(container.locator('.objectMatching-option-item')))
    return cats, opts

def solve_matching(page, initial_url, frame, container, mapping):
    cats, opts = matching_pairs(container)
    for left_text, right_text in mapping.items():
        cat = next((x for x in cats
                    if norm(x.inner_text()).startswith(norm(left_text))), None)
        option_text = right_text
        if not cat:
            cat = next((x for x in cats
                        if norm(x.inner_text()).startswith(norm(right_text))), None)
            option_text = left_text
        opt = next((x for x in opts if norm(option_text) in norm(x.inner_text())), None)
        if not cat or not opt:
            return False
        click_inside_exam(page, initial_url, frame, cat, 'matching-category')
        click_inside_exam(page, initial_url, frame, opt, 'matching-option')
    return True

def matching_map_for(entry, candidates=(), container=None):
    mapping = entry.get('matching_map') or {}
    if not mapping:
        # A few order questions publish their key as a sequence in the prompt.
        sequence = re.findall(r'\bStep\s*(\d+)\s+([A-Z][A-Z0-9_-]*)\b',
                              entry.get('prompt', ''), re.I)
        mapping = {f'Step {step}': message for step, message in sequence}
    if mapping or not container:
        return mapping

    cats, opts = matching_pairs(container)
    cat_texts = [norm(item.inner_text()) for item in cats]
    opt_texts = [norm(item.inner_text()) for item in opts]
    if all(any(message in cat for cat in cat_texts)
           for message in ('dhcpdiscover', 'dhcpoffer', 'dhcprequest', 'dhcpack')):
        semantic = {
            'DHCPDISCOVER': ('client initiating', 'find a dhcp server'),
            'DHCPOFFER': ('server responding', 'initial request'),
            'DHCPREQUEST': ('client accepting', 'ip address provided'),
            'DHCPACK': ('server confirming', 'lease has been accepted'),
        }
        inferred = {}
        for message, clues in semantic.items():
            option = next((text for text in opt_texts
                           if all(clue in text for clue in clues)), None)
            if not option:
                inferred = {}
                break
            inferred[message] = option
        if inferred:
            return inferred

    for candidate in candidates:
        related = candidate.get('matching_map') or {}
        if not related:
            continue
        keys = [norm(value) for value in related]
        values = [norm(value) for value in related.values()]
        direct = (all(any(cat.startswith(key) for key in keys) for cat in cat_texts) and
                  all(any(value in option for option in opt_texts) for value in values))
        reverse = (all(any(cat.startswith(value) for value in values) for cat in cat_texts) and
                   all(any(key in option for option in opt_texts) for key in keys))
        if direct or reverse:
            return related
    return {}

def dropdown_answer_for(description):
    text = norm(description)
    if 'other config flag' in text or 'information request' in text or 'autoconfig' in text:
        return 'Stateless DHCPv6'
    if ('m flag' in text or 'pool of addresses' in text or
            'address dhcp command' in text):
        return 'Stateful DHCPv6'
    return None

def solve_dropdown_matching(page, initial_url, frame, container):
    """Solve Adapt matching dropdown rows from their visible prompt text."""
    dropdowns = container.locator('matching-dropdown-view.matching__item_main').all()
    if not dropdowns:
        return False, 0
    selected = 0
    for dropdown in dropdowns:
        try:
            title = dropdown.evaluate("e => e.shadowRoot?.querySelector('.matching__item-title')?.innerText || ''").strip()
            answer = dropdown_answer_for(title)
            if not answer:
                return False, selected
            button = dropdown.locator('button.dropdown__btn.js-dropdown-btn')
            if button.count() != 1:
                return False, selected
            current = button.first.inner_text().strip()
            if current == answer:
                selected += 1
                continue
            click_inside_exam(page, initial_url, frame, button.first, 'matching-dropdown')
            choices = dropdown.locator('[role="option"]')
            choice = next((item for item in choices.all()
                           if norm(item.inner_text()).startswith(norm(answer))), None)
            if not choice:
                return False, selected
            click_inside_exam(page, initial_url, frame, choice, 'matching-dropdown-option')
            current = button.first.inner_text().strip()
            if current != answer:
                return False, selected
            selected += 1
        except Exception as exc:
            print(f'matching dropdown selection failed: {exc}')
            return False, selected
    return True, selected

def option_selected(option):
    try:
        if option.get_attribute('aria-checked') == 'true':
            return True
        if 'selected' in (option.get_attribute('class') or '').lower():
            return True
        for control in option.locator('input[type="radio"], input[type="checkbox"]').all():
            if control.is_checked():
                return True
    except Exception:
        pass
    return False

def active_number(frame):
    try:
        active = frame.locator('button.block-button.active-block').all()
        if len(active) != 1:
            return None
        match = re.fullmatch(r'\s*Q\s*(\d+)\s*', active[0].inner_text(), re.I)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    return None

def progress(frame):
    number = active_number(frame)
    total = sum(1 for item in frame.locator('button.block-button').all()
                if re.fullmatch(r'Q\s*\d+', item.inner_text().strip(), re.I))
    return (number, total) if number is not None and total else None

def item_intersects_active_block(item, frame):
    container = active_question_container(frame)
    block = container.bounding_box() if container else None
    box = item.bounding_box()
    return bool(block and box and
                box['x'] < block['x'] + block['width'] and
                box['x'] + box['width'] > block['x'] and
                box['y'] < block['y'] + block['height'] and
                box['y'] + box['height'] > block['y'])

def enabled_submit(frame):
    if active_block_label(frame).casefold() == 'submit page':
        return None
    container = active_question_container(frame)
    if not container:
        return None
    block = container.bounding_box()
    if not block:
        return None
    try:
        for item in visible_enabled(frame.locator('button.submit-button')):
            box = item.bounding_box()
            horizontal_gap = (max(block['x'] - (box['x'] + box['width']),
                                  box['x'] - (block['x'] + block['width']), 0)
                              if box else float('inf'))
            vertical_gap = (max(block['y'] - (box['y'] + box['height']),
                                box['y'] - (block['y'] + block['height']), 0)
                            if box else float('inf'))
            # Adapt places this footer button just below the question root.
            if (horizontal_gap <= 120 and vertical_gap <= 80 and
                    'is-disabled' not in (item.get_attribute('class') or '')):
                return item
    except Exception:
        pass
    return None

def skip_question(frame, page, initial_url):
    # Click the exact iframe control and wait for the block transition.
    before_number = active_number(frame)
    before_text = question_text(frame)
    if before_number is None or active_question_container(frame) is None:
        return False
    for selector in ('button', 'label'):
        for item in visible_enabled(frame.locator(selector)):
            try:
                text = item.inner_text()
            except Exception:
                continue
            if (not re.fullmatch(r'\s*skip\s+question\s*', text, re.I) or
                    not item_intersects_active_block(item, frame)):
                continue
            try:
                click_inside_exam(page, initial_url, frame, item, 'skip-question')
            except Exception as exc:
                print(f'PAUSED: Skip Question click failed: {exc}')
                return False
            submit = enabled_submit(frame)
            if not submit or active_number(frame) != before_number:
                print('PAUSED: Skip Question was selected but its active question Submit is unavailable.')
                return False
            pause(random.uniform(3, 6))
            try:
                click_inside_exam(page, initial_url, frame, submit,
                                  'submit-skipped-question')
            except Exception as exc:
                print(f'PAUSED: Skip Question Submit failed: {exc}')
                return False
            if wait_for_block_transition(frame, before_number, before_text):
                return True
            print('PAUSED: Skip Question was submitted, but the active question did not change within 6s.')
            return False
    return False

def wait_for_block_transition(frame, before_number, before_text, seconds=6):
    """Wait for the new active block to finish moving into the viewport."""
    end = time.monotonic() + seconds
    prior_text = norm(before_text)
    last_state = None
    stable = 0
    while time.monotonic() < end:
        label = active_block_label(frame)
        current_number = active_number(frame)
        if label == 'Submit Page' and before_number is not None:
            return True
        container = active_question_container(frame)
        if not container:
            pause(.15)
            continue
        current_text = question_text(frame)
        changed_number = (current_number is not None and
                          current_number != before_number)
        changed_prompt = bool(current_text and norm(current_text) != prior_text)
        box = container.bounding_box()
        state = (current_number, norm(current_text),
                 round(box['x'], 0), round(box['y'], 0))
        if state == last_state:
            stable += 1
        else:
            last_state, stable = state, 0
        if stable >= 2 and (changed_number or changed_prompt):
            return True
        pause(.15)
    return False

def active_block_label(frame):
    try:
        active = frame.locator('button.block-button.active-block').all()
        return active[0].inner_text().strip() if len(active) == 1 else ''
    except Exception:
        return ''

def unanswered_question_numbers(frame):
    numbers = []
    try:
        for item in frame.locator('button.block-button').all():
            label = item.get_attribute('aria-label') or ''
            match = re.fullmatch(r'unanswered\s+Question\s+(\d+)', label, re.I)
            if match:
                numbers.append(int(match.group(1)))
    except Exception:
        pass
    return numbers

def activate_question_block(page, initial_url, frame, number):
    """Select one iframe question block, then wait for its matching component."""
    guard(page, initial_url, frame)
    if active_number(frame) == number:
        return wait_for_active_question(frame, number, 6)
    target = next((item for item in frame.locator('button.block-button').all()
                   if item.inner_text().strip() == f'Q{number}'), None)
    if not target:
        return None
    # The course-outline search pane can intercept pointer clicks on this nav.
    target.evaluate('(e) => e.click()')
    guard(page, initial_url, frame)
    return wait_for_active_question(frame, number, 6)

def view_id(url):
    match = re.search(r'[?&]view=([^&#]+)', url or '', re.I)
    return match.group(1) if match else None

def guard(page, initial_url, frame):
    check_stop()
    """Raise before any click if Chrome left the original exam view."""
    captured_view = view_id(initial_url)
    if (not captured_view or page.url != initial_url or
            view_id(page.url) != captured_view):
        raise RuntimeError(f'page URL changed: {initial_url} -> {page.url}')
    if 'authoring-resources' not in frame.url.lower():
        raise RuntimeError(f'exam iframe changed: {frame.url}')
    if not exam_context_ok(page, frame):
        raise RuntimeError('Checkpoint Exam context is no longer active')

def click_inside_exam(page, initial_url, frame, element, action):
    """Safely click an iframe element, never forcing through an overlay."""
    guard(page, initial_url, frame)
    if action in ('submit', 'final-submit') and active_block_label(frame).casefold() == 'submit page':
        raise RuntimeError('final Submit Page controls are never clicked by this solver')
    try:
        tag = element.evaluate('(e) => e.tagName')
    except Exception:
        tag = 'UNKNOWN'
    cls = element.get_attribute('class') or ''
    text = re.sub(r'\s+', ' ', element.inner_text() or '').strip()[:120]
    print(f'ACTION {action}: <{tag.lower()}> class={cls!r} text={text!r} frame={frame.url}')
    try:
        element.scroll_into_view_if_needed(timeout=2000)
        element.wait_for(state='visible', timeout=2000)
        if element.is_disabled():
            raise RuntimeError(f'{action} element became disabled')
        guard(page, initial_url, frame)
        element.click(timeout=3000)
    except Exception as exc:
        if action != 'option':
            raise
        guard(page, initial_url, frame)
        if action == 'option' and option_selected(element):
            print(f'ACTION {action}: option became selected before fallback; leaving it selected.')
            guard(page, initial_url, frame)
            return
        print(f'ACTION {action}: pointer click was blocked; dispatching click on the guarded iframe element ({exc})')
        labels = element.locator('label.js-item-label') if action == 'option' else None
        if action == 'option' and (labels is None or labels.count() != 1):
            raise RuntimeError('option click fallback requires one visible option label')
        fallback = labels.first if labels is not None else element
        fallback.evaluate('(e) => e.click()')
        if not option_selected(element):
            raise RuntimeError('option label fallback did not select the matched option')
    guard(page, initial_url, frame)

def wait_for_next(page, initial_url, frame, before_text, before_progress, seconds=5):
    end = time.monotonic() + seconds
    last = None
    stable = 0
    while time.monotonic() < end:
        guard(page, initial_url, frame)
        if active_block_label(frame).casefold() == 'submit page':
            return '', None
        container = active_question_container(frame)
        if not container:
            pause(.15)
            continue
        text = question_text(frame, container)
        now = progress(frame)
        active = active_number(frame)
        box = container.bounding_box()
        state = (norm(text), now, active,
                 round(box['x'], 0), round(box['y'], 0))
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
        pause(.15)
    return '', progress(frame)

def main():
    RUNTIME.mkdir(parents=True, exist_ok=True)
    data = json.loads(BANK.read_text(encoding='utf8'))
    answers = [q for exam in data.get('exams', {}).values()
               for q in exam.get('questions', [])]
    unmatched, events = [], []
    processed = matched = 0
    exit_code = 0
    try:
        check_stop()
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.connect_over_cdp('http://localhost:9222')
            except Exception as exc:
                print('ERROR CDP:', exc); return 2
            candidates = []
            for ctx in browser.contexts:
                for candidate_page in ctx.pages:
                    if ('netacad.com' not in candidate_page.url.lower() or
                            'launch' not in candidate_page.url.lower() or
                            not view_id(candidate_page.url)):
                        continue
                    for candidate_frame in candidate_page.frames:
                        if ('authoring-resources' in candidate_frame.url.lower() and
                                exam_context_ok(candidate_page, candidate_frame)):
                            candidates.append((candidate_page, candidate_frame))
            if not candidates:
                print('ERROR: no active NetAcad Checkpoint Exam iframe found; no page was touched')
                return 2
            if len(candidates) > 1:
                views = [view_id(candidate_page.url)
                         for candidate_page, _ in candidates]
                print(f'ERROR: multiple active Checkpoint Exam iframes found ({views}); no page was touched')
                return 2
            page, frame = candidates[0]
            initial_url = page.url
            initial_view = view_id(initial_url)
            if not initial_view:
                print(f'ERROR: active exam tab has no view ID: {initial_url}')
                return 2
            print(f'GUARD initial page URL={initial_url} view={initial_view}')

            number, total = 1, 213
            reviewed_numbers = set()
            while number <= total:
                try:
                    guard(page, initial_url, frame)
                except Exception as exc:
                    print(f'STOP: {exc}')
                    break
                if active_block_label(frame).casefold() == 'submit page':
                    pending = [n for n in unanswered_question_numbers(frame)
                               if n not in reviewed_numbers]
                    if not pending:
                        print('Submit Page is active and no unreviewed unanswered question blocks remain; stopped before final submission.')
                        break
                    number = pending[0]
                    container = activate_question_block(page, initial_url, frame, number)
                    if not container:
                        print(f'PAUSED: Q{number} did not settle in the iframe viewport.')
                        break
                    reviewed_numbers.add(number)
                else:
                    container = wait_for_active_question(frame)
                    if not container:
                        print('WAIT: active question component did not settle inside the iframe viewport.')
                        pause(.2); continue
                    active = active_number(frame)
                    if active is None:
                        print('PAUSED: no active question block; stopped without touching Submit Page controls.')
                        break
                    number = active
                    reviewed_numbers.add(number)
                current = question_text(frame, container)
                if not current:
                    pause(.2); continue
                p = progress(frame); active = active_number(frame)
                if p: number, total = p
                elif active: number = active
                options = active_options(frame, container)
                matching = data.get('matching_map') if container else None
                if container and 'objectmatching' in (container.get_attribute('class') or '').lower():
                    # Matchings are stored on the canonical bank record by prompt.
                    best_match = max(answers, key=lambda q: fuzz.token_set_ratio(norm(q.get('prompt')), norm(current)))
                    matching = matching_map_for(best_match, answers, container)
                    if matching and solve_matching(page, initial_url, frame, container, matching):
                        line = f'[Q{number}] MATCHING selected={len(matching)}'
                        events.append(line); print(line); processed += 1
                        pause(random.uniform(3, 6))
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
                        if active_block_label(frame).casefold() == 'submit page':
                            continue
                        if changed or (before_progress and after_progress and after_progress[0] > before_progress[0]):
                            number = after_progress[0] if after_progress else number + 1
                            if after_progress: total = after_progress[1]
                            continue
                    else:
                        unmatched.append({'q_index': number, 'question': current, 'reason': 'matching_not_solved'})
                        if not skip_question(frame, page, initial_url): break
                        processed += 1
                    continue
                if (container and 'matching' in (container.get_attribute('class') or '').lower() and
                        container.locator('matching-dropdown-view.matching__item_main').count()):
                    solved, selected = solve_dropdown_matching(page, initial_url,
                                                                frame, container)
                    if not solved:
                        unmatched.append({'q_index': number, 'question': current,
                                          'reason': 'dropdown_matching_not_solved',
                                          'selected': selected})
                        if not skip_question(frame, page, initial_url):
                            print('PAUSED: dropdown matching needs manual review.')
                            break
                        processed += 1
                        continue
                    line = f'[Q{number}] DROPDOWN MATCHING selected={selected}'
                    events.append(line); print(line)
                    processed += 1; matched += 1
                    pause(random.uniform(3, 6))
                    submit = enabled_submit(frame)
                    if not submit:
                        unmatched.append({'q_index': number, 'question': current,
                                          'reason': 'submit_disabled_after_dropdown_matching'})
                        break
                    before_progress = progress(frame)
                    try:
                        click_inside_exam(page, initial_url, frame, submit, 'submit')
                        changed, after_progress = wait_for_next(
                            page, initial_url, frame, current, before_progress, 8)
                    except Exception as exc:
                        print(f'STOP dropdown matching Submit: {exc}'); break
                    if active_block_label(frame).casefold() == 'submit page':
                        continue
                    if changed or (before_progress and after_progress and
                                   after_progress[0] > before_progress[0]):
                        number = after_progress[0] if after_progress else number + 1
                        if after_progress: total = after_progress[1]
                        continue
                    print(f'[Q{number}] no new question appeared; paused safely')
                    break
                has_published_activity_answer = (
                    'pt activity' in norm(current) and any(
                        q.get('answers') and
                        fuzz.token_set_ratio(norm(q.get('prompt')), norm(current)) >= 80
                        for q in answers))
                if not options or ('pt activity' in norm(current) and
                                   not has_published_activity_answer):
                    unmatched.append({'q_index': number, 'question': current,
                                      'reason': 'manual_activity_or_non_mcq'})
                    line = f'[Q{number}] MANUAL (activity/drag-and-drop/no MCQ options)'
                    events.append(line); print(line)
                    if not skip_question(frame, page, initial_url):
                        print('PAUSED: Skip Question unavailable or transition was not confirmed; stopped safely.')
                        break
                    processed += 1
                    continue
                else:
                    best = max(answers, key=lambda q: fuzz.token_set_ratio(
                        norm(q.get('prompt')), norm(current)))
                    score = fuzz.token_set_ratio(norm(best.get('prompt')), norm(current))
                    expected = best.get('answers', [])
                    selected = 0
                    click_errors = []
                    if score >= 80 and expected:
                        wanted = best_option_matches(options, expected)
                        for option in options:
                            if option_selected(option) and option not in wanted:
                                try:
                                    click_inside_exam(page, initial_url, frame, option,
                                                      'clear-unmatched-option')
                                except Exception as exc:
                                    click_errors.append(f'could not clear prior choice: {exc}')
                        for option in wanted:
                            text = option.inner_text()
                            try:
                                if not option_selected(option):
                                    click_inside_exam(page, initial_url, frame, option, 'option')
                                if option_selected(option):
                                    selected += 1
                                else:
                                    click_errors.append(f'click returned without selection: {text[:160]}')
                            except Exception as exc:
                                click_errors.append(f'{text[:120]}: {exc}')
                                print(f'[Q{number}] option click failed: {exc}')
                    if score < 80 or not expected or selected < len(expected):
                        record = {'q_index': number, 'question': current,
                                  'score': score, 'reason': 'unmatched_or_not_selected'}
                        if selected < len(expected):
                            record['stored_answers'] = expected
                            record['visible_options'] = [
                                option.inner_text().strip() for option in options]
                            if click_errors:
                                record['click_errors'] = click_errors
                        unmatched.append(record)
                        line = f'[Q{number}] UNMATCHED score={score:.1f} selected={selected}'
                        events.append(line); print(line)
                        if 0 < selected < len(expected):
                            print(f'[Q{number}] partial answer selection; paused for review.')
                            break
                        if not skip_question(frame, page, initial_url):
                            print('PAUSED: Skip Question unavailable or transition was not confirmed; stopped safely.')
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
                pause(random.uniform(3, 6))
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
                if active_block_label(frame).casefold() == 'submit page':
                    continue
                if changed or (before_progress and after_progress and after_progress[0] > before_progress[0]):
                    number = after_progress[0] if after_progress else number + 1
                    if after_progress: total = after_progress[1]
                    continue
                if number >= total:
                    print('Final Submit reached; stopping inside the exam iframe.')
                    break
                print(f'[Q{number}] no new question appeared; paused safely')
                break
    except KeyboardInterrupt:
        print('Stopped by user.')
        exit_code = 130
    finally:
        UNMATCHED.write_text(json.dumps(unmatched, ensure_ascii=False, indent=2), encoding='utf8')
        summary = f'processed={processed} matched={matched} unmatched={len(unmatched)}; iframe-only run'
        RESULTS.write_text('\n'.join(events + [summary]) + '\n', encoding='utf8')
        print(summary)
    return exit_code

if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    if '--verify' in sys.argv[1:]:
        from solver import AnswerBank, verify_offline
        raise SystemExit(verify_offline(AnswerBank(BANK)))
    if '--install-chromium' in sys.argv[1:]:
        from playwright.__main__ import main as playwright_main
        sys.argv = ['playwright', 'install', 'chromium']
        playwright_main()
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('Stopped by user.')
        raise SystemExit(130)
