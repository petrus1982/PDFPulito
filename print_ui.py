"""Desktop professional-print workspace with exact-output sheet preview."""
from dataclasses import fields,asdict
from pathlib import Path
import queue,threading
from ui_i18n import tk, studio_colors
from ui_i18n import ttk,filedialog,messagebox,RangeEntry
from version import VERSION
from i18n import tr
from PIL import Image,ImageTk
from engine import Cancelled
from print_layout import PrintOptions,PRESETS,MODES,DUPLEX,POSITION,COLORS,PAPER,build_plan,preview,export
from profiles import load_profile,save_profile

def read_options(values):
    data={}
    for f in fields(PrintOptions):
        v=values[f.name].get()
        if type(f.default) is bool:v=bool(v)
        elif type(f.default) is int:v=int(v.strip())
        elif type(f.default) is float:v=float(v.strip().replace(",","."))
        else:v=v.strip()
        data[f.name]=v
    o=PrintOptions(**data);o.validate();return o

class PrintStudio(tk.Toplevel):
    def __init__(self,parent,paths=()):
        super().__init__(parent)
        self.colors=studio_colors(parent); self.configure(bg=self.colors["bg"])
        self.title("PDFPulito · Stampa professionale")
        self.geometry("1180x790");self.minsize(1000,680);self.transient(parent)
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.paths=[];self.controls=[];self.abort=threading.Event();self.events=queue.Queue()
        self.busy=False;self.closing=False;self.closed=False;self.applying=False
        self.image=None;self.photo=None;self.preview_info=None
        self.preset=tk.StringVar(value="4 pagine su A4");self.logo=tk.StringVar()
        self.status=tk.StringVar(value="Aggiungi i PDF da preparare per la stampa.");self.note=tk.StringVar(value="Aggiorna l’anteprima per vedere la facciata effettiva.")
        self.face=tk.StringVar(value="1");self.percent=tk.DoubleVar(value=0)
        self.vars={f.name:(tk.BooleanVar(value=f.default) if type(f.default) is bool else tk.StringVar(value=str(f.default))) for f in fields(PrintOptions)}
        self.build()
        for v in self.vars.values():v.trace_add("write",self.changed)
        self.face.trace_add("write",self.stale);self.logo.trace_add("write",self.stale)
        self.add_paths(paths)
        self.wait_visibility();self.grab_set();self._poll_job=self.after(75,self.poll)
    def btn(self,parent,text,command,side=None,accent=False):
        b=ttk.Button(parent,text=text,command=command,style="Accent.TButton" if accent else "TButton")
        if side:b.pack(side=side,padx=(0,4),pady=2)
        else:b.pack(fill="x",pady=2)
        self.controls.append(b);return b
    def label(self,parent,text):
        ttk.Label(parent,text=text,font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(7,2))
    def field(self,parent,label,key,values=None,width=18):
        row=ttk.Frame(parent);row.pack(fill="x",pady=2)
        ttk.Label(row,text=label).pack(side="left")
        if values is None:e=(RangeEntry if key=="pages" else ttk.Entry)(row,textvariable=self.vars[key],width=width)
        else:e=ttk.Combobox(row,textvariable=self.vars[key],values=values,state="readonly",width=width)
        e.pack(side="right");self.controls.append(e);return e
    def check(self,parent,label,key):
        c=ttk.Checkbutton(parent,text=label,variable=self.vars[key]);c.pack(anchor="w",pady=3);self.controls.append(c)
    def hint(self,parent,msg):ttk.Label(parent,text=msg,wraplength=390).pack(anchor="w",pady=(4,4))
    def build(self):
        head=tk.Frame(self,bg=self.colors["card"]);head.pack(fill="x")
        tk.Label(head,text="Stampa professionale",bg=self.colors["card"],fg=self.colors["text"],font=("Segoe UI",22,"bold")).pack(side="left",padx=18,pady=11)
        tk.Label(head,text=f"PDFPulito {VERSION} · Offline",bg=self.colors["card"],fg=self.colors["muted"],font=("Segoe UI",10)).pack(side="right",padx=18)
        body=ttk.Frame(self,padding=10);body.pack(fill="both",expand=True)
        left=ttk.Frame(body,width=426);left.pack(side="left",fill="y",padx=(0,12));left.pack_propagate(False)
        preset=ttk.Combobox(left,textvariable=self.preset,state="readonly",values=(*PRESETS,"Personalizzato"));preset.pack(fill="x",pady=(0,4));preset.bind("<<ComboboxSelected>>",self.apply_preset);self.controls.append(preset)
        bar=ttk.Frame(left);bar.pack(fill="x")
        self.btn(bar,"Salva profilo…",self.save_profile,"left");self.btn(bar,"Carica profilo…",self.load_profile,"left")
        tabs=ttk.Notebook(left);tabs.pack(fill="both",expand=True,pady=(4,0));self.tabs=tabs
        def tab(title):
            outer=ttk.Frame(tabs);tabs.add(outer,text=title)
            sc=ttk.Scrollbar(outer,orient="vertical");sc.pack(side="right",fill="y")
            canvas=tk.Canvas(outer,bg=self.colors["bg"],highlightthickness=0,yscrollcommand=sc.set);canvas.pack(side="left",fill="both",expand=True);sc.config(command=canvas.yview)
            page=ttk.Frame(canvas,padding=(7,5,7,5));win=canvas.create_window(0,0,anchor="nw",window=page)
            page.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")));canvas.bind("<Configure>",lambda e:canvas.itemconfigure(win,width=e.width))
            def wheel(e):canvas.yview_scroll((-1 if getattr(e,"num",0)==4 or getattr(e,"delta",0)>0 else 1)*3,"units");return "break"
            def bind(w):
                if not isinstance(w,ttk.Combobox):
                    for event in ("<MouseWheel>","<Button-4>","<Button-5>"):w.bind(event,wheel,add="+")
                for child in w.winfo_children():bind(child)
            return page,lambda:bind(page)
        page,bind=tab("Foglio")
        self.label(page,"Impaginazione")
        mode=self.field(page,"Modalità","mode",MODES,23);mode.bind("<<ComboboxSelected>>",self.mode_changed)
        self.field(page,"Formato carta","paper",(*PAPER,"Personalizzato"),18)
        self.field(page,"Larghezza carta (mm)","width_mm")
        self.field(page,"Altezza carta (mm)","height_mm")
        self.field(page,"Orientamento","orientation",("Verticale","Orizzontale"))
        self.field(page,"Righe","rows");self.field(page,"Colonne","cols")
        self.field(page,"Margine esterno (mm)","margin_mm");self.field(page,"Distanza tra celle (mm)","gap_mm")
        self.field(page,"Rilegatura (mm)","binding_mm")
        self.field(page,"Ribaltamento fronte-retro","duplex",DUPLEX)
        self.field(page,"Esporta facciate","sides",("Tutte","Solo fronti","Solo retri"))
        self.field(page,"Fogli per fascicolo (0=tutti)","signature_sheets")
        self.hint(page,"Libretto: foglio orizzontale, 1×2, lato corto. Le pagine bianche per completare il fascicolo sono aggiunte automaticamente.")
        self.hint(page,"Stampa il PDF risultante al 100% (dimensioni effettive), senza riordinamento o 'libretto' del driver.")
        bind()
        page,bind=tab("Elementi")
        self.label(page,"Pagine e misure")
        self.field(page,"Pagine (ordine globale)","pages",width=21)
        self.field(page,"Copie per elemento/coppia","copies")
        self.field(page,"Ridimensionamento","sizing",("Adatta al riquadro","Dimensione reale","Formato personalizzato"),23)
        self.field(page,"Larghezza elemento (mm)","item_width_mm")
        self.field(page,"Altezza elemento (mm)","item_height_mm")
        self.check(page,"Ruota automaticamente per adattare", "auto_rotate")
        self.label(page,"Riferimenti di taglio")
        self.check(page,"Segni esterni al formato di taglio","marks")
        self.field(page,"Lunghezza segni (mm)","mark_mm")
        self.hint(page,"Formato personalizzato: adatta senza deformare all’esatta misura di taglio. Dimensione reale: 100%, rifiuta i formati che non entrano.")
        self.hint(page,"Fronte-retro abbinato: accoppia le pagine 1–2, 3–4, … e dispone i retri secondo il lato di ribaltamento. Taglio in pile: ordina per taglio a stack, anche fronte-retro.")
        self.hint(page,"Intervalli: tutte, oppure 1,3-5. Le coppie vengono create DOPO la selezione delle pagine; verifica l’ordine.")
        bind()
        page,bind=tab("Aggiunte")
        self.label(page,"Numerazione")
        self.field(page,"Ambito","number",("Nessuna","Pagina logica","Facciata"))
        self.field(page,"Numero iniziale","number_start")
        self.field(page,"Prefisso","number_prefix")
        self.field(page,"Posizione","number_position",POSITION)
        self.field(page,"Dimensione (pt)","number_size")
        self.label(page,"Filigrana testuale")
        self.field(page,"Testo","watermark",width=24)
        self.field(page,"Dimensione (pt)","watermark_size");self.field(page,"Angolo (°)","watermark_angle")
        self.field(page,"Opacità (0,05–1)","watermark_opacity")
        self.field(page,"Colore","watermark_color",tuple(COLORS))
        self.label(page,"Timbro e logo")
        self.field(page,"Testo timbro","stamp",width=24);self.field(page,"Posizione timbro","stamp_position",POSITION)
        self.field(page,"Dimensione timbro (pt)","stamp_size");self.field(page,"Colore","stamp_color",tuple(COLORS))
        logo_bar=ttk.Frame(page);logo_bar.pack(fill="x")
        self.btn(logo_bar,"Scegli logo…",self.choose_logo,"left");self.btn(logo_bar,"Rimuovi logo",lambda:self.logo.set(""),"left")
        ttk.Label(page,textvariable=self.logo,wraplength=380).pack(anchor="w")
        self.field(page,"Posizione logo","logo_position",POSITION);self.field(page,"Dimensione logo (%)","logo_percent")
        self.hint(page,"Filigrana, timbro e logo sono sovrapposti agli elementi non vuoti. Controlla eventuali sovrapposizioni e la leggibilità nell’anteprima.")
        bind()
        right=ttk.Frame(body);right.pack(side="left",fill="both",expand=True)
        actions=ttk.Frame(right);actions.pack(fill="x")
        self.btn(actions,"Aggiungi PDF",self.add,"left");self.btn(actions,"Rimuovi",self.remove,"left")
        self.btn(actions,"↑",lambda:self.move(-1),"left");self.btn(actions,"↓",lambda:self.move(1),"left")
        ttk.Label(actions,text="Ordine dei documenti").pack(side="right")
        qframe=ttk.Frame(right);qframe.pack(fill="x",pady=4)
        self.list=tk.Listbox(qframe,height=4,selectmode="browse",exportselection=False,bg=self.colors["card"],fg=self.colors["text"],selectbackground=self.colors["selected"],selectforeground=self.colors["text"],font=("Segoe UI",9))
        sc=ttk.Scrollbar(qframe,orient="vertical",command=self.list.yview);self.list.config(yscrollcommand=sc.set)
        self.list.pack(side="left",fill="both",expand=True);sc.pack(side="right",fill="y")
        top=ttk.Frame(right);top.pack(fill="x",pady=(2,2))
        ttk.Label(top,text="Facciata").pack(side="left");e=ttk.Entry(top,textvariable=self.face,width=7);e.pack(side="left",padx=5);self.controls.append(e)
        e.bind("<Return>",lambda e:self.start_preview())
        self.btn(top,"‹",lambda:self.step(-1),"left");self.btn(top,"›",lambda:self.step(1),"left")
        self.btn(top,"Aggiorna anteprima",self.start_preview,"left")
        self.canvas=tk.Canvas(right,bg=self.colors["preview"],highlightthickness=0,width=450,height=360);self.canvas.pack(fill="both",expand=True,pady=4)
        self.canvas.bind("<Configure>",lambda e:self.draw())
        ttk.Label(right,textvariable=self.note,wraplength=700).pack(anchor="w",pady=(2,0))
        footer=ttk.Frame(self,padding=(13,5,13,10));footer.pack(fill="x")
        ttk.Label(footer,textvariable=self.status,wraplength=1100).pack(anchor="w")
        ttk.Progressbar(footer,maximum=100,variable=self.percent).pack(fill="x",pady=4)
        buttons=ttk.Frame(footer);buttons.pack(fill="x")
        self.btn(buttons,"Esporta PDF per la stampa…",self.start_export,"right",True)
        self.cancel_button=ttk.Button(buttons,text="Interrompi",state="disabled",command=self.abort.set);self.cancel_button.pack(side="right",padx=5)
        self.btn(buttons,"Chiudi",self.close,"left")
    def options(self):return read_options(self.vars)
    def set_options(self,o):
        self.applying=True
        try:
            for k,v in asdict(o).items():self.vars[k].set(v if type(v) is bool else str(v))
        finally:self.applying=False
    def apply_preset(self,event=None):
        value=self.preset.get()
        if value in PRESETS:self.set_options(PRESETS[value]);self.face.set("1")
    def mode_changed(self,event=None):
        mode=self.vars["mode"].get()
        if mode=="Libretto":
            for k,v in (("rows",1),("cols",2),("orientation","Orizzontale"),("duplex","Lato corto"),("copies",1),("sizing","Adatta al riquadro"),("auto_rotate",False)):self.vars[k].set(v)
        elif mode=="Ripetizione":
            self.vars["duplex"].set("Solo fronte");self.vars["sides"].set("Tutte")
        elif mode=="Fronte-retro abbinato" and self.vars["duplex"].get()=="Solo fronte":self.vars["duplex"].set("Lato lungo")
        elif mode=="Sequenziale":self.vars["copies"].set("1")
    def changed(self,*args):
        if not self.applying:self.preset.set("Personalizzato")
        self.stale()
    def stale(self,*args):
        self.preview_info=None
        if self.image:self.note.set("Impostazioni cambiate. Aggiorna l’anteprima.")
    def save_profile(self):
        try:
            o=self.options();p=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Profilo PDFPulito","*.json")])
            if p:save_profile(p,o,"stampa");self.status.set("Profilo salvato (logo escluso).")
        except Exception as e:messagebox.showerror("Profilo",str(e),parent=self)
    def load_profile(self):
        p=filedialog.askopenfilename(parent=self,filetypes=[("Profilo PDFPulito","*.json")])
        if p:
            try:self.set_options(load_profile(p,PrintOptions,"stampa"));self.preset.set("Personalizzato");self.face.set("1");self.status.set("Profilo caricato.")
            except Exception as e:messagebox.showerror("Profilo",str(e),parent=self)
    def choose_logo(self):
        p=filedialog.askopenfilename(parent=self,filetypes=[("Immagine PNG o JPEG","*.png *.jpg *.jpeg"),("Tutti i file","*.*")])
        if p:self.logo.set(p)
    def refresh_paths(self,select=None):
        self.list.delete(0,"end")
        for p in self.paths:self.list.insert("end",str(p))
        if self.paths:self.list.selection_set(min(select if select is not None else 0,len(self.paths)-1))
        self.face.set("1");self.stale()
        self.status.set(f"{len(self.paths)} PDF in coda.")
    def add_paths(self,paths):
        for p in paths:
            p=Path(p).resolve()
            if p.is_file():self.paths.append(p)
        self.refresh_paths()
    def add(self):
        self.add_paths(filedialog.askopenfilenames(parent=self,filetypes=[("PDF","*.pdf")]))
    def remove(self):
        sel=self.list.curselection()
        if sel:self.paths.pop(sel[0]);self.refresh_paths(sel[0])
    def move(self,delta):
        sel=self.list.curselection()
        if not sel:return
        i=sel[0];j=i+delta
        if 0<=j<len(self.paths):self.paths[i],self.paths[j]=self.paths[j],self.paths[i];self.refresh_paths(j)
    def step(self,delta):
        if self.busy:return
        try:
            n=max(1,int(self.face.get())+delta)
            if self.preview_info:n=min(n,self.preview_info["output_faces"])
            self.face.set(str(n));self.start_preview()
        except ValueError:pass
    def draw(self):
        if not hasattr(self,"canvas"):return
        self.canvas.delete("all");self.photo=None
        if self.image is None:return
        img=self.image.copy();img.thumbnail((max(1,self.canvas.winfo_width()-14),max(1,self.canvas.winfo_height()-14)),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(img);self.canvas.create_image(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2,image=self.photo)
    def start_preview(self):
        if self.busy:return
        try:
            o=self.options();paths=tuple(self.paths);idx=int(self.face.get())-1;logo=self.logo.get() or None
            self.task("preview",lambda:preview(paths,o,idx,logo,self.abort.is_set),"Calcolo impaginazione…")
        except Exception as e:messagebox.showerror("Anteprima",str(e),parent=self)
    def start_export(self):
        if self.busy:return
        try:
            o=self.options();paths=tuple(self.paths);logo=self.logo.get() or None
            if not paths:raise ValueError("Aggiungi almeno un PDF.")
            path=filedialog.asksaveasfilename(parent=self,defaultextension=".pdf",initialfile="stampa.pdf",filetypes=[("PDF","*.pdf")])
            if not path:return
            warning="Creare un nuovo PDF per la stampa? I documenti originali non vengono modificati. I link, segnalibri, moduli interattivi e firme digitali non sono trasferiti; le annotazioni visibili vengono appiattite.\n\nStampa al 100%, disattiva adattamento e imposizione del driver. Verifica l'allineamento con una prova fisica."
            if not messagebox.askyesno("Conferma esportazione",warning,parent=self):return
            def work():
                plan=build_plan(paths,o,self.abort.is_set)
                return export(plan,path,logo,lambda n,total,msg:self.events.put(("progress",n,total,msg)),self.abort.is_set)
            self.task("export",work,"Preparazione PDF…")
        except Exception as e:messagebox.showerror("Stampa",str(e),parent=self)
    def set_busy(self,yes):
        self.busy=yes
        for c in self.controls:c.configure(state="disabled" if yes else "readonly" if isinstance(c,ttk.Combobox) else "normal")
        self.list.config(state="disabled" if yes else "normal")
        self.cancel_button.config(state="normal" if yes else "disabled")
    def task(self,kind,func,status):
        if self.busy:return
        self.abort.clear();self.set_busy(True);self.percent.set(0);self.status.set(status)
        def worker():
            try:self.events.put(("done",kind,func()))
            except Cancelled:self.events.put(("cancelled",kind,None))
            except Exception as e:self.events.put(("error",kind,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        if self.closed:return
        try:
            while True:
                e=self.events.get_nowait();kind=e[0]
                if kind=="progress":
                    self.percent.set(max(self.percent.get(),min(99,100*e[1]/max(1,e[2]))));self.status.set(e[3]);continue
                self.set_busy(False)
                if self.closing:self.finish_close();return
                if kind=="error":self.status.set("Operazione non riuscita.");messagebox.showerror("PDFPulito",e[2],parent=self)
                elif kind=="cancelled":self.status.set("Operazione annullata.")
                elif e[1]=="preview":
                    self.image,info=e[2];self.preview_info=info;self.draw()
                    slots=", ".join("—" if j is None else str(j) for j in info["slots"])
                    self.note.set(f"Facciata {info['index']}/{info['output_faces']} · Foglio {info['sheet']}/{info['sheets']} · {'Retro' if info['back'] else 'Fronte'} · {info['width_mm']:.1f}×{info['height_mm']:.1f} mm\nPagine logiche: {slots}")
                    self.status.set(f"{info['source_pages']} pagine selezionate · {info['sheets']} fogli · {info['blank_slots']} celle bianche"+(" · Firme non trasferite" if info["signed_sources"] else ""))
                else:
                    info=e[2];self.percent.set(100);self.status.set(f"Salvato · {info['output_faces']} facciate · {info['bytes']/1e6:.2f} MB")
                    messagebox.showinfo("PDF pronto",self.status.get()+"\n"+info["destination"]+"\nStampa al 100% e verifica il lato di ribaltamento.",parent=self)
        except queue.Empty:pass
        if not self.closed:self._poll_job=self.after(75,self.poll)
    def destroy(self):
        for attr in ("_poll_job",):
            job=getattr(self,attr,None)
            if job:
                try:self.after_cancel(job)
                except tk.TclError:pass
                setattr(self,attr,None)
        super().destroy()
    def close(self):
        if self.busy:
            if messagebox.askyesno("Interrompi","Annullare e attendere la fine della fase in corso?",parent=self):
                self.closing=True;self.abort.set();self.status.set("Attendo l’interruzione…")
        else:self.finish_close()
    def finish_close(self):
        self.closed=True
        try:self.grab_release()
        except tk.TclError:pass
        self.destroy()
