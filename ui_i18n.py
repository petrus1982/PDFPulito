"""Presentation-only Tk adapters for PDFPulito.

Canonical values remain in existing Tk variables; translated choice values
are stored in separate per-widget display variables. Editable text and paths
are not translated. No global Tk monkey-patching.
"""
from __future__ import annotations

import tkinter as _tk
from tkinter import ttk as _ttk, filedialog as _filedialog, messagebox as _messagebox, simpledialog as _simpledialog
from i18n import language, tr, normalize_range, range_display

class _Proxy:
    def __init__(self, base, **replacements):
        self._base = base
        self._replacements = replacements
    def __getattr__(self, name):
        return self._replacements[name] if name in self._replacements else getattr(self._base, name)

class _TextMixin:
    def __init__(self, master=None, **kw):
        self._local_text_trace = None
        if "text" in kw: kw["text"] = tr(kw["text"])
        super().__init__(master, **kw)
    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict): cnf = {**cnf, **kw}; kw = {}; cnf = dict(cnf)
        destination = cnf if isinstance(cnf, dict) else kw
        if "text" in destination: destination["text"] = tr(destination["text"])
        return super().configure(cnf, **kw)
    config = configure

class _LabelMixin(_TextMixin):
    def __init__(self, master=None, **kw):
        orig = kw.get("textvariable")
        self._local_source = None
        self._local_trace_id = None
        self._local_view = None
        if language() == "en" and isinstance(orig, _tk.StringVar):
            self._local_source = orig
            self._local_view = _tk.StringVar(master=master,value=tr(orig.get()))
            kw["textvariable"] = self._local_view
        super().__init__(master, **kw)
        if self._local_source is not None:
            self._local_trace_id = self._local_source.trace_add("write", self._sync_local)
            self.bind("<Destroy>", self._clean_local, add="+")
    def _sync_local(self, *_):
        try: self._local_view.set(tr(self._local_source.get()))
        except _tk.TclError: pass
    def _clean_local(self, event):
        if event.widget is self and self._local_trace_id is not None:
            try: self._local_source.trace_remove("write", self._local_trace_id)
            except _tk.TclError: pass
            self._local_trace_id = None

class TkLabel(_LabelMixin, _tk.Label): pass
class Label(_LabelMixin, _ttk.Label): pass
class Button(_TextMixin, _ttk.Button): pass
class Checkbutton(_TextMixin, _ttk.Checkbutton): pass
class Radiobutton(_TextMixin, _ttk.Radiobutton): pass
class LabelFrame(_TextMixin, _ttk.LabelFrame): pass

class Toplevel(_tk.Toplevel):
    def title(self, string=None):
        return super().title(tr(string) if string is not None else None)
    wm_title = title

class Canvas(_tk.Canvas):
    def create_text(self, *args, **kw):
        if "text" in kw: kw["text"] = tr(kw["text"])
        return super().create_text(*args, **kw)

class Notebook(_ttk.Notebook):
    def add(self, child, **kw):
        if "text" in kw: kw["text"] = tr(kw["text"])
        return super().add(child, **kw)
    def tab(self, tab_id, option=None, **kw):
        if "text" in kw: kw["text"] = tr(kw["text"])
        return super().tab(tab_id, option, **kw)

class Treeview(_ttk.Treeview):
    def heading(self, column, option=None, **kw):
        if "text" in kw: kw["text"] = tr(kw["text"])
        return super().heading(column, option, **kw)

class _MappedMixin:
    def _prepare_mapping(self, master, kw, display, canonical):
        self._mapped_source = None
        self._mapped_view = None
        self._mapped_ids = []
        self._mapped_syncing = False
        orig = kw.get("textvariable")
        if isinstance(orig, _tk.StringVar):
            self._mapped_source = orig
            self._mapped_view = _tk.StringVar(master=master, value=display(orig.get()))
            self._to_display = display
            self._to_canonical = canonical
            kw["textvariable"] = self._mapped_view
    def _finish_mapping(self):
        if self._mapped_source is not None:
            self._mapped_ids = [
                (self._mapped_source, self._mapped_source.trace_add("write", self._sync_to_view)),
                (self._mapped_view, self._mapped_view.trace_add("write", self._sync_to_source)),
            ]
            self.bind("<Destroy>", self._clean_mapping, add="+")
    def _sync_to_view(self, *_):
        if self._mapped_syncing: return
        self._mapped_syncing = True
        try: self._mapped_view.set(self._to_display(self._mapped_source.get()))
        except _tk.TclError: pass
        finally: self._mapped_syncing = False
    def _sync_to_source(self, *_):
        if self._mapped_syncing: return
        self._mapped_syncing = True
        try: self._mapped_source.set(self._to_canonical(self._mapped_view.get()))
        except _tk.TclError: pass
        finally: self._mapped_syncing = False
    def _clean_mapping(self, event):
        if event.widget is self:
            for var, ident in self._mapped_ids:
                try: var.trace_remove("write", ident)
                except _tk.TclError: pass
            self._mapped_ids.clear()

