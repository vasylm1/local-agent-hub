# Contributing

Bug reports, ideas, translation corrections and pull requests are welcome. Never paste real secrets.

For larger changes, open an issue first so we can agree on the idea. By sending a pull request you agree that your work is published under the [AGPL-3.0-or-later](LICENSE), the license of this project.

- Tests: `.venv/bin/python -m pytest`. They use temporary folders and never touch your own vault.
- Browser tests: `.venv/bin/pip install playwright && .venv/bin/playwright install chromium`, then run the tests again. Without Playwright they are skipped.
- `tests/test_every_control.py` fails when a page has a button, link, field or menu that no step uses. Add a step there for each new one.
- Add a test that fails before the fix and passes after it.
- Interface texts live in `local_agent_hub/static/assets/i18n/`. Every language needs every text; the tests check this.
- Pages load nothing from outside and contain no inline scripts.

| File in `local_agent_hub/` | Purpose |
|---|---|
| `app.py` | API and pages |
| `guard.py` | Refuses other websites, sets security headers |
| `access.py` | Sessions, tokens and questions: who may read or save what |
| `vault.py` | Everything about the vault: secrets, dates, looks, tokens, backups, password |
| `activity.py`, `crypto.py`, `secretstore.py` | Used by the vault: the activity log, encryption, the plain file format |
| `errors.py` | The ways to refuse, each with its HTTP code |
| `transfer.py` | Import and export |
| `skills_catalog.py`, `skills_scan.py` | Everything about skills: sources, index, installing; the safety scan |
| `skills_sync.py`, `skills_topics.py` | Keeping the catalog and the tools in step; what a skill is about |
| `skills_api.py`, `skills_install.py` | The catalog over HTTP; the command line installer |
| `client.py`, `cli.py` | The `secret` command |
| `demo.py` | Made-up data for `--demo` |
| `static/assets/server.js` | The only file that talks to the server: errors, unlocking, downloads |
| `static/assets/skills-map.js` | The skills as a mind map |
| `static/assets/looks.js` | Category, colour and picture of a section |
| `static/assets/app.css` | Styles, one place per element |

`demo/` builds the online demo: the same pages with a pretend server inside them. `tests/test_contract.py` sends one list of requests to both and compares the answers. When an endpoint changes, add it there and change `demo/fake-api.js`.
