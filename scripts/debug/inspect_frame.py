from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.connect_over_cdp("http://localhost:9222")
    page = b.contexts[0].pages[0]
    f = [fr for fr in page.frames if "authoring-resources" in fr.url][0]

    print("=== TEXT PREVIEW ===")
    print(f.inner_text("body")[:800])

    print("\n=== INPUTS / BUTTONS ===")
    for el in f.locator("input, button, [role=radio], [role=checkbox]").all()[:20]:
        tag = el.evaluate("e => e.tagName")
        t = el.get_attribute("type") or ""
        cls = el.get_attribute("class") or ""
        txt = (el.inner_text() or "").strip().replace("\n", " ")[:40]
        print(f"{tag} | type={t} | class={cls} | text={txt}")