class Combobox(_MappedMixin, _ttk.Combobox):
    def __init__(self, master=None, **kw):
        values = tuple(kw.get("values", ()))
        original = {str(v): tr(str(v)) for v in values}
        reverse = {v: k for k, v in original.items()}
        # Fail closed if a catalog error would make two choices indistinct.
        if len(reverse) != len(original):
            original = {str(v): str(v) for v in values}
            reverse = dict(original)
        self._prepare_mapping(master, kw, lambda x: original.get(x, x), lambda x: reverse.get(x, x))
        if self._mapped_source is not None:
            kw["values"] = tuple(original[str(v)] for v in values)
        super().__init__(master, **kw)
        self._finish_mapping()
    def get(self):
        return self._mapped_source.get() if self._mapped_source is not None else super().get()
    def set(self, value):
        if self._mapped_source is not None:
            self._mapped_source.set(self._to_canonical(str(value)))
        else:
            super().set(value)

class RangeEntry(_MappedMixin, _ttk.Entry):
    def __init__(self, master=None, **kw):
        self._prepare_mapping(master, kw, range_display, normalize_range)
        super().__init__(master, **kw)
        self._finish_mapping()

class Dialog(_simpledialog.Dialog):
    def __init__(self, parent, title=None):
        super().__init__(parent, tr(title))
    def buttonbox(self):
        box = _tk.Frame(self)
        w = _tk.Button(box, text="OK", width=10, command=self.ok, default=_tk.ACTIVE)
        w.pack(side=_tk.LEFT, padx=5, pady=5)
        w = _tk.Button(box, text=tr("Annulla"), width=10, command=self.cancel)
        w.pack(side=_tk.LEFT, padx=5, pady=5)
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)
        box.pack()

def _translated_call(module, name):
    def invoke(title=None, message=None, **kw):
        return getattr(module, name)(title=tr(title), message=tr(message), **kw)
    return invoke

def _ask(module, name):
    def invoke(title, prompt, **kw):
        return getattr(module, name)(tr(title), tr(prompt), **kw)
    return invoke

def _file(module, name):
    def invoke(**kw):
        if "title" in kw: kw["title"] = tr(kw["title"])
        if "filetypes" in kw:
            kw["filetypes"] = [(tr(label), value) for label, value in kw["filetypes"]]
        return getattr(module, name)(**kw)
    return invoke

tk = _Proxy(_tk, Label=TkLabel, Toplevel=Toplevel, Canvas=Canvas)
ttk = _Proxy(_ttk, Label=Label, Button=Button, Checkbutton=Checkbutton,
             Radiobutton=Radiobutton, LabelFrame=LabelFrame,
             Combobox=Combobox, Notebook=Notebook, Treeview=Treeview)
messagebox = _Proxy(_messagebox, **{name: _translated_call(_messagebox, name)
                     for name in ("showerror","showwarning","showinfo","askyesno","askokcancel","askyesnocancel","askretrycancel")})
filedialog = _Proxy(_filedialog, **{name: _file(_filedialog, name)
                    for name in ("askdirectory","askopenfilename","askopenfilenames","asksaveasfilename")})
simpledialog = _Proxy(_simpledialog, Dialog=Dialog, **{name: _ask(_simpledialog, name)
                      for name in ("askinteger","askfloat","askstring")})


def studio_colors(parent):
    """Use the active application's palette, with a light fallback for standalone dialogs."""
    fallback = dict(bg="#f3f5f9", card="#ffffff", raised="#edf1f7", text="#17243a",
                    muted="#5f6e81", line="#dce2eb", accent="#176ad5",
                    selected="#e6f0ff", preview="#e1e6ed")
    colors = getattr(parent, "colors", None)
    if isinstance(colors, dict): fallback.update({k: colors[k] for k in fallback if k in colors})
    if getattr(parent, "appearance", "light") == "dark":
        fallback.update(duplicate="#493c28", first="#203d38")
    else:
        fallback.update(duplicate="#f9e8cb", first="#d9eee8")
    return fallback
