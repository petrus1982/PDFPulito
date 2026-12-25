"""Guida e diagnostica desktop. Le finestre sono modali, senza processi concorrenti."""
import queue
import threading
from ui_i18n import tk
from ui_i18n import ttk, filedialog, messagebox
from pathlib import Path
from version import VERSION
from i18n import language, tr, diagnostic_report

ROOT=Path(__file__).resolve().parent

class Dialog(tk.Toplevel):
    def __init__(self,parent,title):
        super().__init__(parent)
        self.title(title);self.transient(parent)
        self.configure(background="#edf1f5")
        self.protocol("WM_DELETE_WINDOW",self.close)
        head=tk.Frame(self,bg="#163448",height=56);head.pack(fill="x");head.pack_propagate(False)
        tk.Label(head,text=title,bg="#163448",fg="white",font=("Segoe UI",18,"bold")).pack(side="left",padx=18)
        tk.Label(head,text=f"PDFPulito {VERSION} · Offline",bg="#163448",fg="#bde3de",font=("Segoe UI",10)).pack(side="right",padx=18)
    def activate(self):
        self.wait_visibility();self.grab_set()
    def close(self):
        self.destroy()

class GuideDialog(Dialog):
    def __init__(self,parent):
        super().__init__(parent,"Guida PDFPulito")
        self.geometry("850x650");self.minsize(630,430)
        area=ttk.Frame(self,padding=14);area.pack(fill="both",expand=True)
        view=tk.Text(area,wrap="word",font=("Segoe UI",11),padx=14,pady=12,bg="white",fg="#253449",relief="flat")
        bar=ttk.Scrollbar(area,orient="vertical",command=view.yview);view.configure(yscrollcommand=bar.set)
        bar.pack(side="right",fill="y");view.pack(side="left",fill="both",expand=True)
        view.tag_configure("section",font=("Segoe UI",13,"bold"),foreground="#087f76",spacing1=11,spacing3=4)
        guide=(ROOT/("GUIDA_RAPIDA_EN.txt" if language()=="en" else "GUIDA_RAPIDA.txt")).read_text(encoding="utf-8")
        for line in guide.splitlines():
            if line.startswith("## "):view.insert("end",line[3:]+"\n","section")
            else:view.insert("end",line+"\n")
        extra = (["## Interfaccia e tastiera","Su Windows trascina uno o più PDF nella finestra: vengono aggiunti alla coda, senza avviare l’elaborazione.","Scala interfaccia: 100–200% al riavvio, adattata allo spazio disponibile.","Ctrl+O: aggiungi PDF; Ctrl+Maiusc+O: aggiungi cartella; Ctrl+PagSu/PagGiù: cambia pagina; F6/Maiusc+F6: cambia area; Ctrl+S: salva sessione."] if language()=="it" else ["## Interface and keyboard","On Windows, drop one or more PDFs into the window: they are added to the queue without starting processing.","Interface scale: 100–200% at restart, adapted to available screen space.","Ctrl+O: add PDFs; Ctrl+Shift+O: add folder; Ctrl+PageUp/PageDown: change page; F6/Shift+F6: change pane; Ctrl+S: save session."])
        for line in extra:
            view.insert("end","\n"+(line[3:] if line.startswith("## ") else line)+"\n","section" if line.startswith("## ") else ())
        view.configure(state="disabled")
        bottom=ttk.Frame(self,padding=(14,0,14,12));bottom.pack(fill="x")
        ttk.Label(bottom,text="Guida inclusa nel pacchetto · F1 dalla schermata principale").pack(side="left")
        ttk.Button(bottom,text="Chiudi",command=self.close).pack(side="right")
        self.activate()

