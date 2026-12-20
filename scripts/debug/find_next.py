from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://localhost:9222")
    page = next(pg for ctx in b.contexts for pg in ctx.pages if "netacad.com" in pg.url)

    print("=== PARENT PAGE BUTTONS ===")
    for btn in page.locator("button, a").all():
        try:
            if not btn.is_visible(): continue
            txt = (btn.inner_text() or "").strip().replace("\n", " ")
            aria = btn.get_attribute("aria-label") or ""
            cls = btn.get_attribute("class") or ""
            if any(k in (txt + aria + cls).lower() for k in ["next", "arrow", "right", "forward", "skip", "question", "submit"]):
                print(f"PAGE | aria={aria!r} | class={cls!r} | text={txt[:40]!r}")
        except: pass

    print("\n=== IFRAME BUTTONS ===")
    f = next((fr for fr in page.frames if "authoring-resources" in fr.url), None)
    if f:
        for btn in f.locator("button").all():
            try:
                if not btn.is_visible(): continue
                txt = (btn.inner_text() or "").strip().replace("\n", " ")
                aria = btn.get_attribute("aria-label") or ""
                cls = btn.get_attribute("class") or ""
                print(f"IFRAME | aria={aria!r} | class={cls!r} | text={txt[:40]!r}")
            except: pass
