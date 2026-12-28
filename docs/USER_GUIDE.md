# User guide

## What this app is for

Many tools need an API key or a token. People often keep them in chats, notes or config files, where they leak. This app keeps them in one private file on your computer, shows them only when you ask, and lets your scripts and AI tools fetch one when they need it.

It is made for one person on one computer. For a team, or for passwords you need on your phone, use a password manager.

```mermaid
flowchart LR
  you[You in the browser] --> app[App on 127.0.0.1]
  tools[Your scripts and AI tools] --> app
  app --> file[(secrets.md)]
  app --> backups[(backups)]
  other[Other websites] -. refused .-> app
```

## First steps

1. Start the app with `./run.sh` and open http://127.0.0.1:8766.
2. Open **Add or update a secret**. The section is usually the service, for example `github`. The key is what the value is, for example `token`.
3. Save. Click the section to see its keys, then **Show** or **Copy**.

To change a value, choose **Edit**, or save again with the same section and key.

## Skills

A skill is a folder with instructions that Claude Code or Codex can follow. Because the tool acts on those instructions, a bad skill can do harm.

1. Open **Skills** and choose **Update sources**. This downloads the repositories listed in your sources.
2. Check the mark on each skill:

| Mark | Meaning |
|---|---|
| scan clean | No known pattern found. Not a guarantee |
| warnings | Something to read first, for example use of `sudo` |
| blocked by scan | A dangerous pattern, for example downloading code and running it |

3. Open **View details** to read the skill and the findings.
4. Select skills, choose where to install them, then **Import**. Start a new session in your tool.

A blocked skill can only be installed after you tick the box saying that you reviewed the findings. Some useful skills are blocked because they describe attacks or installers, so read before you decide.

## Restore an older version

1. Stop the app.
2. Open `~/.secrets/backups`. File names contain the date and time.
3. Copy the one you want over `~/.secrets/secrets.md`.
4. Start the app.

To remove a deleted secret completely, also delete the backups that contain it.

## Move to another computer

Copy `~/.secrets/secrets.md` over a safe connection, for example `scp`, into the same folder on the new computer. Then run `chmod 600 ~/.secrets/secrets.md`.

## Update the app

Stop the app, then run `git pull` and `./run.sh`. Your secrets are stored outside the app folder and are not touched.

## Common questions

**The page does not open.** Check that the terminal with `./run.sh` is still running. If it says the address is in use, start with another port: `PORT=8800 ./run.sh`.

**I get "unknown host name".** Open the app as `127.0.0.1` or `localhost`. If you use another local name on purpose, add it to `ALLOWED_HOSTS`.

**My comments in `secrets.md` are gone.** The app rewrites the file when it saves and keeps only sections, keys and values. The previous version is in `backups`.

**Can an AI tool read my secrets?** Yes, any program running under your account can. Give tools only the section and key they need, and prefer tokens with few rights.

**Is the file encrypted?** No. Use the disk encryption of your system: FileVault on macOS, LUKS on Linux.

## Remove the app

Delete the app folder. Your secrets stay in `~/.secrets` until you delete that folder too. Imported skills stay in `~/.claude/skills` and `~/.codex/skills`.