class DiagnosticDialog(Dialog):
    def __init__(self,parent):
        super().__init__(parent,"Diagnostica offline")
        self.geometry("850x490");self.minsize(680,390)
        self.busy=False;self.stop=threading.Event();self.events=queue.Queue();self.report=None;self._poll_job=None
        body=ttk.Frame(self,padding=16);body.pack(fill="both",expand=True)
        ttk.Label(body,text="Controlla i componenti installati usando esclusivamente un PDF e immagini di prova generati sul PC.",wraplength=730).pack(anchor="w",pady=(0,8))
        self.full=tk.BooleanVar(value=True)
        self.option=ttk.Checkbutton(body,text="Includi generazione e verifica reale PDF/A-2b (Java/veraPDF)",variable=self.full)
        self.option.pack(anchor="w")
        table=ttk.Frame(body);table.pack(fill="both",expand=True,pady=10)
        self.tree=ttk.Treeview(table,columns=("name","status","detail"),show="headings",height=7)
        for key,label,width in (("name","Test",230),("status","Esito",82),("detail","Dettaglio",720)):
            self.tree.heading(key,text=label);self.tree.column(key,width=width,minwidth=60,stretch=key=="detail")
        scrollbar=ttk.Scrollbar(table,orient="vertical",command=self.tree.yview)
        horizontal=ttk.Scrollbar(table,orient="horizontal",command=self.tree.xview)
        horizontal.pack(side="bottom",fill="x");self.tree.configure(yscrollcommand=scrollbar.set,xscrollcommand=horizontal.set);scrollbar.pack(side="right",fill="y");self.tree.pack(side="left",fill="both",expand=True)
        self.detail=tk.StringVar(value="Seleziona un esito per leggere il dettaglio completo.")
        ttk.Label(body,textvariable=self.detail,wraplength=730).pack(fill="x",pady=(0,5))
        self.tree.bind("<<TreeviewSelect>>",self.show_detail)
        self.status=tk.StringVar(value="Pronto. Nessun documento personale verrà aperto.")
        ttk.Label(body,textvariable=self.status,wraplength=730).pack(fill="x")
        self.percent=tk.DoubleVar(value=0)
        ttk.Progressbar(body,variable=self.percent,maximum=100).pack(fill="x",pady=8)
        actions=ttk.Frame(body);actions.pack(fill="x")
        self.run_button=ttk.Button(actions,text="Avvia diagnosi",style="Accent.TButton",command=self.start)
        self.run_button.pack(side="left")
        self.cancel_button=ttk.Button(actions,text="Interrompi",command=self.stop.set,state="disabled");self.cancel_button.pack(side="left",padx=5)
        self.save_button=ttk.Button(actions,text="Esporta rapporto JSON…",command=self.save,state="disabled");self.save_button.pack(side="left",padx=5)
        ttk.Button(actions,text="Chiudi",command=self.close).pack(side="right")
        self.activate();self._poll_job=self.after(75,self.poll)
    def show_detail(self,event=None):
        selected=self.tree.selection()
        if selected:
            self.detail.set(str(self.tree.item(selected[0],"values")[2]))
    def start(self):
        if self.busy:return
        from diagnostics import run_diagnostics
        self.busy=True;self.stop.clear();self.report=None;self.tree.delete(*self.tree.get_children());self.percent.set(0);self.detail.set("Seleziona un esito per leggere il dettaglio completo.")
        self.run_button.configure(state="disabled");self.option.configure(state="disabled");self.save_button.configure(state="disabled");self.cancel_button.configure(state="normal")
        full=self.full.get()
        def worker():
            try:self.events.put(("done",run_diagnostics(full=full,cancel=self.stop.is_set,progress=lambda n,t,label:self.events.put(("progress",n,t,label)))))
            except Exception as exc:self.events.put(("error",type(exc).__name__))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=="progress":
                    _,n,t,label=event;self.percent.set(n/t*100);self.status.set(f"{n}/{t} · {label}")
                else:
                    self.busy=False;self.run_button.configure(state="normal");self.option.configure(state="normal");self.cancel_button.configure(state="disabled")
                    if event[0]=="done":
                        self.report=event[1]
                        for row in self.report["tests"]:
                            self.tree.insert("","end",values=(tr(row["test"]),"OK" if row["status"]=="ok" else tr("Errore"),tr(row["detail"])))
                        state=self.report["status"]
                        self.status.set({"ok":"Tutti i test selezionati superati.","errore":"Uno o più test non riusciti: controlla il rapporto.","interrotta":"Diagnostica interrotta."}[state])
                        self.save_button.configure(state="normal")
                    else:self.status.set("Impossibile completare la diagnosi: "+event[1])
        except queue.Empty:pass
        finally:self._poll_job=self.after(75,self.poll)
    def save(self):
        if self.busy or self.report is None:return
        from diagnostics import save_diagnostic_report
        target=filedialog.asksaveasfilename(parent=self,defaultextension=".json",initialfile="PDFPulito_diagnostica.json",filetypes=[("Rapporto JSON","*.json")])
        if target:
            try:save_diagnostic_report(diagnostic_report(self.report),target);self.status.set("Rapporto salvato.")
            except Exception as exc:messagebox.showerror("Rapporto",str(exc),parent=self)
    def close(self):
        if self.busy:
            self.stop.set();self.status.set("Interruzione: attendi la fine del test in corso.")
        else:self.destroy()
    def destroy(self):
        if self._poll_job is not None:
            try:self.after_cancel(self._poll_job)
            except tk.TclError:pass
            self._poll_job=None
        super().destroy()
