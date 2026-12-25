"""PDFPulito Studio desktop interface (Italian / English)."""
import dataclasses, queue, threading, time, sys, json, os, tempfile, math
from pathlib import Path
from ui_i18n import tk
from ui_i18n import ttk, filedialog, messagebox, simpledialog
from PIL import Image, ImageTk
import pymupdf as pdf
from engine import Settings, PagePlan, process, preview, Cancelled, is_encrypted_pdf

from version import VERSION
from desktop_tools import WindowsFileDrop, dropped_pdfs, prepare_dpi, setup_window, scaled, valid_scale, cycle_focus, SCALES
from studio_tools import PlanHistory, save_session, load_session, inspect_page, estimate_size, update_history, read_history
from i18n import (tr, language, load_preference, save_preference, resolve_language,
                  initialize_language, normalize_range, range_display, preference_path)
ASSETS=Path(__file__).resolve().parent/"assets"
STUDIO_THEMES={
    "light":dict(bg="#f3f5f9",card="#ffffff",raised="#edf1f7",text="#17243a",muted="#5f6e81",line="#dce2eb",accent="#176ad5",button="#ffffff",active="#1259b4",selected="#e6f0ff",preview="#e1e6ed",disabled="#d9e1eb",disabled_text="#546476"),
    "dark":dict(bg="#111925",card="#172231",raised="#1c2a3b",text="#e7edf5",muted="#a4b4c8",line="#304055",accent="#69aaff",button="#10243e",active="#9ac8ff",selected="#243b58",preview="#0d1521",disabled="#304055",disabled_text="#9eafc5"),
}
THEME_CHOICES=("auto","light","dark")
def windows_theme():
    if sys.platform=="win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                light,_=winreg.QueryValueEx(key,"AppsUseLightTheme")
            return "light" if light else "dark"
        except (OSError,ValueError,TypeError):
            pass
    return "light"
def theme_path():
    return preference_path().with_name("studio_appearance.json")
def load_appearance():
    try:
        p=theme_path()
        if p.stat().st_size>65536:return {}
        data=json.loads(p.read_text(encoding="utf-8"));return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}
def load_theme():
    try:
        p=theme_path()
        if p.stat().st_size>65536:return "auto"
        value=json.loads(p.read_text(encoding="utf-8")).get("theme")
        return value if value in THEME_CHOICES else "auto"
    except (OSError,ValueError,AttributeError,TypeError):
        return "auto"
def save_theme(value,scale=None):
    if value not in THEME_CHOICES:raise ValueError("Invalid appearance")
    data=load_appearance();data["theme"]=value
    if scale is not None:data["scale"]=valid_scale(scale)
    p=theme_path();p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".studio-",suffix=".json",dir=p.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(data,f)
        os.replace(tmp,p)
    finally:
        try:os.unlink(tmp)
        except FileNotFoundError:pass
def thumbnail_pages(total,current,limit=4):
    """Bounded neighborhood; do not enumerate a very large document."""
    if total<=0:return ()
    current=max(1,min(total,current)); limit=max(1,min(6,limit))
    start=max(1,min(current-1,total-limit+1))
    return tuple(range(start,min(total+1,start+limit)))
