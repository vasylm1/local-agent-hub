# Changelog

## 1.2.1

- A skill you add is shown right away. Before, filters that were still on could hide it.
- The question before deleting a section points to the backups on the Protection page.
- "Add or update a secret", "Import from a file" and "Add skills" are normal buttons now, not bars across the page.
- A new test uses every button, link, field and menu, both on this computer and over a home network.

## 1.2.0

- The Protection page lists earlier versions. Restore one, or download a copy of the vault.
- When you allow a tool, choose how long that lasts: only this time, 15 minutes, 1 hour or until you lock the vault.
- Preferences for that choice, the clipboard, hiding values, reminders and the number of backups.
- The API has its own page in the documentation.
- The pages use the full width of large screens. Sections are shown in columns.
- Opening a section is animated and moves only the cards below it.
- A hidden label no longer shows up on very wide screens.
- The browser tab has an icon.

## 1.1.0

- A master password can encrypt the vault, its backups and the activity log.
- Each script or AI tool can have its own token, limited to the sections you choose.
- Sections can ask you in the browser before a tool gets a value.
- The Protection page shows who read what and when.
- Expiry dates with a reminder 14 days before.
- Copied values are cleared from the clipboard after 30 seconds.
- Import from `.env`, Bitwarden and 1Password. Export a section as `.env`.
- Your own categories, colours and icons.
- New commands: `secret` uses a value without showing it, `secrets-webui-mcp` does the same for AI tools.
- Skills come only from links and files that you add. There are no preset sources any more.
- Install with `pipx`. `secrets-webui --demo` starts with made-up data.

## 1.0.0

First public version.

- Changes made at the same time no longer overwrite each other, and a failed save no longer empties the file.
- Every change keeps a backup of the previous version.
- Requests from other websites and unknown host names are refused.
- Skill files are served only as plain text downloads.
- A skill made to stall the safety scan is now blocked after 20 seconds.
- Values keep their final line breaks and Windows line endings.
- Interface and README in seven languages.
- One start script, working Docker files, pinned dependencies and automatic tests.
