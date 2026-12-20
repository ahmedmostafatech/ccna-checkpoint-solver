# Optional local source files

`build_answers.py` can parse these offline HTML inputs when they are available:

- `modules_07_09.html`
- `modules_10_13.html`
- `modules_14_16.html`

The files are intentionally not bundled because they are third-party copies. Place your own lawful, reviewed copies here, then run `python build_answers.py`. If the files are absent, use `python build_answers.py --scrape-missing` only when you explicitly want to fetch the configured public URLs. Browser dumps, cookies, account data, and session files do not belong in this directory.
