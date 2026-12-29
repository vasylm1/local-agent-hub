# Set up the vault

For an agent that helps a person to install local-agent-hub. You do the commands. The person does everything that shows or chooses a secret: the master password, the recovery key and the token.

## 1. Look first

```sh
curl -s http://127.0.0.1:8766/api/status
```

An answer with `version` means that the app already runs: go to step 3. Otherwise check what is there. Python 3.11 or newer is needed, on macOS or Linux; on Windows, use WSL.

```sh
python3 --version
command -v pipx secret local-agent-hub
```

If `pipx` is missing, ask the person before you install it.

## 2. Install and start

```sh
pipx install git+https://github.com/vasylm1/local-agent-hub
```

The app runs until it is stopped. Ask the person to start it in a terminal of their own, because a program that you start may end together with your session:

```sh
local-agent-hub
```

If they want it to start with the computer, follow "Start with the computer" in the [user guide](https://github.com/vasylm1/local-agent-hub/blob/main/docs/USER_GUIDE.md#start-with-the-computer) with them.

Then check it with the first command of this page. To try it with made-up data first, start `local-agent-hub --demo`.

Keep the address at `127.0.0.1`. Do not open the app to a network, and do not change `SECRETS_HOST`.

## 3. The part of the person

Ask them to do this in the browser at http://127.0.0.1:8766, and wait:

1. **Protection:** set a master password, then print the recovery key and keep it away from the computer. Without the password every program can read the vault, and tokens do not work.
2. **Secrets:** add the keys, or import a `.env` file.
3. **API > Tokens for tools:** create a token for you with only the sections you need and an end date. For sensitive sections they can turn on **Ask me before a tool uses this section**, under **Appearance**.

They should not send you the password, the recovery key or the token in the chat. If they do, say so, and ask them to make a new one.

## 4. Get the token

The person sets the token in the terminal where they start you, and then starts you again. With `read` it does not end up in the history of the shell:

```sh
printf 'Token: '; read -rs SECRETS_TOKEN; export SECRETS_TOKEN
```

If the app uses another port, `SECRETS_URL` holds the address, for example `http://127.0.0.1:9000`.

## 5. Check

```sh
secret list
```

You should see names from the sections you were given, and nothing else. Then try one name without showing it. This prints the number of characters:

```sh
secret run VALUE=github.token -- sh -c 'printf %s "$VALUE" | wc -c'
```

Tell the person what is installed, where the vault is (the folder `.secrets` in their home folder), how to start the app, and which sections you can read.

## Update

```sh
pipx upgrade local-agent-hub
```

Then the person restarts the app and enters the password.
