# Security

## Report a problem

Please do not open a public issue. Use **Security > Report a vulnerability** on the GitHub page of this repository. Describe the steps and leave out real secrets. Only the newest version gets fixes.

## What the app protects against

- Other websites in your browser: foreign `Host`, `Origin` and `Sec-Fetch-Site` values are refused (`guard.py`), which covers cross-site requests and DNS rebinding.
- Lost or half-written data: changes are locked, written in one step and backed up (`vault.py`).
- Skill files acting as web pages: they are only served as plain text downloads.
- Obvious bad skills: `skills_scan.py` blocks known dangerous patterns until you override it.

## What it does not protect against

- Programs running under your user account, or anyone with access to it. The store is plain text and the API has no login.
- Exposure on a network. Keep it on 127.0.0.1.
- A skill that hides its intent from a pattern search.
