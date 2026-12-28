# Contributing

Bug reports, ideas, translation corrections and pull requests are welcome. Never paste real secrets.

For larger changes, open an issue first so we can agree on the idea. By sending a pull request you agree that your work is published under the [AGPL-3.0-or-later](LICENSE), the license of this project.

- Tests: `.venv/bin/python -m pytest`. They use temporary folders and never touch your own vault.
- Browser tests: `.venv/bin/pip install playwright && .venv/bin/playwright install chromium`, then run the tests again. Without Playwright they are skipped.
- Add a test that fails before the fix and passes after it.
- Interface texts live in `static/assets/i18n/`. Every language needs every text; the tests check this.
- Pages load nothing from outside and contain no inline scripts.

| File | Purpose |
|---|---|
| `app.py` | Secrets API and pages |
| `guard.py` | Refuses other websites, sets security headers |
| `vault.py`, `secretstore.py` | Storage with locks and backups; the file format |
| `skills_api.py`, `skills_scan.py`, `skills_install.py` | Skill catalog, safety scan, command line installer |