def render_thumbnails(path,pages):
    """Read-only, bounded bitmap previews. No OCR, changes, or Tk operations."""
    result={}
    with pdf.open(path) as doc:
        if not doc.is_pdf or is_encrypted_pdf(doc):return result
        for n in pages:
            if not 1<=n<=len(doc):continue
            page=doc[n-1];rect=page.rect
            if not all(math.isfinite(x) and x>0 for x in (rect.width,rect.height)):continue
            scale=min(82/rect.width,108/rect.height,1.0)
            pix=page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False)
            result[n]=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    return result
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
        prepare_dpi();super().__init__()
        self.restart_language=None
        self.title("PDFPulito • "+VERSION)
        self.ui_scale=valid_scale(load_appearance().get("scale"));self.ui_ratio=setup_window(self,self.ui_scale)
        self.docs_width=min(scaled(self.ui_ratio,196),max(155,int(self.winfo_screenwidth()*.19)))
        self.tools_width=min(scaled(self.ui_ratio,330),max(245,int(self.winfo_screenwidth()*.30)))
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.files=[]; self.plans={}; self.plan_history=PlanHistory(); self.events=queue.Queue(); self.stop=threading.Event()
        self.busy=False; self.preview_busy=False; self.images=[]; self.preview_images=None
        self.preview_resize_job=None; self.page_count=0; self.started=0
        self.zoom=tk.StringVar(value="Adatta"); self.compare_mode=tk.StringVar(value="Alternata"); self.compare_original=False; self.common_scale=tk.BooleanVar(value=True); self.metrics=tk.StringVar(value="Nessun documento")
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
        self.style=ttk.Style(self)
        self.theme=load_theme(); self.colors=STUDIO_THEMES["light"]
        self._theme_job=None;self._thumb_job=None;self._thumb_generation=0;self._thumb_running=False;self._thumb_pending=None
        self._thumb_refs=[];self._thumb_request=None
        self.apply_appearance(self.theme)
        self.build()
        self.apply_appearance(self.theme)
        self.set_compare_mode()
        self.compare_button.configure(state="normal")
        self.page.trace_add("write",lambda *a:(self.update_rotation_label(),self.mark_preview_stale(),self.schedule_thumbnails()))
        for v in self.vars.values(): v.trace_add("write",lambda *a:self.mark_preview_stale())
        self._poll_job=self.after(100,self.poll)
        self._theme_job=self.after(4000,self.check_system_theme)
        self.bind("<Control-o>",lambda e:self.add() if not self.busy else None)
        self.bind("<F5>",lambda e:self.start_preview())
        self.bind("<Control-z>",lambda e:self.undo_plan() if not isinstance(e.widget,(tk.Entry,ttk.Entry,tk.Text,ttk.Spinbox,ttk.Combobox)) else None)
        self.bind("<Control-y>",lambda e:self.redo_plan() if not isinstance(e.widget,(tk.Entry,ttk.Entry,tk.Text,ttk.Spinbox,ttk.Combobox)) else None)
        self.bind("<Control-s>",lambda e:self.save_studio_session())
        self.bind("<F1>",lambda e:self.instructions() if not (self.busy or self.preview_busy) else None)
        self.bind("<Control-Shift-O>",lambda e:self.add_folder())
        self.bind("<Control-Prior>",lambda e:self.step_page(-1) if not (self.busy or self.preview_busy) else None)
        self.bind("<Control-Next>",lambda e:self.step_page(1) if not (self.busy or self.preview_busy) else None)
        self.bind("<F6>",lambda e:self.focus_panes());self.bind("<Shift-F6>",lambda e:self.focus_panes(True))
        self.file_drop=WindowsFileDrop(self,self.accept_drop)
        self.drop_hint.configure(text="Trascina qui uno o più PDF" if self.file_drop.active else "Aggiungi PDF (Ctrl+O)")
        if self.scale_limited:self.status.set("Scala adattata allo spazio disponibile sullo schermo.")

    def apply_appearance(self,value,persist=False):
        if value not in THEME_CHOICES:value="auto"
        self.theme=value; self.appearance=windows_theme() if value=="auto" else value
        c=STUDIO_THEMES[self.appearance]; self.colors=c
        s=self.style;s.theme_use("clam")
        self.configure(bg=c["bg"])
        s.configure(".",font=("Segoe UI",10),background=c["bg"],foreground=c["text"],bordercolor=c["line"],lightcolor=c["line"],darkcolor=c["line"])
        s.configure("TFrame",background=c["bg"])
        s.configure("Card.TFrame",background=c["card"])
        s.configure("TLabel",background=c["bg"],foreground=c["text"])
        for name,fg,size,weight in (("Card.TLabel","text",10,"normal"),("Brand.TLabel","text",17,"bold"),("Muted.TLabel","muted",9,"normal"),("Section.TLabel","text",12,"bold")):
            s.configure(name,background=c["card"] if name in ("Card.TLabel","Brand.TLabel") else c["bg"],foreground=c[fg],font=("Segoe UI",size,weight))
        s.configure("TButton",background=c["card"],foreground=c["text"],padding=(8,5),bordercolor=c["line"],relief="flat")
        s.map("TButton",background=[("disabled",c["disabled"]),("active",c["selected"])],foreground=[("disabled",c["disabled_text"])],bordercolor=[("focus",c["accent"])])
        s.configure("Accent.TButton",background=c["accent"],foreground=c["button"],bordercolor=c["accent"],font=("Segoe UI",10,"bold"))
        s.map("Accent.TButton",background=[("disabled",c["disabled"]),("active",c["active"])],foreground=[("disabled",c["disabled_text"]),("active",c["button"])])
        s.configure("Thumb.TButton",padding=3,anchor="center")
        s.configure("ThumbActive.TButton",background=c["selected"],foreground=c["text"],bordercolor=c["accent"],padding=3,anchor="center")
        for st in ("TCheckbutton","TRadiobutton"):
            s.configure(st,background=c["bg"],foreground=c["text"],indicatorbackground=c["card"])
            s.map(st,background=[("active",c["bg"])],foreground=[("disabled",c["disabled_text"])],indicatorbackground=[("selected",c["accent"]),("!selected",c["card"])])
        for st in ("TEntry","TCombobox","TSpinbox"):
            s.configure(st,fieldbackground=c["card"],background=c["raised"],foreground=c["text"],insertcolor=c["text"],arrowcolor=c["text"])
            s.map(st,fieldbackground=[("disabled",c["disabled"]),("readonly",c["card"])],foreground=[("disabled",c["disabled_text"]),("readonly",c["text"])])
        s.configure("Treeview",background=c["card"],fieldbackground=c["card"],foreground=c["text"],rowheight=scaled(self.ui_ratio,27))
        s.configure("Treeview.Heading",background=c["raised"],foreground=c["text"])
        s.map("Treeview",background=[("selected",c["selected"])],foreground=[("selected",c["text"])])
        s.configure("TNotebook",background=c["bg"]);s.configure("TNotebook.Tab",background=c["raised"],foreground=c["text"])
        s.map("TNotebook.Tab",background=[("selected",c["card"])])
        s.configure("TScrollbar",background=c["raised"],troughcolor=c["bg"],arrowcolor=c["text"])
        s.configure("Horizontal.TProgressbar",background=c["accent"],troughcolor=c["raised"],thickness=10)
        s.configure("Horizontal.TScale",background=c["bg"],troughcolor=c["raised"])
        for key in ("background","foreground","selectBackground","selectForeground"):
            self.option_add("*TCombobox*Listbox."+key,c[dict(background="card",foreground="text",selectBackground="selected",selectForeground="text")[key]])
        if hasattr(self,"list"):self.list.configure(bg=c["card"],fg=c["text"],selectbackground=c["selected"],selectforeground=c["text"],highlightbackground=c["line"])
        if hasattr(self,"settings_canvas"):self.settings_canvas.configure(bg=c["bg"])
        for panel in getattr(self,"panels",[]):panel.configure(bg=c["preview"])
        for label in getattr(self,"preview_headers",[]):label.configure(bg=c["raised"],fg=c["text"])
        if hasattr(self,"theme_choice"):self.theme_choice.set({"auto":"Sistema","light":"Chiaro","dark":"Scuro"}[value])
        if hasattr(self,"panels"):self.draw_previews()
        if persist:
            try:save_theme(value)
            except OSError as exc:self.status.set(str(exc))
    def check_system_theme(self):
        if self.theme=="auto" and windows_theme()!=self.appearance:self.apply_appearance("auto")
        self._theme_job=self.after(4000,self.check_system_theme)
    def build(self):
        head=ttk.Frame(self,style="Card.TFrame",padding=(13,9));head.pack(fill="x")
        if self.brand_image: ttk.Label(head,image=self.brand_image,style="Card.TLabel").pack(side="left",padx=(0,8))
        ttk.Label(head,text="PDFPulito Studio",style="Brand.TLabel").pack(side="left",padx=(0,14))
        ttk.Label(head,text="Studio documenti",style="Card.TLabel").pack(side="left")
        ttk.Label(head,text="v"+VERSION+" · Offline",style="Card.TLabel").pack(side="right",padx=(8,0))
        self.btn(head,"Lingua / Language",self.choose_language).pack(side="right",padx=4)
        self.btn(head,"Scala interfaccia…",self.choose_scale).pack(side="right",padx=4)
        self.theme_choice=tk.StringVar(value="Sistema")
        appearance=ttk.Combobox(head,textvariable=self.theme_choice,values=["Sistema","Chiaro","Scuro"],state="readonly",width=10)
        appearance.pack(side="right",padx=4)
        appearance.bind("<<ComboboxSelected>>",lambda e:self.apply_appearance({"Sistema":"auto","Chiaro":"light","Scuro":"dark"}[self.theme_choice.get()],True))
        toolstrip=ttk.Frame(self,padding=(11,6));toolstrip.pack(fill="x")
        actions=(("Aggiungi PDF",self.add),("Aggiungi cartella…",self.add_folder),("Centro documenti…",self.open_document_studio),("Archivio e sicurezza…",self.open_security_studio),("Stampa professionale…",self.open_print_studio),("Ottimizza PDF…",self.open_optimizer),("Organizza pagine…",self.open_organizer),("Salva sessione…",self.save_studio_session),("Apri sessione…",self.load_studio_session),("Cronologia…",self.show_history))
        cols=5 if self.winfo_screenwidth()/self.ui_ratio>=1200 else 4
        for i,(label,action) in enumerate(actions):
            self.btn(toolstrip,label,action).grid(row=i//cols,column=i%cols,sticky="ew",padx=(0,3),pady=2)
        for i in range(cols):toolstrip.columnconfigure(i,weight=1)
        body=ttk.Frame(self,padding=(10,5,10,5)); body.pack(fill="both",expand=True)
        docs=ttk.Frame(body,width=self.docs_width);docs.pack(side="left",fill="y",padx=(0,10));docs.pack_propagate(False)
        self.section(docs,"Documenti")
        self.list=tk.Listbox(docs,height=5,font=("Segoe UI",10),selectmode="browse",exportselection=False,relief="flat",highlightthickness=1)
        self.list.pack(fill="x");self.drop_hint=ttk.Label(docs,text="Aggiungi PDF (Ctrl+O)",style="Muted.TLabel",wraplength=self.docs_width-10);self.drop_hint.pack(anchor="w",pady=3);self.list.bind("<<ListboxSelect>>",self.selection)
        self.btn(docs,"Rimuovi",self.remove).pack(fill="x",pady=(4,0))
        ttk.Label(docs,textvariable=self.metrics,wraplength=self.docs_width-12).pack(anchor="w",pady=(4,0))
        self.btn(docs,"Seleziona pagine…",self.edit_plan).pack(fill="x",pady=(5,0))
        ttk.Label(docs,textvariable=self.plan_label,wraplength=self.docs_width-12).pack(anchor="w",pady=(3,0))
        undo=ttk.Frame(docs);undo.pack(fill="x",pady=5)
        self.btn(undo,"Annulla",self.undo_plan).pack(side="left",expand=True,fill="x")
        self.btn(undo,"Ripeti",self.redo_plan).pack(side="left",expand=True,fill="x")
        self.section(docs,"Pagine")
        self.thumb_panel=ttk.Frame(docs);self.thumb_panel.pack(fill="both",expand=True)
        self.thumb_grid=ttk.Frame(self.thumb_panel);self.thumb_grid.pack(fill="x")
        for n in range(2):self.thumb_grid.columnconfigure(n,weight=1,uniform="thumb")
        self.thumb_hint=ttk.Label(self.thumb_panel,text="Aggiungi un PDF per vedere le miniature.",style="Muted.TLabel",wraplength=self.docs_width-12)
        self.thumb_hint.pack(anchor="w",pady=(7,0))
        sidebar=ttk.Frame(body,width=self.tools_width); sidebar.pack(side="right",fill="y",padx=(10,0)); sidebar.pack_propagate(False)
        # Scrollable sidebar fits smaller screens.
        canvas=tk.Canvas(sidebar,background=self.colors["bg"],highlightthickness=0); self.settings_canvas=canvas; scroll=ttk.Scrollbar(sidebar,orient="vertical",command=canvas.yview)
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
        self.section(side,"Strumenti di pulizia")
        quick=ttk.Frame(side);quick.pack(fill="x",pady=(0,5))
        self.btn(quick,"Analizza qualità…",self.analyze_quality).pack(side="left",fill="x",expand=True,padx=(0,4))
        self.btn(quick,"Stima dimensione…",self.estimate_output).pack(side="left",fill="x",expand=True)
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
        for name,label in [("deskew","Raddrizza inclinazioni leggere"),("despeckle","Riduci piccoli disturbi"),("crop","Ritaglia margini (cambia formato)"),("blank","Rimuovi pagine quasi bianche"),("preserve_text","Conserva pagine con testo digitale"),("ocr","OCR integrato (testo ricercabile, offline)"),("ocr_enhance","Ottimizza riconoscimento OCR")]:
            check=ttk.Checkbutton(side,text=label,variable=self.vars[name]); check.pack(anchor="w",pady=2); self.controls.append(check)
        ttk.Label(side,text="Ottimizza il testo riconosciuto senza modificare l’immagine visibile.",wraplength=self.tools_width-20).pack(anchor="w",pady=(0,4))
        self.combo(side,"Lingua OCR","language",["ita","eng","ita+eng"])
        self.section(side,"Restauro avanzato")
        for key,label in [("border_crop","Ritaglia bordi scuri dello scanner"),("spot_remove","Riduci puntini scuri isolati")]:
            check=ttk.Checkbutton(side,text=label,variable=self.vars[key]); check.pack(anchor="w",pady=2); self.controls.append(check)
        row=ttk.Frame(side); row.pack(fill="x")
        ttk.Label(row,text="Correzione ombre e fondo irregolare").pack(side="left")
        ttk.Label(row,textvariable=self.vars["shadow"],width=4).pack(side="right")
        scale=ttk.Scale(side,from_=0,to=100,variable=self.vars["shadow"],command=lambda value:self.vars["shadow"].set(round(float(value))))
        scale.pack(fill="x",pady=(0,4)); self.controls.append(scale)
        ttk.Label(side,text="Controlla l’anteprima su fotografie, timbri e note tenui.",wraplength=self.tools_width-20).pack(anchor="w",pady=(2,4))
        self.section(side,"Formato di uscita")
        self.combo(side,"Dimensione pagine","paper_size",["Originale","A3","A4","A5"])
        self.combo(side,"Orientamento","format_orientation",["Verticale","Orizzontale","Auto"])
        self.combo(side,"Margine minimo (mm)","margin_mm",[0,3,5,10,15,20,25,30])
        ttk.Label(side,text="Il formato si applica a tutte le pagine conservate, anche digitali o non selezionate. Adatta senza deformare; margini bianchi.",wraplength=self.tools_width-20).pack(anchor="w",pady=(2,4))

        self.section(side,"Destinazione")
        ttk.Entry(side,textvariable=self.directory,state="readonly").pack(fill="x",pady=(0,3))
        self.btn(side,"Scegli cartella",self.folder).pack(fill="x")
        ttk.Label(side,text="Se vuota: cartella del documento originale.",wraplength=self.tools_width-20).pack(anchor="w",pady=4)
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
        ttk.Label(top,text="Anteprima comparativa",font=("Segoe UI",13,"bold")).pack(side="left")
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
            label=tk.Label(wrapper,text=name,font=("Segoe UI",11,"bold"),bg=self.colors["raised"],fg=self.colors["text"],anchor="w",padx=10,pady=7)
            label.grid(row=0,column=0,columnspan=2,sticky="ew"); self.preview_headers.append(label)
            panel=tk.Canvas(wrapper,bg=self.colors["preview"],highlightthickness=0,width=180,height=250)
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
        self.btn(actions,"Verifica aggiornamenti…",self.check_updates).pack(side="left",padx=4)

    def focus_panes(self,reverse=False):
        return cycle_focus(self,[self.list,self.page_entry,self.preview_button,self.start_button],reverse)
    def accept_drop(self,names):
        if self.busy or self.preview_busy:
            self.status.set("Attendi il completamento dell’operazione prima di trascinare file.");return
        paths=dropped_pdfs(names)
        if not paths:self.status.set("Trascina soltanto file PDF esistenti.");return
        self.add_paths(paths);self.status.set("PDF aggiunti alla coda.")
    def choose_scale(self):
        if self.busy or self.preview_busy:return
        value=simpledialog.askinteger("Scala interfaccia…","Scegli 100, 125, 150, 175 o 200 (%). Al riavvio, adattata allo spazio disponibile.",initialvalue=self.ui_scale,minvalue=100,maxvalue=200,parent=self)
        if value is None:return
        if value not in SCALES:messagebox.showerror("Scala interfaccia…","Scala non valida.",parent=self);return
        try:save_theme(self.theme,value);self.status.set("Scala salvata. Riavvia il programma per applicarla.")
        except OSError as e:messagebox.showerror("Scala interfaccia…",str(e),parent=self)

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
        ttk.Label(parent,text=text,style="Section.TLabel").pack(anchor="w",pady=(9,4))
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
            i=sel[0]; path=self.files.pop(i);self.plan_history.forget(path);self.plans.pop(path,None);self.list.delete(i)
            if self.files: self.list.selection_set(min(i,len(self.files)-1)); self.selection()
            else:
                self.total_label.config(text=" / —"); self.page_count=0; self.metrics.set("Nessun documento"); self.plan_label.set("Pagine: aggiungi un PDF."); self.update_rotation_label(); self.preview_images=None; self.draw_previews(); self.schedule_thumbnails()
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
            self.preview_images=None; self.draw_previews(); self.schedule_thumbnails()
        except Exception as e:
            self.page_count=0;self.total_label.config(text=" / —");self.metrics.set(f"{len(self.files)} file in coda · Selezione non leggibile");self.plan_label.set("Selezione non disponibile.");self.preview_images=None;self.draw_previews();self.update_rotation_label();self.preview_note.config(text=str(e));self.status.set(str(e))
            self.schedule_thumbnails()
    def schedule_thumbnails(self):
        if not hasattr(self,"thumb_grid"):return
        self._thumb_generation+=1
        self._thumb_pending=None
        if self._thumb_job:
            try:self.after_cancel(self._thumb_job)
            except tk.TclError:pass
        self._thumb_job=self.after(130,self.request_thumbnails)
    def request_thumbnails(self):
        self._thumb_job=None
        for w in self.thumb_grid.winfo_children():w.destroy()
        self._thumb_refs=[];self._thumb_request=None
        sel=self.list.curselection()
        try:current=self.page.get()
        except tk.TclError:current=1
        if not sel or not self.page_count:
            self.thumb_hint.configure(text="Aggiungi un PDF per vedere le miniature.");return
        path=self.files[sel[0]]
        pages=thumbnail_pages(self.page_count,current,limit=4 if self.winfo_height()/self.ui_ratio>=780 else 2)
        # A single worker and a single latest pending request bound resource use.
        request=(self._thumb_generation,path,pages)
        self._thumb_request=request
        self.show_thumbnails(pages,current,{})
        self.thumb_hint.configure(text="Caricamento miniature…")
        self._thumb_pending=request
        self.launch_thumbnails()
    def launch_thumbnails(self):
        if self._thumb_running or self._thumb_pending is None or self.busy or self.preview_busy:return
        job=self._thumb_pending;self._thumb_pending=None;self._thumb_running=True
        self.preview_busy=True;self.set_controls_enabled(False) # serialize all MuPDF access with preview/processing
        def worker():
            try:images=render_thumbnails(job[1],job[2])
            except Exception:images={}
            self.events.put(("studio_thumbnails",job,images))
        threading.Thread(target=worker,daemon=True).start()
    def show_thumbnails(self,pages,current,images):
        for w in self.thumb_grid.winfo_children():w.destroy()
        self._thumb_refs=[]
        for i,n in enumerate(pages):
            im=images.get(n)
            kw={}
            if im is not None:
                pic=ImageTk.PhotoImage(im);self._thumb_refs.append(pic);kw.update(image=pic,compound="top")
            button=ttk.Button(self.thumb_grid,text=str(n),style="ThumbActive.TButton" if n==current else "Thumb.TButton",command=lambda n=n:self.go_to_thumbnail(n),**kw)
            if self.busy or self.preview_busy:button.configure(state="disabled")
            button.grid(row=i//2,column=i%2,sticky="nsew",padx=2,pady=2)
    def go_to_thumbnail(self,n):
        if self.busy or self.preview_busy or not 1<=n<=self.page_count:return
        self.page.set(n);self.start_preview()
    def finish_thumbnails(self,job,images):
        self._thumb_running=False;self.preview_busy=False
        if self._thumb_request==job and job[0]==self._thumb_generation:
            try:current=self.page.get()
            except tk.TclError:current=1
            self.show_thumbnails(job[2],current,images)
            self.thumb_hint.configure(text="Miniature dell’originale." if images else "Miniature non disponibili.")
        self.set_controls_enabled(not self.busy)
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
            self.plan_history.record(path,plan,new);self.plans[path]=new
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
                self.plan_history.record(path,self.plans.get(path,PagePlan()),dialog.result);self.plans[path]=dialog.result; self.update_plan_label(path)
                self.preview_images=None; self.draw_previews()
                self.preview_note.config(text="Selezione aggiornata. Aggiorna l’anteprima.")
        except Exception as e: messagebox.showerror("Selezione pagine",str(e))
    def _apply_plan_history(self,change):
        if change is None:return
        path,plan=change
        if path not in self.plans:return
        self.plans[path]=plan
        sel=self.list.curselection()
        if sel and self.files[sel[0]]==path:self.update_plan_label(path);self.mark_preview_stale()
        self.status.set("Selezione pagine aggiornata.")
    def undo_plan(self):
        if not (self.busy or self.preview_busy):self._apply_plan_history(self.plan_history.undo())
    def redo_plan(self):
        if not (self.busy or self.preview_busy):self._apply_plan_history(self.plan_history.redo())
    def save_studio_session(self):
        if self.busy or self.preview_busy:return
        target=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Sessione PDFPulito","*.json")])
        if not target:return
        try:save_session(target,self.files,self.plans,self.get_settings(),self.directory.get(),self.page.get());self.status.set("Sessione salvata.")
        except Exception as e:messagebox.showerror("Sessione",str(e),parent=self)
    def load_studio_session(self):
        if self.busy or self.preview_busy:return
        path=filedialog.askopenfilename(parent=self,filetypes=[("Sessione PDFPulito","*.json")])
        if not path:return
        try:files,plans,settings,directory,page=load_session(path)
        except Exception as e:messagebox.showerror("Sessione",str(e),parent=self);return
        if self.files and not messagebox.askyesno("Sessione","Sostituire la coda e le impostazioni correnti? Gli originali non saranno modificati.",parent=self):return
        self.files=[];self.plans={};self.plan_history=PlanHistory();self.list.delete(0,"end")
        self.page_count=0;self.preview_images=None;self.metrics.set("Nessun documento");self.plan_label.set("Pagine: aggiungi un PDF.");self.draw_previews()
        for name,value in dataclasses.asdict(settings).items():self.vars[name].set(value)
        self.mode_label.set({"color":"Colore","gray":"Scala di grigi","bw":"Bianco e nero"}[settings.mode]);self.preset.set("Personalizzato");self.directory.set(directory)
        self.add_paths(files);self.plans.update(plans)
        if self.files:self.update_plan_label(self.files[0]);self.page.set(min(page,max(1,self.page_count)))
        self.schedule_thumbnails();self.status.set("Sessione aperta.")
    def _studio_task(self,kind):
        if self.busy or self.preview_busy or not self.list.curselection():return
        path=self.files[self.list.curselection()[0]]
        try:settings=self.get_settings();index=self.page.get()-1;plan=self.plans[path]
        except Exception as e:messagebox.showerror("PDFPulito",str(e));return
        if not 0<=index<self.page_count:return
        self.stop.clear();self.set_busy(True);self.status.set("Analisi in corso…")
        def worker():
            try:
                value=inspect_page(path,index,settings) if kind=="quality" else estimate_size(path,settings,plan,self.stop.is_set)
                self.events.put(("studio_result",kind,value,None))
            except Cancelled:self.events.put(("studio_result",kind,None,None))
            except Exception as e:self.events.put(("studio_result",kind,None,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def analyze_quality(self):self._studio_task("quality")
    def estimate_output(self):self._studio_task("estimate")
    def _show_studio_result(self,kind,value,error):
        self.set_busy(False)
        if error:messagebox.showerror("PDFPulito",error,parent=self);self.status.set("Operazione non completata.");return
        if value is None or self.stop.is_set():self.status.set("Analisi interrotta.");return
        self.status.set("Analisi completata.")
        if kind=="estimate":
            msg=tr("Stima indicativa basata su un campione di pagine; il risultato può variare.")+f"\n{value['samples']}/{value['total']} · {value['estimated_bytes']/1e6:.2f} MB"
            messagebox.showinfo("Stima dimensione",msg,parent=self);return
        msg=tr(value['label'])+f"\n{tr('Luminosità del fondo')}: {value['background']}/255\n{tr('Contrasto')}: {value['contrast']}/255\n{tr('Irregolarità del bordo')}: {value['uneven']}/255"
        if value['suggested']:
            msg+="\n\n"+tr("Applicare i filtri suggeriti? Controlla sempre l’anteprima; gli originali non saranno modificati.")
            if messagebox.askyesno("Analisi qualità",msg,parent=self):
                for key,val in value['suggested'].items():self.vars[key].set(val)
                self.preset.set("Personalizzato");self.start_preview()
        else:messagebox.showinfo("Analisi qualità",msg,parent=self)
    def check_updates(self):
        if self.busy or self.preview_busy:return
        if not messagebox.askyesno("Verifica aggiornamenti…","Contattare GitHub per verificare l’ultima release stabile? Nessun file verrà scaricato o installato.",parent=self):return
        from update_check import check_release
        self.stop.clear();self.set_busy(True);self.status.set("Verifica aggiornamenti…")
        def worker():
            try:self.events.put(("update_result",check_release("PDFPulito",VERSION),None))
            except Exception as e:self.events.put(("update_result",None,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def show_update_result(self,result,error):
        self.set_busy(False)
        if self.stop.is_set():self.status.set("Analisi interrotta.");return
        if error:messagebox.showerror("Verifica aggiornamenti…",error,parent=self);return
        info=tr("Nuova versione stabile disponibile." if result['newer'] else "Nessuna versione stabile più recente.")
        messagebox.showinfo("Verifica aggiornamenti…",info+"\n"+result['latest']+"\n"+result['url'],parent=self);self.status.set("Verifica completata.")

    def show_history(self):
        if self.busy or self.preview_busy:return
        entries=read_history(preference_path().with_name("studio_history.json"))
        w=tk.Toplevel(self);w.title("Cronologia elaborazioni");w.geometry("740x465")
        frame=ttk.Frame(w,padding=10);frame.pack(fill="both",expand=True)
        text=tk.Text(frame,wrap="word",bg=self.colors["card"],fg=self.colors["text"]);scroll=ttk.Scrollbar(frame,command=text.yview);text.configure(yscrollcommand=scroll.set);scroll.pack(side="right",fill="y");text.pack(fill="both",expand=True)
        for entry in reversed(entries):
            text.insert("end",entry['at']+"\n"+"\n".join(tr(str(v)) for v in entry['successes']+entry['errors'])+"\n\n")
        if not entries:text.insert("end",tr("Nessuna elaborazione registrata."))
        text.configure(state="disabled");w.bind("<Escape>",lambda e:w.destroy())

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
        for button in self.thumb_grid.winfo_children():button.configure(state="disabled" if yes else "normal")
        if enabled:self.launch_thumbnails()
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
                elif kind=="studio_thumbnails":
                    self.finish_thumbnails(e[1],e[2])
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
                elif kind=="update_result":
                    self.show_update_result(*e[1:])
                elif kind=="studio_result":
                    self._show_studio_result(*e[1:])
                elif kind=="folder_done":
                    self.set_busy(False);self.stop_button.config(text="Interrompi e salva avanzamento")
                    if e[2]:messagebox.showerror("Cartella",e[2],parent=self)
                    elif not self.stop.is_set():self.add_paths(e[1])
                    self.status.set("Ricerca interrotta." if self.stop.is_set() else f"{len(self.files)} PDF in coda.")
                    self.progress_label.set("0%")
                elif kind=="done":
                    self.set_busy(False)
                    _,ok,errors,stopped=e
                    try:update_history(preference_path().with_name("studio_history.json"),ok,errors,stopped)
                    except (OSError,ValueError):pass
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
                panel.create_text(w/2,h/2,text="Seleziona un PDF e aggiorna\nl’anteprima",fill=self.colors["muted"],font=("Segoe UI",11),justify="center")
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
        if hasattr(self,"file_drop"):self.file_drop.close()
        for attr in ("_poll_job","preview_resize_job","_thumb_job","_theme_job"):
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
