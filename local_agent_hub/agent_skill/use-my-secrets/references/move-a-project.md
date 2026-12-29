# Move the keys of a project into the vault

The goal: the project runs, and no file in it holds a key. Look at names only, all the way through. Ask before each step that changes something, unless the person already said yes to all of them.

## 1. Find them

These commands print file names, line numbers and names, never values. Do not open the files that hold keys.

Files that usually hold keys:

```sh
find . -name node_modules -prune -o -name '.env*' -type f -print
```

The names in a `.env` file:

```sh
sed -nE 's/^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=.*/\2/p' .env
```

Places in the code that look like a key. `-o` prints only the name in front of the value:

```sh
grep -rnoiE --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv '[a-z0-9_]*(api_?key|_key|secret|token|passw(or)?d)[a-z0-9_]*["'\'']?[[:space:]]*[:=]' .
```

Was a file with keys ever committed? This needs a git repository; without one, ask the person whether the folder was shared.

```sh
git log --all --oneline -- .env
```

If this prints something, those keys have been seen by everyone who has the repository. Moving them is not enough: the person has to replace them at the service.

Show the person a list with file, name and proposed new name, and wait for their yes. Keep the name of the variable (`shop.STRIPE_KEY`), as the import does it too. Check with `secret list` that the name is still free.

## 2. Put them into the vault

**The person does it, which is the best way:** open **Secrets > Import from a file** and choose the `.env` file. The section gets the name of the file: `shop.env` becomes `shop`, and `.env` becomes `env`. You never touch the values.

**You do it, with a token that may save**, one name at a time. Python reads the line, so nothing in the file is run:

```sh
NAME=STRIPE_KEY python3 -c '
import os, re, sys
line = re.search(r"^\s*(?:export\s+)?" + os.environ["NAME"] + r"\s*=[ \t]*(.*?)[ \t]*$", open(".env").read(), re.M)
sys.stdout.write(line[1].strip("\"\x27"))' | secret set shop.STRIPE_KEY
```

This is for simple lines. Values over several lines, or with a comment behind them, go through the import.

A key inside code: ask the person to enter it in the app.

## 3. Check without showing

Compare what the vault gives with what the file has:

```sh
secret run STRIPE_KEY=shop.STRIPE_KEY -- python3 -c '
import os, re
found = re.search(r"^\s*(?:export\s+)?STRIPE_KEY\s*=[ \t]*(.*?)[ \t]*$", open(".env").read(), re.M)
print("same" if found[1].strip("\"\x27") == os.environ["STRIPE_KEY"] else "different")'
```

## 4. Switch the project over

1. Change the start command to `secret run STRIPE_KEY=shop.STRIPE_KEY -- npm start`, in the README and scripts too.
   If the person wants to keep the old command, put the new one into a small script, a `Makefile` or the `scripts` of `package.json`.
2. In code, read the variable (`os.environ["STRIPE_KEY"]`, `process.env.STRIPE_KEY`) instead of the value.
   Code that opens `.env` by itself stops when the file is gone, or writes over the variable. Take that part out, or make it careful:

   ```python
   if os.path.exists(".env"):
       for line in open(".env"):
           name, equals, value = line.strip().partition("=")
           if equals:
               os.environ.setdefault(name, value.strip("\""))
   ```
3. Add `.env` to `.gitignore`. Keep a `.env.example` with names and no values.
4. Start the project and run its tests **without** the `.env` file: rename it, do not delete it yet.

## 5. Clean up

Only after it has worked without the file:

1. Delete the renamed `.env` file, with their yes.
2. Search again as in step 1.
3. Replace every key that was ever committed, shared or shown.
4. Tell the person what moved, what still has to be replaced, and how to start the project now.
