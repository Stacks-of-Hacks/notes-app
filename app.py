#!/usr/bin/env python3
"""notes — a small desktop notes app for this Mac.

Built with Python's built-in tkinter, nothing to install.
Run with the Mac's own Python (it has Tk):  /usr/bin/python3 app.py
or double-click run.command in Finder.

Notes are stored in notes.json next to this file.
"""

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import tkinter as tk
from tkinter import messagebox, ttk
from tkinter import font as tkfont

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "notes.json")

PALETTES = {
    "dark": {
        "bg": "#000000",
        "panel": "#101010",
        "text": "#ffffff",
        "muted": "#a1a1aa",
        "line": "#262626",
        "accent": "#ff4612",
        "accent_text": "#000000",
        "select_text": "#000000",
    },
    "light": {
        "bg": "#bcc1c9",
        "panel": "#c9cdd4",
        "text": "#000000",
        "muted": "#3d424a",
        "line": "#8f96a1",
        "accent": "#ff4612",
        "accent_text": "#000000",
        "select_text": "#000000",
    },
}


# ---------------------------------------------------------------- storage
def load_notes(path=DATA_FILE):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("notes.json does not contain a list of notes")
    return data


def write_notes(notes, path=DATA_FILE):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def now_iso():
    t = datetime.now(timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (t.microsecond // 1000)


def short_date(iso):
    try:
        t = datetime.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).astimezone()
        return t.strftime("%-d %b, %H:%M")
    except Exception:
        return ""


def system_prefers_dark():
    try:
        out = subprocess.run(
            ["defaults", "read", "-g", "AppleInterfaceStyle"],
            capture_output=True, text=True, timeout=2,
        )
        return out.stdout.strip().lower() == "dark"
    except Exception:
        return True


# ---------------------------------------------------------------- the app
class NotesApp:
    def __init__(self, root, data_file=DATA_FILE, start_theme=None):
        self.root = root
        self.data_file = data_file
        self.notes = load_notes(self.data_file)
        self.current_id = None
        self.dirty = False
        self.save_job = None
        self.loading = False
        self._list_index = {}  # listbox index -> note id

        self.theme = start_theme or ("dark" if system_prefers_dark() else "light")

        root.title("notes")
        root.geometry("1040x680")
        root.minsize(840, 560)
        root.configure(background=PALETTES[self.theme]["bg"])

        self.font_body = tkfont.Font(root, family="Helvetica Neue", size=15)
        self.font_title = tkfont.Font(root, family="Helvetica Neue", size=22)
        self.font_small = tkfont.Font(root, family="Helvetica Neue", size=12)
        self.font_wordmark = tkfont.Font(root, family="Helvetica Neue", size=15)

        self._build()
        self.apply_theme()
        self.refresh_list()
        if self.notes:
            self.select_by_index(0)
        else:
            self.show_editor(False)

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(120, self._raise_window)
        root.bind("<Command-s>", self._on_save_key)
        root.bind("<Control-s>", self._on_save_key)
        root.bind("<Command-n>", self._on_new_key)
        root.bind("<Control-n>", self._on_new_key)

    # ------------------------------------------------------------ layout
    def _build(self):
        # top bar
        self.bar = tk.Frame(self.root, height=46)
        self.bar.pack(side="top", fill="x")
        self.bar.pack_propagate(False)
        self.wordmark = tk.Label(self.bar, text="notes", font=self.font_wordmark, anchor="w")
        self.wordmark.pack(side="left", padx=18)
        self.theme_btn = tk.Button(
            self.bar, text="☀", command=self.toggle_theme, relief="flat", bd=0,
            highlightthickness=0, cursor="pointinghand", font=self.font_wordmark, padx=10, pady=0,
        )
        self.theme_btn.pack(side="right", padx=10)

        # main area
        self.main = tk.Frame(self.root)
        self.main.pack(side="top", fill="both", expand=True)
        self.main.columnconfigure(0, weight=0, minsize=300)
        self.main.columnconfigure(1, weight=1)
        self.main.rowconfigure(0, weight=1)

        # left pane
        self.left = tk.Frame(self.main)
        self.left.grid(row=0, column=0, sticky="nsew", padx=(24, 0), pady=24)
        self.left.rowconfigure(2, weight=1)
        self.left.columnconfigure(0, weight=1)

        self.left_head = tk.Frame(self.left)
        self.left_head.grid(row=0, column=0, sticky="ew")
        self.left_head.columnconfigure(0, weight=1)
        self.h1 = tk.Label(self.left_head, text="notes", font=tkfont.Font(self.root, family="Helvetica Neue", size=34), anchor="w")
        self.h1.grid(row=0, column=0, sticky="w")
        self.new_btn = tk.Button(self.left_head, text="+ new", command=self.new_note, relief="flat", bd=0, highlightthickness=0, cursor="pointinghand", font=self.font_body, padx=14, pady=6)
        self.new_btn.grid(row=0, column=1, sticky="e")

        self.list_frame = tk.Frame(self.left)
        self.list_frame.grid(row=2, column=0, sticky="nsew", pady=(16, 0))
        self.list_frame.rowconfigure(0, weight=1)
        self.list_frame.columnconfigure(0, weight=1)

        self.listbox = tk.Listbox(
            self.list_frame, activestyle="none", exportselection=False,
            highlightthickness=0, relief="flat", bd=0, font=self.font_body,
            selectborderwidth=0,
        )
        self.listbox.grid(row=0, column=0, sticky="nsew")
        self.scroll = tk.Scrollbar(self.list_frame, orient="vertical", command=self.listbox.yview, width=12, relief="flat", bd=0, highlightthickness=0)
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.listbox.configure(yscrollcommand=self.scroll.set)
        self.listbox.bind("<<ListboxSelect>>", self._on_list_select)

        self.empty_label = tk.Label(self.left, text="_ _ nothing here _ _", anchor="w", font=self.font_body)

        # right pane
        self.right = tk.Frame(self.main)
        self.right.grid(row=0, column=1, sticky="nsew", padx=(32, 24), pady=24)
        self.right.rowconfigure(1, weight=1)
        self.right.columnconfigure(0, weight=1)

        self.title_var = tk.StringVar()
        self.title_entry = tk.Entry(self.right, textvariable=self.title_var, font=self.font_title, relief="flat", bd=0, highlightthickness=1)
        self.title_entry.grid(row=0, column=0, sticky="ew")

        self.body = tk.Text(self.right, wrap="word", font=self.font_body, relief="flat", bd=0, highlightthickness=0, undo=True, padx=0, pady=0, spacing1=2, spacing3=6)
        self.body.grid(row=1, column=0, sticky="nsew", pady=(16, 0))

        self.footer = tk.Frame(self.right)
        self.footer.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        self.footer.columnconfigure(0, weight=1)
        self.status = tk.Label(self.footer, text="", anchor="w", font=self.font_small)
        self.status.grid(row=0, column=0, sticky="w")
        self.delete_btn = tk.Button(self.footer, text="delete", command=self.delete_current, relief="flat", bd=0, highlightthickness=0, cursor="pointinghand", font=self.font_small, padx=6, pady=4)
        self.delete_btn.grid(row=0, column=1, sticky="e")

        self.title_entry.bind("<KeyRelease>", self._on_edit)
        self.body.bind("<KeyRelease>", self._on_edit)
        self.title_entry.bind("<FocusOut>", lambda e: self._flush())
        self.body.bind("<FocusOut>", lambda e: self._flush())

    # ------------------------------------------------------------- theme
    def apply_theme(self):
        p = PALETTES[self.theme]
        self.root.configure(background=p["bg"])
        self.main.configure(background=p["bg"])
        self.bar.configure(background=p["accent"])
        self.wordmark.configure(background=p["accent"], foreground=p["accent_text"])
        self.theme_btn.configure(
            text="☀" if self.theme == "light" else "☾",
            background=p["accent"], foreground=p["accent_text"], activebackground=p["accent"], activeforeground=p["accent_text"],
        )
        for w in (self.left, self.left_head, self.list_frame, self.right, self.footer):
            w.configure(background=p["bg"])
        self.h1.configure(background=p["bg"], foreground=p["text"])
        self.empty_label.configure(background=p["bg"], foreground=p["muted"])
        self.new_btn.configure(background=p["accent"], foreground=p["accent_text"], activebackground=p["accent"], activeforeground=p["accent_text"])
        self.listbox.configure(background=p["panel"], foreground=p["text"], selectbackground=p["accent"], selectforeground=p["select_text"])
        self.scroll.configure(background=p["panel"], troughcolor=p["bg"], activebackground=p["line"], highlightthickness=0, bd=0)
        self.title_entry.configure(background=p["bg"], foreground=p["text"], insertbackground=p["text"], highlightbackground=p["line"], highlightcolor=p["accent"])
        self.body.configure(background=p["bg"], foreground=p["text"], insertbackground=p["text"], selectbackground=p["accent"], selectforeground=p["select_text"])
        self.status.configure(background=p["bg"], foreground=p["muted"])
        self.delete_btn.configure(background=p["bg"], foreground=p["muted"], activebackground=p["bg"], activeforeground=p["accent"])

    def toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.apply_theme()

    # -------------------------------------------------------------- list
    def sorted_notes(self):
        return sorted(self.notes, key=lambda n: n.get("updated", ""), reverse=True)

    def refresh_list(self):
        self.loading = True
        try:
            self.listbox.delete(0, "end")
            self._list_index = {}
            for idx, n in enumerate(self.sorted_notes()):
                title = (n.get("title") or "").strip() or "untitled"
                label = "%s   ·   %s" % (title, short_date(n.get("updated", "")))
                self.listbox.insert("end", label)
                self._list_index[idx] = n["id"]
            if self.current_id in self._list_index.values():
                idx = [i for i, nid in self._list_index.items() if nid == self.current_id][0]
                self.listbox.selection_set(idx)
                self.listbox.see(idx)
            has_notes = bool(self.notes)
            if has_notes:
                self.empty_label.grid_forget()
                self.list_frame.grid()
            else:
                self.list_frame.grid_remove()
                self.empty_label.grid(row=2, column=0, sticky="nw", pady=(16, 0))
        finally:
            self.loading = False

    def _on_list_select(self, event=None):
        if self.loading:
            return
        sel = self.listbox.curselection()
        if not sel:
            return
        nid = self._list_index.get(sel[0])
        if nid and nid != self.current_id:
            self.select_by_index(sel[0])

    def select_by_index(self, index):
        self._flush()
        nid = self._list_index.get(index)
        if not nid:
            return
        self.current_id = nid
        n = self.note_by_id(nid)
        self.loading = True
        try:
            self.title_entry.delete(0, "end")
            self.title_entry.insert(0, n.get("title", ""))
            self.body.delete("1.0", "end")
            self.body.insert("1.0", n.get("body", ""))
        finally:
            self.loading = False
        self.dirty = False
        self.show_editor(True)
        self.set_status("saved %s" % short_date(n.get("updated", "")) if n.get("updated") else "")
        self.refresh_list()

    def note_by_id(self, nid):
        for n in self.notes:
            if n.get("id") == nid:
                return n
        return None

    def current_note(self):
        return self.note_by_id(self.current_id) if self.current_id else None

    def show_editor(self, on):
        state = "normal" if on else "disabled"
        self.title_entry.configure(state=state)
        self.body.configure(state=state)
        self.delete_btn.configure(state=state)
        if not on:
            self.loading = True
            try:
                self.title_entry.configure(state="normal")
                self.title_entry.delete(0, "end")
                self.body.configure(state="normal")
                self.body.delete("1.0", "end")
            finally:
                self.loading = False
                self.title_entry.configure(state="disabled")
                self.body.configure(state="disabled")
            self.set_status("press + new to write a note")

    # ------------------------------------------------------------ editing
    def _on_edit(self, event=None):
        if self.loading or not self.current_id:
            return
        self.dirty = True
        self.set_status("unsaved changes")
        if self.save_job:
            self.root.after_cancel(self.save_job)
        self.save_job = self.root.after(900, self._flush)

    def _on_save_key(self, event=None):
        self._flush()
        return "break"

    def _on_new_key(self, event=None):
        self.new_note()
        return "break"

    def _flush(self):
        if self.save_job:
            try:
                self.root.after_cancel(self.save_job)
            except Exception:
                pass
            self.save_job = None
        if self.dirty and self.current_id:
            self.save_now()

    def save_now(self):
        n = self.current_note()
        if not n:
            return False
        n["title"] = self.title_entry.get()
        n["body"] = self.body.get("1.0", "end-1c")
        n["updated"] = now_iso()
        self.dirty = False
        try:
            write_notes(self.notes, self.data_file)
        except Exception as exc:
            self.dirty = True
            self.set_status("not saved: %s" % exc)
            return False
        self.set_status("saved %s" % short_date(n["updated"]))
        self.refresh_list()
        return True

    def set_status(self, text):
        self.status.configure(text=text)

    # ------------------------------------------------------------- actions
    def new_note(self):
        self._flush()
        stamp = now_iso()
        note = {"id": uuid.uuid4().hex[:12], "title": "", "body": "", "created": stamp, "updated": stamp}
        self.notes.append(note)
        try:
            write_notes(self.notes, self.data_file)
        except Exception as exc:
            self.notes.remove(note)
            messagebox.showerror("notes", "could not create a note: %s" % exc)
            return
        self.current_id = note["id"]
        self.loading = True
        try:
            self.title_entry.configure(state="normal")
            self.title_entry.delete(0, "end")
            self.body.configure(state="normal")
            self.body.delete("1.0", "end")
        finally:
            self.loading = False
        self.dirty = False
        self.show_editor(True)
        self.set_status("new note")
        self.refresh_list()
        self.title_entry.focus_set()

    def delete_current(self, confirm=True):
        n = self.current_note()
        if not n:
            return
        name = (n.get("title") or "").strip() or "this untitled note"
        if confirm and not messagebox.askyesno("notes", "delete \u201c%s\u201d? this cannot be undone." % name):
            return
        if self.save_job:
            try:
                self.root.after_cancel(self.save_job)
            except Exception:
                pass
            self.save_job = None
        self.dirty = False
        remaining = [x for x in self.notes if x.get("id") != n["id"]]
        try:
            write_notes(remaining, self.data_file)
        except Exception as exc:
            messagebox.showerror("notes", "could not delete: %s" % exc)
            return
        self.notes = remaining
        self.current_id = None
        self.loading = True
        try:
            self.listbox.selection_clear(0, "end")
        finally:
            self.loading = False
        if self.notes:
            self.refresh_list()
            self.select_by_index(0)
        else:
            self.show_editor(False)
            self.refresh_list()

    def on_close(self):
        self._flush()
        self.root.destroy()

    def _raise_window(self):
        try:
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(250, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        except Exception:
            pass


def selftest(data_file):
    """Create, edit, save, list, switch and delete through the real UI."""
    root = tk.Tk()
    app = NotesApp(root, data_file=data_file, start_theme="dark")
    root.update()
    checks = []

    app.new_note()
    root.update()
    app.title_entry.insert(0, "groceries")
    app.body.insert("1.0", "milk\neggs")
    app._on_edit()
    app._flush()
    root.update()
    data = load_notes(data_file)
    checks.append(("created and saved", len(data) == 1 and data[0]["title"] == "groceries" and "eggs" in data[0]["body"]))

    app.new_note()
    root.update()
    app.title_entry.insert(0, "second")
    app._on_edit()
    app._flush()
    root.update()
    data = load_notes(data_file)
    checks.append(("second note listed", len(data) == 2 and app.listbox.size() == 2))
    checks.append(("newest first", app.listbox.get(0).startswith("second")))

    # switch back to the first note
    idx = [i for i in range(app.listbox.size()) if app.listbox.get(i).startswith("groceries")][0]
    app.loading = True
    app.listbox.selection_clear(0, "end")
    app.listbox.selection_set(idx)
    app.loading = False
    app.select_by_index(idx)
    root.update()
    checks.append(("reopened note loads", app.title_entry.get() == "groceries" and "milk" in app.body.get("1.0", "end-1c")))

    # edit and autocorrect via save
    app.body.insert("end", "\nbread")
    app._on_edit()
    app._flush()
    root.update()
    data = load_notes(data_file)
    t = [n for n in data if n["title"] == "groceries"][0]
    checks.append(("edit saved", "bread" in t["body"]))

    # delete the current note
    app.delete_current(confirm=False)
    root.update()
    data = load_notes(data_file)
    checks.append(("deleted from disk", len(data) == 1 and data[0]["title"] == "second"))
    checks.append(("list refreshed after delete", app.listbox.size() == 1))

    # delete last note -> empty state
    app.delete_current(confirm=False)
    root.update()
    data = load_notes(data_file)
    checks.append(("empty state", len(data) == 0 and app.listbox.size() == 0))

    root.destroy()

    ok = True
    for name, passed in checks:
        print(("PASS " if passed else "FAIL ") + name)
        ok = ok and passed
    print("selftest: " + ("all passed" if ok else "FAILED"))
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        data = DATA_FILE
        if "--data" in sys.argv:
            data = sys.argv[sys.argv.index("--data") + 1]
        if os.path.exists(data):
            os.remove(data)
        return selftest(data)

    data_file = DATA_FILE
    if "--data" in sys.argv:
        data_file = sys.argv[sys.argv.index("--data") + 1]

    # fail clearly before opening a window if the notes file cannot be read
    try:
        load_notes(data_file)
    except Exception as exc:
        print("could not read %s: %s" % (data_file, exc), file=sys.stderr)
        print("move or fix that file, then start again.", file=sys.stderr)
        return 1

    root = tk.Tk()
    NotesApp(root, data_file=data_file)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
