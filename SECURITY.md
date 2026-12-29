# Security

## Report a problem

Please do not open a public issue. Use **Security > Report a vulnerability** on the GitHub page of this repository. Describe the steps and leave out real secrets. Only the newest version gets fixes.

## How the vault is protected

Without a master password the vault is a plain text file that only your user account can open, and the app has no login.

With a master password:

- The vault, its backups and the activity log are encrypted with AES-256-GCM. The key comes from your password through scrypt.
- After each start the app is locked until you enter the password. The key is kept in memory only, until you choose **Lock** or stop the app.
- The browser gets a session for 12 hours. Everything else needs a token. A token reads the sections you chose, saves values there only if you allowed it, and can have an end date. It can do nothing else. The app stores a hash of each token, not the token.
- A section marked "ask me first" needs your answer in the browser. No answer within a minute means no. A yes to reading is not a yes to saving.
- A recovery key holds 160 random bits and locks a second copy of the encryption key. The app shows it once and never stores it. Using it sets a new password, ends all sessions and replaces the recovery key.
- The app warns when a token sends far more requests in a day than it ever did before.

Always:

- Other websites are refused by checking `Host`, `Origin` and `Sec-Fetch-Site` (`guard.py`), which covers cross-site requests and DNS rebinding.
- Changes are locked, written in one step and backed up (`vault.py`).
- Skill files are only served as plain text downloads. Known dangerous patterns are blocked until you override them.

## What it does not protect against

- **Harmful programs under your own account while the vault is unlocked.** They could read the memory of the app or the browser.
- **A guess by a token.** `POST /api/hide` tells a token whether a text contains a value from its sections, also from a section that asks you first.
- **A command that you allow.** `secret run` hides values in the output, but the command itself has the value and can send it anywhere or print it in a changed form. Give AI tools only the sections they need, and use "ask me first" for the rest.
- **Other web apps on 127.0.0.1.** Browsers send cookies to every port of the same address, so a harmful local web app that you open could see the session cookie.
- **Old copies.** Files you copied elsewhere, disk snapshots and exports stay as they were. The Protection page names readable copies it finds next to the vault.
- **A network.** Traffic is not encrypted. Keep the app on 127.0.0.1.
- **Someone who has your old password or an old recovery key, and an old copy of the vault.** A new one locks the same encryption key again. If the old one leaked, remove the password and set a new one: that creates a new key.
- **Reading the list of skills.** Every program on this computer can see which skills you added, also while the vault is locked.
- **Someone who finds your printed recovery key.** Together with the vault file, or with access to your computer, it opens the vault.
- **Losing both the password and the recovery key.** There is no other way back into the vault.
- **A token that may save values.** It can overwrite what is in its sections. Earlier versions are in the backups, but many changes push out the oldest ones.
- **A skill that hides its intent** from a pattern search.
