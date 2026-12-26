# notes-app

A small desktop notes app for macOS, built with Python and Tkinter. It works offline and stores notes as plain JSON on your own machine.

## What it does

- **New note** — `+ new` button (or ⌘N) creates a note with a title and body.
- **Autosave** — text saves by itself about a second after you stop typing; ⌘S saves immediately.
- **Note list** — click a note in the left list to open it.
- **Delete** — removes the note you're looking at, after asking.
- **Light / dark theme** — the ☀ / ☾ button in the top bar switches.
- **Where notes live** — `notes.json` in the same folder as `app.py`. If it is missing the app starts empty; if it is corrupt it shows an error and leaves the file untouched. Copy that file to back up your notes.

## Requirements

- macOS with Python 3 and Tkinter.
- On macOS 13.7 the system `/usr/bin/python3` ships Tk 8.5, which refuses to start; Homebrew's Python 3.15 has no Tk for that OS version. In that case use a Python 3.12 + Tk environment (conda-forge works), for example:

```
conda create -p .venv python=3.12 tk
```

## Running it

1. Double-click `run.command` in Finder (make it executable first if needed: `chmod +x run.command`). It uses `.venv/bin/python3` when present, otherwise `python3`.
2. Or from Terminal:

```
cd notes-app
./.venv/bin/python3 app.py
```

If you don't have a `.venv`, use any Python 3 with Tkinter:

```
python3 app.py
```

## Files

- `app.py` — the app: Tkinter window, storage, everything.
- `run.command` — the double-click launcher for macOS.
- `README.md` — this file.

`notes.json` and `.venv/` are not in this repository: the first holds your private notes, the second is a local Python environment you create yourself (see Requirements).
