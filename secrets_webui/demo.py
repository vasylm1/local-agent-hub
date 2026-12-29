# SPDX-License-Identifier: AGPL-3.0-or-later
"""Made-up data for trying the app. Every value says that it is an example."""

import datetime
import os
from pathlib import Path

SECRETS = {
    "github": {"token": "example-github-token", "webhook_secret": "example-webhook-secret"},
    "openai": {"api_key": "example-openai-key"},
    "cloudflare": {"zone_id": "example-zone", "api_token": "example-cloudflare-token"},
    "telegram": {"bot_token": "example-bot-token", "chat_id": "123456"},
    "smtp": {"host": "mail.example.com", "user": "hello@example.com", "password": "example-mail-password"},
    "home assistant": {"url": "http://homeassistant.example:8123", "token": "example-long-lived-token"},
    "proxmox": {"host": "pve.example", "token_id": "root@pam!example", "token_secret": "example-token-secret"},
    "server ssh": {"key": "-----BEGIN EXAMPLE KEY-----\nnot a real key\n-----END EXAMPLE KEY-----\n"},
    "postgres": {"user": "app", "password": "example-database-password"},
    "web shop": {"stripe_key": "example-stripe-key", "admin_password": "example-admin-password"},
}
STYLE = {"web shop": {"category": "Work", "hue": "yellow", "icon": "briefcase"}}
EXPIRES_IN_DAYS = {("github", "token"): 6, ("cloudflare", "api_token"): 120, ("smtp", "password"): -2}
RULES = "# My rules\n\n- Run the tests before you say that something is done.\n- Ask before you delete data.\n- Keep keys in the vault, never in code.\n"
TONE = "# How to talk to me\n\nShort and direct. Say so when you are **not sure**.\n"
SKILL = "---\nname: {name}\ndescription: {about}\n---\n\n# {title}\n\n{body}\n"
SKILLS = [
    ("meeting-notes", "Turns rough notes into decisions, owners and dates", "List the decisions first. Give every task one owner and one date."),
    ("release-notes", "Writes release notes that people without the code can follow", "Say what changed for the reader. Leave out internal names."),
]


def fill(folder):
    """Point every folder the app uses into `folder` and write the examples there."""
    folder = Path(folder)
    os.environ.update(SECRETS_DIR=str(folder / "vault"), SKILLS_DATA_DIR=str(folder / "data"))
    from . import skills_install, vault

    for tool in skills_install.TOOLS:
        os.environ[f"SKILLS_{tool.upper()}_DIR"] = str(folder / tool / "skills")
    for tool in ("claude", "codex", "hermes"):  # the others count as not installed
        (folder / tool).mkdir(parents=True)

    (folder / "claude" / "CLAUDE.md").write_text(RULES, encoding="utf-8")
    (folder / "hermes" / "SOUL.md").write_text(TONE, encoding="utf-8")
    os.environ.pop("AGENT_FILES", None)

    store, who = vault.Vault(folder / "vault"), "browser"
    today = datetime.date.today()
    store.import_(who, {"github": {"token": "example-old-token"}, "openai": SECRETS["openai"]})
    store.import_(who, SECRETS, replace=True)  # a second version, so there is something to restore
    for name, look in STYLE.items():
        store.set_look(who, name, look)
    for (section, key), days in EXPIRES_IN_DAYS.items():
        store.set_expiry(who, section, key, (today + datetime.timedelta(days=days)).isoformat())
    for name, about, body in SKILLS:
        file = folder / "data" / "sources" / "examples" / name / "SKILL.md"
        file.parent.mkdir(parents=True)
        file.write_text(SKILL.format(name=name, about=about, title=name.replace("-", " ").capitalize(), body=body), encoding="utf-8")
    (folder / "data" / "sources.json").write_text('{"sources": [{"id": "examples", "label": "Examples"}]}', encoding="utf-8")
