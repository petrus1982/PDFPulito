"""PDFPulito desktop interface, Italian."""
import dataclasses, queue, threading, time
from pathlib import Path
from ui_i18n import tk
from ui_i18n import ttk, filedialog, messagebox, simpledialog
from PIL import Image, ImageTk
import pymupdf as pdf
from engine import Settings, PagePlan, process, preview, Cancelled, is_encrypted_pdf

from version import VERSION
from i18n import (tr, language, load_preference, save_preference, resolve_language,
                  initialize_language, normalize_range, range_display)
ASSETS=Path(__file__).resolve().parent/"assets"
class PagePlanDialog(simpledialog.Dialog):
    def __init__(self,parent,plan,total):
        self.plan=plan; self.total=total
        super().__init__(parent,title="Selezione pagine")
    def body(self,master):
        ttk.Label(master,text=f"Documento: {self.total} pagine",font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(0,8))
        ttk.Label(master,text="Pagine da pulire (tutte, nessuna, oppure 1,3-5):").pack(anchor="w")
        self.clean=ttk.Entry(master,width=40)
        self.clean.insert(0,range_display(self.plan.clean)); self.clean.pack(fill="x",pady=(2,9))
        ttk.Label(master,text="Pagine da eliminare (lascia vuoto per nessuna):").pack(anchor="w")
        self.delete=ttk.Entry(master,width=40)
        self.delete.insert(0,self.plan.delete); self.delete.pack(fill="x",pady=(2,9))
        ttk.Label(master,text="Rotazioni manuali (es. 2:90,4:180; 0 blocca l’auto):").pack(anchor="w")
        self.rotations=ttk.Entry(master,width=40)
        self.rotations.insert(0,self.plan.rotations); self.rotations.pack(fill="x",pady=(2,9))
        ttk.Label(master,text="Le altre pagine verranno copiate senza filtri.\nL’eliminazione prevale sulla pulizia; l’originale resta intatto.",wraplength=365).pack(anchor="w")
        return self.clean
    def validate(self):
        try:
            self.plan=PagePlan(normalize_range(self.clean.get().strip() or "tutte"),normalize_range(self.delete.get().strip()),self.rotations.get().strip())
            self.plan.resolve(self.total)
            return True
        except ValueError as e:
            messagebox.showerror("Selezione pagine",str(e),parent=self); return False
    def apply(self): self.result=self.plan

