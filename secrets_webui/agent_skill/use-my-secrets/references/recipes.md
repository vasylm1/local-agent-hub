# Recipes

Change the names (`github.token`) and addresses. Everything between single quotes runs with the secret; the values are hidden in the output.

## An API with curl

The header comes through a pipe, so the value does not show up in the list of running programs:

```sh
secret run TOKEN=github.token -- sh -c 'printf "Authorization: Bearer %s" "$TOKEN" | curl -s -H @- https://api.github.com/user'
```

## GitHub command line

```sh
secret run GH_TOKEN=github.token -- gh pr list
```

## git over HTTPS

The token stays out of the address and out of `.git/config`:

```sh
secret run TOKEN=github.token -- sh -c '
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.https://github.com/.extraHeader
  export GIT_CONFIG_VALUE_0="Authorization: Basic $(printf "x-access-token:%s" "$TOKEN" | base64 | tr -d "\n")"
  git push'
```

Never put a token into the address of a remote. It would be saved there and shown by `git remote -v`.

## SSH key

`secret` writes the key to a file only you can read and removes it when the command ends:

```sh
secret run --file KEY=server.ssh_key -- sh -c 'ssh -i "$KEY" -o IdentitiesOnly=yes me@server uptime'
```

## Docker

`-e NAME` without a value takes it from the environment, so it is not part of the command:

```sh
secret run API_KEY=openai.api_key -- docker run --rm -e API_KEY my-image
```

Compose takes it the same way when the file lists only the name (`environment: [API_KEY]`):

```sh
secret run API_KEY=openai.api_key -- docker compose up -d
```

Log in to a registry:

```sh
secret run TOKEN=github.token -- sh -c 'printf %s "$TOKEN" | docker login ghcr.io -u my-name --password-stdin'
```

- `docker inspect` shows the variables of a container, so do not print its output.
- After `docker login` Docker keeps the login in its own settings. Tell the person, or run `docker logout ghcr.io` afterwards.
- Never use `ARG` or `ENV` for a secret in a Dockerfile. It stays in the image.
- A container cannot reach the vault at `127.0.0.1`. Hand the values over from outside, as above.

## A script or a program that reads variables

```sh
secret run DATABASE_URL=shop.database_url STRIPE_KEY=shop.stripe_key -- npm start
```

In the code, read the variable and stop when it is missing:

```python
import os
key = os.environ["STRIPE_KEY"]
```

Most libraries that load a `.env` file keep a variable that is already set and do not mind when the file is missing. Code that opens the file itself often does neither; see step 4 of [move-a-project.md](move-a-project.md).

## A program that insists on a file

Save the whole file as one value (`shop.config`), then:

```sh
secret run --file CONFIG=shop.config -- sh -c './app --config "$CONFIG"'
```

## n8n

- In workflows, use the credentials of n8n. Ask the person to create them in n8n; do not write a key into a node.
- To read a value from the vault in an **HTTP Request** node, use `GET http://127.0.0.1:8766/api/secret?section=github&key=token` with the header `Authorization: Bearer ...`, and keep that token in an n8n credential. It works only if n8n runs directly on this computer, not in a container.
- The answer then stays in the saved executions of the workflow. Tell the person before you build this.

## Save a new secret without seeing it

This needs a token that may save:

```sh
openssl rand -hex 32 | secret set shop.session_key
```

If a person has to type the value, ask them to add it in the app.
