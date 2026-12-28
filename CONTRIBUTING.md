# Contributing

Bug reports, ideas, translation corrections and pull requests are welcome. Never paste real secrets.

For larger changes, open an issue first so we can agree on the idea. By sending a pull request you agree that your work is published under the [AGPL-3.0-or-later](LICENSE), the license of this project.

- Tests: `.venv/bin/python -m pytest`. They use temporary folders and never touch your own vault.
- Browser tests: `.venv/bin/pip install playwright && .venv/bin/playwright install chromium`, then run the tests again. Without Playwright they are skipped.
- `tests/test_every_control.py` fails when a page has a button, link, field or menu that no step uses. Add a step there for each new one.
- Add a test that fails before the fix and passes after it.
- Interface texts live in `secrets_webui/static/assets/i18n/`. Every language needs every text; the tests check this.
- Pages load nothing from outside and contain no inline scripts.

| File in `secrets_webui/` | Purpose |
|---|---|
| `app.py` | API and pages |
| `guard.py` | Refuses other websites, sets security headers |
| `access.py` | Sessions, tokens, questions and the activity log |
| `vault.py`, `crypto.py`, `secretstore.py` | Storage with locks and backups; encryption; the plain file format |
| `transfer.py` | Import and export |
| `skills_api.py`, `skills_scan.py`, `skills_install.py` | Skill catalog, safety scan, command line installer |
| `client.py`, `cli.py`, `mcp_server.py` | The `secret` command and the MCP server |
| `demo.py` | Made-up data for `--demo` |

`demo/` builds the online demo: the same pages with a pretend server inside them. When an endpoint changes, change `demo/fake-api.js` too.