class LanguageDialog(simpledialog.Dialog):
    def __init__(self,parent,current):
        self.current=current
        super().__init__(parent,title="Lingua / Language")
    def body(self,master):
        ttk.Label(master,text="Cambia lingua dell’interfaccia. La lingua OCR resta indipendente.",wraplength=390).pack(anchor="w",pady=(4,12))
        self.choice=tk.StringVar(master=master,value=self.current)
        for key,label in (("auto","Sistema (automatico)"),("it","Italiano"),("en","English")):
            ttk.Radiobutton(master,text=label,value=key,variable=self.choice).pack(anchor="w",pady=4)
        return None
    def apply(self):self.result=self.choice.get()

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.restart_language=None
        self.title("PDFPulito • "+VERSION)
        self.geometry("1280x820"); self.minsize(980,670)
        self.configure(bg="#edf1f5")
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.files=[]; self.plans={}; self.events=queue.Queue(); self.stop=threading.Event()
        self.busy=False; self.preview_busy=False; self.images=[]; self.preview_images=None
        self.preview_resize_job=None; self.page_count=0; self.started=0
        self.zoom=tk.StringVar(value="Adatta"); self.compare_mode=tk.StringVar(value="Affiancate"); self.compare_original=False; self.common_scale=tk.BooleanVar(value=True); self.metrics=tk.StringVar(value="Nessun documento")
        self.plan_label=tk.StringVar(value="Pagine: aggiungi un PDF.")
        self.rotation_label=tk.StringVar(value="Orientamento: nessun documento")
        self.progress_label=tk.StringVar(value="0%"); self.mode_label=tk.StringVar(value="Colore")
        try:
            self.brand_image=ImageTk.PhotoImage(Image.open(ASSETS/"logo.png").resize((48,48),Image.Resampling.LANCZOS))
            self.iconphoto(True,self.brand_image)
        except Exception: self.brand_image=None
        self.settings=Settings()
        self.vars={f.name: (tk.BooleanVar(value=getattr(self.settings,f.name)) if isinstance(getattr(self.settings,f.name),bool)
                 else tk.IntVar(value=getattr(self.settings,f.name)) if isinstance(getattr(self.settings,f.name),int)
                 else tk.StringVar(value=getattr(self.settings,f.name))) for f in dataclasses.fields(Settings)}
        self.directory=tk.StringVar(value=""); self.page=tk.IntVar(value=1); self.status=tk.StringVar(value="Aggiungi un PDF per iniziare.")
        self.percent=tk.DoubleVar(); self.preset=tk.StringVar(value="Scansione standard"); self.controls=[]
        style=ttk.Style(self); style.theme_use("clam")
        style.configure("TFrame",background="#edf1f5")
        style.configure("TLabel",background="#edf1f5",foreground="#253449",font=("Segoe UI",10))
        style.configure("TCheckbutton",background="#edf1f5",foreground="#253449")
        style.configure("TButton",font=("Segoe UI",10),padding=6)
        style.configure("Accent.TButton",background="#087f76",foreground="white",font=("Segoe UI",10,"bold"))
        style.map("Accent.TButton",background=[("active","#096b65"),("disabled","#9eabb0")])
        self.build()
        self.page.trace_add("write",lambda *a:(self.update_rotation_label(),self.mark_preview_stale()))
        for v in self.vars.values(): v.trace_add("write",lambda *a:self.mark_preview_stale())
        self._poll_job=self.after(100,self.poll)
        self.bind("<Control-o>",lambda e:self.add() if not self.busy else None)
        self.bind("<F5>",lambda e:self.start_preview())
        self.bind("<F1>",lambda e:self.instructions() if not (self.busy or self.preview_busy) else None)

    def build(self):
        head=tk.Frame(self,bg="#163448",height=75); head.pack(fill="x"); head.pack_propagate(False)
        if self.brand_image: tk.Label(head,image=self.brand_image,bg="#163448").pack(side="left",padx=(18,7))
        tk.Label(head,text="PDFPulito",font=("Segoe UI",24,"bold"),bg="#163448",fg="white").pack(side="left",padx=(0,22))
        tk.Label(head,text="Pulizia, restauro e ottimizzazione PDF",font=("Segoe UI",11),bg="#163448",fg="#c7dce5").pack(side="left")
        tk.Label(head,text="v"+VERSION+"  •  Offline",font=("Segoe UI",10),bg="#163448",fg="#a6e3db").pack(side="right",padx=22)
        self.btn(head,"Lingua / Language",self.choose_language).pack(side="right",padx=(8,0))
        body=ttk.Frame(self,padding=14); body.pack(fill="both",expand=True)
        sidebar=ttk.Frame(body,width=360); sidebar.pack(side="left",fill="y",padx=(0,15)); sidebar.pack_propagate(False)
        # Scrollable sidebar fits smaller screens.
        canvas=tk.Canvas(sidebar,background="#edf1f5",highlightthickness=0); scroll=ttk.Scrollbar(sidebar,orient="vertical",command=canvas.yview)
        scroll.pack(side="right",fill="y"); canvas.pack(side="left",fill="both",expand=True); canvas.configure(yscrollcommand=scroll.set)
        side=ttk.Frame(canvas,padding=(3,0,9,0)); win=canvas.create_window(0,0,anchor="nw",window=side)
        side.bind("<Configure>",lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e: canvas.itemconfigure(win,width=e.width))
        # Mouse wheel on the scrollable settings pane, without intercepting
        # scrolling elsewhere or installing a global Tk binding.
        def scroll_settings(e):
            if getattr(e,"num",None)==4: delta=-1
            elif getattr(e,"num",None)==5: delta=1
            else: delta=-1 if e.delta>0 else 1
            canvas.yview_scroll(delta*3,"units")
            return "break"
        self.section(side,"Documenti")
        bar=ttk.Frame(side); bar.pack(fill="x",pady=4)
        self.btn(bar,"Aggiungi PDF",self.add).pack(side="left",expand=True,fill="x",padx=(0,4))
        self.btn(bar,"Rimuovi",self.remove).pack(side="left")
        self.list=tk.Listbox(side,height=5,font=("Segoe UI",10),bg="white",fg="#253449",selectmode="browse",exportselection=False)
        self.list.pack(fill="x"); self.list.bind("<<ListboxSelect>>",self.selection)
        ttk.Label(side,textvariable=self.metrics,wraplength=310).pack(anchor="w",pady=(4,0))
        self.btn(side,"Aggiungi cartella…",self.add_folder).pack(fill="x",pady=(4,0))
        self.btn(side,"Centro documenti…",self.open_document_studio).pack(fill="x",pady=(4,0))
        self.btn(side,"Archivio e sicurezza…",self.open_security_studio).pack(fill="x",pady=(4,0))
        self.btn(side,"Stampa professionale…",self.open_print_studio).pack(fill="x",pady=(4,0))
        self.btn(side,"Ottimizza PDF…",self.open_optimizer).pack(fill="x",pady=(4,0))
        self.btn(side,"Organizza pagine…",self.open_organizer).pack(fill="x",pady=(4,0))
        self.btn(side,"Seleziona pagine…",self.edit_plan).pack(fill="x",pady=(4,0))
        ttk.Label(side,textvariable=self.plan_label,wraplength=310).pack(anchor="w",pady=(3,0))
        self.section(side,"Impostazioni")
        ttk.Label(side,text="Profilo").pack(anchor="w")
        c=ttk.Combobox(side,textvariable=self.preset,state="readonly",values=["Scansione standard","Restauro leggero / fotografie","Testo in bianco e nero","Archivio ad alta qualità","Stampa: fondo bianco","Restauro avanzato","Personalizzato"])
        c.pack(fill="x",pady=(2,6)); c.bind("<<ComboboxSelected>>",self.apply_preset); self.controls.append(c)
        profile_bar=ttk.Frame(side); profile_bar.pack(fill="x",pady=(0,5))
        self.btn(profile_bar,"Salva profilo…",self.save_custom_profile).pack(side="left",expand=True,fill="x",padx=(0,4))
        self.btn(profile_bar,"Carica profilo…",self.load_custom_profile).pack(side="left",expand=True,fill="x")
        self.combo(side,"Risoluzione (dpi)","dpi",[150,200,300,400,600])
        row=ttk.Frame(side); row.pack(fill="x",pady=3)
        ttk.Label(row,text="Modalità immagine").pack(side="left")
        mode=ttk.Combobox(row,textvariable=self.mode_label,values=["Colore","Scala di grigi","Bianco e nero"],state="readonly",width=15)
        mode.pack(side="right"); self.controls.append(mode)
        mode.bind("<<ComboboxSelected>>",lambda e:self.vars["mode"].set({"Colore":"color","Scala di grigi":"gray","Bianco e nero":"bw"}[self.mode_label.get()]))
        for name,label in [("clean","Pulizia del fondo"),("contrast","Contrasto"),("sharpen","Nitidezza"),("whiten","Sbianca toni chiari (opzionale)"),("quality","Qualità JPEG (100 = PNG)")]:
            row=ttk.Frame(side); row.pack(fill="x")
            ttk.Label(row,text=label).pack(side="left")
            ttk.Label(row,textvariable=self.vars[name],width=4).pack(side="right")
            scale=ttk.Scale(side,from_=50 if name=="quality" else 0,to=100,variable=self.vars[name],command=lambda value,n=name:self.vars[n].set(round(float(value))))
            scale.pack(fill="x",pady=(0,4)); self.controls.append(scale)
        for name,label in [("deskew","Raddrizza inclinazioni leggere"),("despeckle","Riduci piccoli disturbi"),("crop","Ritaglia margini (cambia formato)"),("blank","Rimuovi pagine quasi bianche"),("preserve_text","Conserva pagine con testo digitale"),("ocr","OCR integrato (testo ricercabile, offline)")]:
            check=ttk.Checkbutton(side,text=label,variable=self.vars[name]); check.pack(anchor="w",pady=2); self.controls.append(check)
        self.combo(side,"Lingua OCR","language",["ita","eng","ita+eng"])
        self.section(side,"Restauro avanzato")
        for key,label in [("border_crop","Ritaglia bordi scuri dello scanner"),("spot_remove","Riduci puntini scuri isolati")]:
            check=ttk.Checkbutton(side,text=label,variable=self.vars[key]); check.pack(anchor="w",pady=2); self.controls.append(check)
        row=ttk.Frame(side); row.pack(fill="x")
        ttk.Label(row,text="Correzione ombre e fondo irregolare").pack(side="left")
        ttk.Label(row,textvariable=self.vars["shadow"],width=4).pack(side="right")
        scale=ttk.Scale(side,from_=0,to=100,variable=self.vars["shadow"],command=lambda value:self.vars["shadow"].set(round(float(value))))
        scale.pack(fill="x",pady=(0,4)); self.controls.append(scale)
        ttk.Label(side,text="Controlla l’anteprima su fotografie, timbri e note tenui.",wraplength=310).pack(anchor="w",pady=(2,4))
        self.section(side,"Formato di uscita")
        self.combo(side,"Dimensione pagine","paper_size",["Originale","A3","A4","A5"])
        self.combo(side,"Orientamento","format_orientation",["Verticale","Orizzontale","Auto"])
        self.combo(side,"Margine minimo (mm)","margin_mm",[0,3,5,10,15,20,25,30])
        ttk.Label(side,text="Il formato si applica a tutte le pagine conservate, anche digitali o non selezionate. Adatta senza deformare; margini bianchi.",wraplength=310).pack(anchor="w",pady=(2,4))

        self.section(side,"Destinazione")
        ttk.Entry(side,textvariable=self.directory,state="readonly").pack(fill="x",pady=(0,3))
        self.btn(side,"Scegli cartella",self.folder).pack(fill="x")
        ttk.Label(side,text="Se vuota: cartella del documento originale.",wraplength=310).pack(anchor="w",pady=4)
        # Bind the mouse wheel to sidebar children, preserving combo selection.
        def bind_scroll(widget):
            if not isinstance(widget, (ttk.Combobox,tk.Listbox)):
                widget.bind("<MouseWheel>",scroll_settings,add="+")
                widget.bind("<Button-4>",scroll_settings,add="+")
                widget.bind("<Button-5>",scroll_settings,add="+")
            for child in widget.winfo_children(): bind_scroll(child)
        bind_scroll(side)
        right=ttk.Frame(body); right.pack(side="left",fill="both",expand=True)
        top=ttk.Frame(right); top.pack(fill="x")
        ttk.Label(top,text="Anteprima comparativa",font=("Segoe UI",14,"bold")).pack(side="left")
        self.preview_button=ttk.Button(top,text="Aggiorna anteprima (F5)",command=self.start_preview); self.preview_button.pack(side="right")
        toolbar=ttk.Frame(right); toolbar.pack(fill="x",pady=(8,0))
        ttk.Button(toolbar,text="‹",width=3,command=lambda:self.step_page(-1)).pack(side="left")
        ttk.Label(toolbar,text="Pagina").pack(side="left",padx=(8,3))
        self.page_entry=ttk.Spinbox(toolbar,from_=1,to=1,textvariable=self.page,width=6); self.page_entry.pack(side="left")
        self.page_entry.bind("<Return>",lambda e:self.start_preview())
        self.total_label=ttk.Label(toolbar,text=" / —"); self.total_label.pack(side="left",padx=(4,8))
        ttk.Button(toolbar,text="›",width=3,command=lambda:self.step_page(1)).pack(side="left")
        zoom=ttk.Combobox(toolbar,textvariable=self.zoom,values=["Adatta","100%","150%","200%"],state="readonly",width=9)
        zoom.pack(side="right"); zoom.bind("<<ComboboxSelected>>",lambda e:self.draw_previews())
        ttk.Label(toolbar,text="Zoom").pack(side="right",padx=6)
        rotation_row=ttk.Frame(right); rotation_row.pack(fill="x",pady=(6,0))
        self.rotation_controls=[]
        auto=ttk.Checkbutton(rotation_row,text="Rotazione automatica di tutte le pagine",variable=self.vars["auto_rotate"],command=self.toggle_rotation)
        auto.pack(side="left"); self.controls.append(auto); self.rotation_controls.append(auto)
        manual_row=ttk.Frame(right); manual_row.pack(fill="x",pady=(4,0))
        for label,action in [
            ("↶ 90°",lambda:self.change_rotation(-90)),
            ("↷ 90°",lambda:self.change_rotation(90)),
            ("180°",lambda:self.change_rotation(180)),
            ("Mantieni 0°",lambda:self.change_rotation(0,absolute=True)),
            ("Ripristina",lambda:self.change_rotation(None))]:
            button=self.btn(manual_row,label,action)
            button.pack(side="left",padx=(0,4)); self.rotation_controls.append(button)
        ttk.Label(right,textvariable=self.rotation_label,wraplength=550).pack(anchor="w",pady=(2,0))
        compare=ttk.Frame(right); compare.pack(fill="x",pady=(5,0))
        ttk.Label(compare,text="Confronto").pack(side="left")
        mode=ttk.Combobox(compare,textvariable=self.compare_mode,state="readonly",values=["Affiancate","Alternata"],width=12)
        mode.pack(side="left",padx=5); mode.bind("<<ComboboxSelected>>",lambda e:self.set_compare_mode())
        ttk.Checkbutton(compare,text="Scala comune",variable=self.common_scale,command=self.draw_previews).pack(side="left",padx=4)
        self.compare_button=ttk.Button(compare,text="Mostra originale",command=self.swap_compare)
        self.compare_button.pack(side="right"); self.compare_button.configure(state="disabled")
        views=ttk.Frame(right); views.pack(fill="both",expand=True,pady=10)
        views.columnconfigure(0,weight=1,uniform="preview"); views.columnconfigure(1,weight=1,uniform="preview"); views.rowconfigure(0,weight=1)
        self.panels=[]; self.preview_wrappers=[]; self.preview_headers=[]; self.views=views
        for index,name in enumerate(("Originale","Dopo la pulizia")):
            wrapper=ttk.Frame(views); wrapper.grid(row=0,column=index,sticky="nsew",padx=3)
            wrapper.columnconfigure(0,weight=1); wrapper.rowconfigure(1,weight=1); self.preview_wrappers.append(wrapper)
            label=tk.Label(wrapper,text=name,font=("Segoe UI",11,"bold"),bg="#d9e7eb" if index==0 else "#cfeee8",fg="#254350",anchor="w",padx=10,pady=7)
            label.grid(row=0,column=0,columnspan=2,sticky="ew"); self.preview_headers.append(label)
            panel=tk.Canvas(wrapper,bg="#dce4e9",highlightthickness=0,width=240,height=250)
            sy=ttk.Scrollbar(wrapper,orient="vertical",command=panel.yview)
            sx=ttk.Scrollbar(wrapper,orient="horizontal",command=panel.xview)
            panel.configure(xscrollcommand=sx.set,yscrollcommand=sy.set)
            panel.grid(row=1,column=0,sticky="nsew"); sy.grid(row=1,column=1,sticky="ns"); sx.grid(row=2,column=0,sticky="ew")
            panel.bind("<Configure>",lambda e:self.schedule_preview_resize())
            self.panels.append(panel)
        self.preview_note=ttk.Label(right,text="L’anteprima è a risoluzione ridotta; controlla i risultati sul PDF finale.",wraplength=650)
        self.preview_note.pack(anchor="w")
        foot=ttk.Frame(self,padding=(17,6,17,14)); foot.pack(side="bottom",fill="x",before=body)
        ttk.Label(foot,textvariable=self.status,wraplength=1000).pack(anchor="w")
        line=ttk.Frame(foot); line.pack(fill="x",pady=6)
        ttk.Progressbar(line,variable=self.percent,maximum=100).pack(side="left",fill="x",expand=True)
        ttk.Label(line,textvariable=self.progress_label,width=7,anchor="e").pack(side="right")
        actions=ttk.Frame(foot); actions.pack(fill="x")
        self.start_button=ttk.Button(actions,text="Avvia elaborazione / Riprendi",style="Accent.TButton",command=self.start)
        self.start_button.pack(side="right")
        self.stop_button=ttk.Button(actions,text="Interrompi e salva avanzamento",command=self.stop.set,state="disabled")
        self.stop_button.pack(side="right",padx=8)
        self.btn(actions,"Guida (F1)",self.instructions).pack(side="left")
        self.btn(actions,"Diagnostica…",self.diagnostics).pack(side="left",padx=6)

    def choose_language(self):
        if self.busy or self.preview_busy:return
        dialog=LanguageDialog(self,load_preference())
        if dialog.result is None:return
        chosen=dialog.result
        try:save_preference(chosen)
        except OSError as exc:
            messagebox.showerror("Lingua interfaccia",f"Impossibile salvare la lingua: {exc}",parent=self)
            return
        if resolve_language(chosen)==language():
            self.status.set("Lingua salvata. Riavvia PDFPulito per applicarla.")
            return
        if messagebox.askyesno("Lingua interfaccia","Applicare subito la nuova lingua? La coda e le impostazioni non salvate verranno azzerate. I file non saranno modificati.",parent=self):
            self.restart_language=chosen
            self.destroy()
        else:self.status.set("Lingua salvata. Riavvia PDFPulito per applicarla.")

    def btn(self,parent,text,command):
        b=ttk.Button(parent,text=text,command=command); self.controls.append(b); return b
    def section(self,parent,text):
        ttk.Label(parent,text=text,font=("Segoe UI",13,"bold")).pack(anchor="w",pady=(9,4))
    def combo(self,parent,label,key,values):
        row=ttk.Frame(parent); row.pack(fill="x",pady=3)
        ttk.Label(row,text=label).pack(side="left")
        c=ttk.Combobox(row,textvariable=self.vars[key],values=values,state="readonly",width=10)
        c.pack(side="right"); self.controls.append(c)
    def apply_preset(self,event=None):
        data={"Scansione standard":Settings(),
              "Restauro leggero / fotografie":Settings(clean=20,contrast=0,sharpen=12,quality=96),
              "Testo in bianco e nero":Settings(mode="bw",clean=75,contrast=20,sharpen=20,deskew=True),
              "Archivio ad alta qualità":Settings(dpi=400,clean=25,contrast=0,sharpen=10,quality=100),
              "Stampa: fondo bianco":Settings(dpi=300,clean=70,contrast=0,sharpen=25,whiten=75),
              "Restauro avanzato":Settings(dpi=300,clean=20,contrast=5,sharpen=15,border_crop=True,shadow=80,spot_remove=True,deskew=True)}
        if self.preset.get() in data:
            for k,v in dataclasses.asdict(data[self.preset.get()]).items():
                if k not in ("auto_rotate","paper_size","format_orientation","margin_mm"): self.vars[k].set(v)
            self.mode_label.set({"color":"Colore","gray":"Scala di grigi","bw":"Bianco e nero"}[self.vars["mode"].get()])
    def get_settings(self):
        s=Settings(**{k:v.get() for k,v in self.vars.items()}); s.validate(); return s
    def add(self):
        if self.busy or self.preview_busy:return
        self.add_paths(filedialog.askopenfilenames(filetypes=[("PDF","*.pdf")]))
    def add_paths(self,paths):
        for p in paths:
            p=Path(p).resolve()
            if p not in self.files and p.is_file():
                self.files.append(p); self.plans[p]=PagePlan(); self.list.insert("end",f"{p.name}  ·  {p.stat().st_size/1e6:.1f} MB")
        if self.files and not self.list.curselection(): self.list.selection_set(0); self.selection()
    def add_folder(self):
        if self.busy or self.preview_busy:return
        path=filedialog.askdirectory(parent=self)
        if not path:return
        recursive=messagebox.askyesno("Cartella","Includere anche le sottocartelle?",parent=self)
        from optimize import discover
        self.stop.clear();self.set_busy(True);self.percent.set(0);self.progress_label.set("…")
        self.status.set("Ricerca PDF nella cartella…")
        self.stop_button.config(text="Interrompi ricerca")
        def worker():
            try:self.events.put(("folder_done",discover(path,recursive,self.stop.is_set),None))
            except Cancelled:self.events.put(("folder_done",(),None))
            except Exception as e:self.events.put(("folder_done",(),str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def save_custom_profile(self):
        from profiles import save_profile
        try:
            s=self.get_settings()
            path=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Profilo PDFPulito","*.json")])
            if path:save_profile(path,s,"pulizia");self.status.set("Profilo di pulizia salvato.")
        except Exception as e:messagebox.showerror("Profilo",str(e),parent=self)
    def load_custom_profile(self):
        from profiles import load_profile
        if self.busy or self.preview_busy:return
        path=filedialog.askopenfilename(parent=self,filetypes=[("Profilo PDFPulito","*.json")])
        if path:
            try:
                s=load_profile(path,Settings,"pulizia")
                for k,v in dataclasses.asdict(s).items():self.vars[k].set(v)
                self.preset.set("Personalizzato")
                self.mode_label.set({"color":"Colore","gray":"Scala di grigi","bw":"Bianco e nero"}[s.mode])
                self.update_rotation_label();self.status.set("Profilo di pulizia caricato.")
            except Exception as e:messagebox.showerror("Profilo",str(e),parent=self)
    def open_document_studio(self):
        if self.busy or self.preview_busy:return
        from productivity_ui import DocumentStudio
        dialog=DocumentStudio(self,tuple(self.files));self.wait_window(dialog)
    def open_security_studio(self):
        if self.busy or self.preview_busy:return
        from security_ui import SecurityStudio
        dialog=SecurityStudio(self,tuple(self.files));self.wait_window(dialog)
    def open_print_studio(self):
        if self.busy or self.preview_busy:return
        from print_ui import PrintStudio
        dialog=PrintStudio(self,tuple(self.files));self.wait_window(dialog)
    def open_optimizer(self):
        if self.busy or self.preview_busy:return
        from optimize_ui import Optimizer
        dialog=Optimizer(self,tuple(self.files));self.wait_window(dialog)
    def remove(self):
        if self.busy or self.preview_busy:return
        sel=self.list.curselection()
        if sel:
            i=sel[0]; self.plans.pop(self.files.pop(i),None); self.list.delete(i)
            if self.files: self.list.selection_set(min(i,len(self.files)-1)); self.selection()
            else:
                self.total_label.config(text=" / —"); self.page_count=0; self.metrics.set("Nessun documento"); self.plan_label.set("Pagine: aggiungi un PDF."); self.update_rotation_label(); self.preview_images=None; self.draw_previews()
    def selection(self,event=None):
        if self.busy or self.preview_busy:return
        sel=self.list.curselection()
        if not sel: return
        try:
            path=self.files[sel[0]]
            with pdf.open(path) as d:
                if not d.is_pdf or is_encrypted_pdf(d) or not len(d):raise ValueError("PDF non valido, vuoto o cifrato: usa Archivio e sicurezza per sbloccarlo se autorizzato.")
                n=len(d)
            self.page_count=n; self.metrics.set(f"{len(self.files)} file in coda · Selezionato: {n} pagine · {path.stat().st_size/1e6:.1f} MB")
            self.page.set(1); self.page_entry.config(to=max(n,1)); self.total_label.config(text=f" / {n}")
            self.update_plan_label(path)
            self.preview_note.config(text=str(self.files[sel[0]]))
            self.preview_images=None; self.draw_previews()
        except Exception as e:
            self.page_count=0;self.total_label.config(text=" / —");self.metrics.set(f"{len(self.files)} file in coda · Selezione non leggibile");self.plan_label.set("Selezione non disponibile.");self.preview_images=None;self.draw_previews();self.update_rotation_label();self.preview_note.config(text=str(e));self.status.set(str(e))
    def update_plan_label(self,path):
        plan=self.plans.get(path,PagePlan())
        count=len(plan.rotation_map(self.page_count))
        self.plan_label.set(f"Pulisci: {plan.clean} · Elimina: {plan.delete or 'nessuna'} · Rotazioni manuali: {count}")
        self.update_rotation_label()
    def update_rotation_label(self):
        try:
            sel=self.list.curselection()
            if not sel or not self.page_count:
                self.rotation_label.set("Orientamento: nessun documento"); return
            index=self.page.get()-1
            if index<0 or index>=self.page_count:
                self.rotation_label.set("Orientamento: pagina non valida");return
            rotation=self.plans.get(self.files[sel[0]],PagePlan()).rotation_map(self.page_count).get(index)
            if rotation is None:
                value="Automatica" if self.vars["auto_rotate"].get() else "Originale"
            elif rotation==0: value="Originale bloccato (manuale)"
            else: value=f"Manuale {rotation}° in senso orario rispetto all’originale"
            self.rotation_label.set(f"Pagina {index+1} · {value}")
        except (tk.TclError,ValueError,IndexError):
            self.rotation_label.set("Orientamento: pagina non valida")
    def toggle_rotation(self):
        self.update_rotation_label()
        self.start_preview()
    def change_rotation(self,delta,absolute=False):
        if self.busy or self.preview_busy: return
        sel=self.list.curselection()
        if not sel: return
        try:
            index=self.page.get()-1
            if index<0 or index>=self.page_count: raise ValueError("Pagina non valida.")
            path=self.files[sel[0]]; plan=self.plans.get(path,PagePlan())
            mapping=plan.rotation_map(self.page_count)
            if delta is None: mapping.pop(index,None)
            elif absolute: mapping[index]=delta%360
            else: mapping[index]=(mapping.get(index,0)+delta)%360
            new=dataclasses.replace(plan,rotations=",".join(f"{i+1}:{v}" for i,v in sorted(mapping.items())))
            self.plans[path]=new
            self.update_plan_label(path)
            self.start_preview()
        except (ValueError,tk.TclError) as e:
            messagebox.showerror("Rotazione",str(e))

    def open_organizer(self):
        if self.busy or self.preview_busy:return
        from organizer_ui import Organizer
        dialog=Organizer(self,tuple(self.files))
        self.wait_window(dialog)

    def edit_plan(self):
        if self.busy or self.preview_busy: return
        sel=self.list.curselection()
        if not sel: return
        path=self.files[sel[0]]
        try:
            with pdf.open(path) as d:
                if not d.is_pdf or is_encrypted_pdf(d): raise ValueError("PDF non valido o cifrato: sbloccalo prima con la password proprietario.")
                total=len(d)
            dialog=PagePlanDialog(self,self.plans.get(path,PagePlan()),total)
            if dialog.result is not None:
                self.plans[path]=dialog.result; self.update_plan_label(path)
                self.preview_images=None; self.draw_previews()
                self.preview_note.config(text="Selezione aggiornata. Aggiorna l’anteprima.")
        except Exception as e: messagebox.showerror("Selezione pagine",str(e))
    def folder(self):
        p=filedialog.askdirectory()
        if p: self.directory.set(p)
    def mark_preview_stale(self):
        if self.preview_images:
            self.preview_note.configure(text="Impostazioni o pagina cambiate: aggiorna l’anteprima (F5).")

    def start_preview(self):
        sel=self.list.curselection()
        if not sel or self.preview_busy or self.busy: return
        try:
            path=self.files[sel[0]]; index=self.page.get()-1; s=self.get_settings(); plan=self.plans.get(path,PagePlan())
            with pdf.open(path) as d:
                if index<0 or index>=len(d): raise ValueError("Numero di pagina non valido.")
        except Exception as e: messagebox.showerror("Anteprima",str(e)); return
        self.preview_busy=True
        self.set_controls_enabled(False)
        self.status.set("Calcolo anteprima…")
        def worker():
            try: self.events.put(("preview",path,index,s,plan,*preview(path,index,s,plan)))
            except Exception as e: self.events.put(("preview_error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def set_controls_enabled(self,enabled):
        yes=not enabled
        for c in self.controls:
            try: c.configure(state="disabled" if yes else ("readonly" if isinstance(c,ttk.Combobox) else "normal"))
            except tk.TclError: pass
        self.list.config(state="disabled" if yes else "normal")
        self.start_button.config(state="disabled" if yes else "normal")
        self.preview_button.config(state="disabled" if yes else "normal")
        self.stop_button.config(state="normal" if self.busy else "disabled")
    def set_busy(self,yes):
        self.busy=yes
        self.set_controls_enabled(not (yes or self.preview_busy))
    def start(self):
        if self.busy or self.preview_busy:return
        if not self.files:
            messagebox.showinfo("PDFPulito","Aggiungi almeno un PDF."); return
        try: s=self.get_settings()
        except Exception as e: messagebox.showerror("Impostazioni",str(e)); return
        if s.blank and not messagebox.askyesno("Pagine bianche","La rimozione automatica potrebbe eliminare pagine con note molto chiare. Continuare?"): return
        if self.busy or self.preview_busy: return
        jobs=[]; used=set(); num_deleted=0; existing=[]
        for src in self.files:
            target=(Path(self.directory.get()) if self.directory.get() else src.parent)/(src.stem+"_pulito.pdf")
            if target in used:
                messagebox.showerror("Destinazione",f"Nome duplicato: {target}. Cambia cartella o rinomina il file."); return
            used.add(target)
            if target.exists():
                existing.append(target.name)
                continue
            plan=self.plans.get(src,PagePlan())
            try:
                with pdf.open(src) as d:
                    if not d.is_pdf or is_encrypted_pdf(d): raise ValueError("PDF non valido o cifrato: sbloccalo prima con la password proprietario.")
                    _,deleted=plan.resolve(len(d))
                    num_deleted+=len(deleted)
            except Exception as e:
                messagebox.showerror("Selezione pagine",f"{src.name}: {e}"); return
            jobs.append((src,target,plan))
        if existing and not messagebox.askyesno("Destinazioni esistenti",f"{len(existing)} risultati esistono già. Saltarli senza modificarli e continuare con gli altri?\n"+"\n".join(existing[:10])):
            return
        if not jobs:
            messagebox.showinfo("PDFPulito","Nessun file nuovo da elaborare. Scegli un’altra cartella di destinazione."); return
        if num_deleted and not messagebox.askyesno("Eliminazione pagine",
                f"Eliminare {num_deleted} pagine selezionate nei risultati? Gli originali non saranno modificati."): return
        self.stop.clear(); self.set_busy(True); self.percent.set(0); self.progress_label.set("0%"); self.started=time.monotonic()
        def worker():
            errors=[]; successes=[]
            for i,(src,target,plan) in enumerate(jobs):
                if self.stop.is_set(): break
                try:
                    def progress(n,total,msg): self.events.put(("progress",(i+n/total)/len(jobs)*100,f"{i+1}/{len(jobs)} · {src.name} · {msg}"))
                    r=process(src,target,s,progress,self.stop.is_set,plan=plan)
                    successes.append(f"{target.name}: {r['output_pages']} pagine, {r['manual_removed']} eliminate manualmente, {r['blank_removed']} bianche rimosse, {r['unchanged']} copiate senza filtri, {r['preserved']} digitali, {r['reduced_dpi']} a dpi ridotti, {r['auto_rotated']} ruotate automaticamente, {r['manual_rotated']} manualmente, {r['orientation_uncertain']} orientamento incerto, {r['border_cropped']} bordi ritagliati, {r['shadow_corrected']} con filtro ombre, {r['spot_pages']} con puntinatura ridotta, {r['formatted']} formattate")
                except Cancelled: break
                except Exception as e: errors.append(f"{src.name}: {e}")
            self.events.put(("done",successes,errors,self.stop.is_set()))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                e=self.events.get_nowait(); kind=e[0]
                if kind=="progress":
                    self.percent.set(e[1]); self.progress_label.set(f"{e[1]:.0f}%"); self.status.set(e[2])
                elif kind in ("preview","preview_error"):
                    self.preview_busy=False; self.set_controls_enabled(not self.busy)
                    if kind=="preview":
                        _,path,index,settings,plan,before,after,note=e
                        sel=self.list.curselection()
                        try:
                            current_settings=self.get_settings()
                        except Exception:
                            current_settings=None
                        if sel and self.files[sel[0]]==path and self.page_entry.get()==str(index+1) and current_settings==settings and self.plans.get(path,PagePlan())==plan:
                            self.preview_images=(before,after); self.compare_original=False; self.compare_button.configure(text="Mostra originale"); self.draw_previews(reset=True)
                            self.preview_note.config(text=note)
                            self.status.set("Anteprima completata.")
                        else:
                            self.status.set("Anteprima non aggiornata: pagina o impostazioni cambiate. Premi F5.")
                    else: self.status.set(e[1])
                elif kind=="folder_done":
                    self.set_busy(False);self.stop_button.config(text="Interrompi e salva avanzamento")
                    if e[2]:messagebox.showerror("Cartella",e[2],parent=self)
                    elif not self.stop.is_set():self.add_paths(e[1])
                    self.status.set("Ricerca interrotta." if self.stop.is_set() else f"{len(self.files)} PDF in coda.")
                    self.progress_label.set("0%")
                elif kind=="done":
                    self.set_busy(False)
                    _,ok,errors,stopped=e
                    self.status.set("Interrotto: puoi riprendere con le stesse impostazioni." if stopped else f"Completato: {len(ok)} file, {len(errors)} errori.")
                    if not stopped and not errors: self.percent.set(100); self.progress_label.set("100%")
                    messagebox.showinfo("Risultati","\n".join(ok+errors) or "Elaborazione interrotta. Il lavoro salvato è riprendibile.")
        except queue.Empty: pass
        finally: self._poll_job=self.after(100,self.poll)
    def instructions(self):
        if self.busy or self.preview_busy:return
        from release_ui import GuideDialog
        self.wait_window(GuideDialog(self))
    def diagnostics(self):
        if self.busy or self.preview_busy:return
        from release_ui import DiagnosticDialog
        self.wait_window(DiagnosticDialog(self))
    def step_page(self,delta):
        if self.busy or self.preview_busy or not self.page_count: return
        try: n=self.page.get()
        except tk.TclError: n=1
        self.page.set(max(1,min(self.page_count,n+delta))); self.start_preview()
    def schedule_preview_resize(self):
        if self.preview_resize_job: self.after_cancel(self.preview_resize_job)
        self.preview_resize_job=self.after(100,self.draw_previews)
    def set_compare_mode(self):
        alternate=self.compare_mode.get()=="Alternata"
        self.compare_original=False
        if alternate:
            self.preview_wrappers[0].grid_remove()
            self.preview_wrappers[1].grid_configure(column=0,columnspan=2)
        else:
            self.preview_wrappers[0].grid()
            self.preview_wrappers[1].grid_configure(column=1,columnspan=1)
        self.compare_button.configure(state="normal" if alternate else "disabled",text="Mostra originale")
        self.draw_previews(reset=True)

    def swap_compare(self):
        if self.compare_mode.get()!="Alternata": return
        self.compare_original=not self.compare_original
        self.compare_button.configure(text="Mostra risultato" if self.compare_original else "Mostra originale")
        self.draw_previews()

    def draw_previews(self,reset=False):
        if self.preview_resize_job:
            try:self.after_cancel(self.preview_resize_job)
            except tk.TclError:pass
        self.preview_resize_job=None
        self.images=[]
        alternate=self.compare_mode.get()=="Alternata"
        self.preview_headers[1].configure(text="Originale (vista alternata)" if alternate and self.compare_original else "Dopo l’elaborazione")
        visible=[1] if alternate else [0,1]
        common=None
        if self.preview_images and self.common_scale.get():
            # Shared screen scale based on physical page size, including a
            # changed format and unequal preview raster resolutions.
            sizes=[im.info.get("preview_pt_size",im.size) for im in self.preview_images]
            if self.zoom.get()=="Adatta":
                maxw=max(v[0] for v in sizes); maxh=max(v[1] for v in sizes)
                common=min(min(max(1,self.panels[i].winfo_width()-18)/maxw,max(1,self.panels[i].winfo_height()-18)/maxh) for i in visible)
            else:
                common=min(self.preview_images[0].width/sizes[0][0]*int(self.zoom.get().strip("%"))/100,4000/max(max(v) for v in sizes))
        for i in visible:
            panel=self.panels[i]
            panel.delete("all")
            w=max(1,panel.winfo_width()); h=max(1,panel.winfo_height())
            if not self.preview_images:
                panel.configure(scrollregion=(0,0,w,h))
                panel.create_text(w/2,h/2,text="Seleziona un PDF e aggiorna\nl’anteprima",fill="#526b79",font=("Segoe UI",11),justify="center")
                continue
            index=0 if alternate and self.compare_original else i
            im=self.preview_images[index].copy()
            if common is not None:
                pw,ph=im.info.get("preview_pt_size",im.size)
                # Bound display raster to avoid extreme memory usage when zooming.
                c=min(common,4000/max(pw,ph))
                im=im.resize((max(1,round(pw*c)),max(1,round(ph*c))),Image.Resampling.LANCZOS)
            elif self.zoom.get()=="Adatta":
                im.thumbnail((max(1,w-18),max(1,h-18)),Image.Resampling.LANCZOS)
            else:
                scale=int(self.zoom.get().strip("%"))/100
                im=im.resize((max(1,int(im.width*scale)),max(1,int(im.height*scale))),Image.Resampling.LANCZOS)
            rendered=ImageTk.PhotoImage(im); self.images.append(rendered)
            cw=max(w,im.width+18); ch=max(h,im.height+18)
            panel.configure(scrollregion=(0,0,cw,ch))
            panel.create_image(cw/2,ch/2,image=rendered,anchor="center")
            if reset: panel.xview_moveto(0); panel.yview_moveto(0)
    def destroy(self):
        for attr in ("_poll_job","preview_resize_job"):
            job=getattr(self,attr,None)
            if job:
                try:self.after_cancel(job)
                except tk.TclError:pass
                setattr(self,attr,None)
        super().destroy()
    def close(self):
        if self.preview_busy:
            self.status.set("Attendi il completamento dell’anteprima prima di chiudere.");return
        if self.busy:
            if messagebox.askyesno("Uscita","Interrompere il lavoro? Attendi il salvataggio prima di chiudere."):
                self.stop.set(); self.status.set("Salvataggio dell’avanzamento in corso…")
        else: self.destroy()

def run_app():
    initialize_language()
    while True:
        app=App()
        app.mainloop()
        if app.restart_language is None:break
        initialize_language(app.restart_language)

if __name__=="__main__": run_app()
