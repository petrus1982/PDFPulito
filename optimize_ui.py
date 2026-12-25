"""PDFPulito optimization workspace, serialized background processing."""
from dataclasses import fields,asdict
from pathlib import Path
import queue, threading
from ui_i18n import tk, studio_colors
from ui_i18n import ttk,filedialog,messagebox,RangeEntry
from version import VERSION
from i18n import tr
from PIL import Image,ImageTk
from optimize import Options,PRESETS,PAPER,discover,plan_batch,preview,run_batch
from profiles import load_profile,save_profile
from engine import Cancelled

def margins_from_selection(x0,y0,x1,y1,display_box,physical_size):
    """Convert drag in a fitted preview to physical margins in display order."""
    bx,by,bw,bh=display_box;w,h=physical_size
    if bw<=0 or bh<=0:raise ValueError("Anteprima non disponibile.")
    xs=sorted(max(0,min(1,(x-bx)/bw)) for x in (x0,x1))
    ys=sorted(max(0,min(1,(y-by)/bh)) for y in (y0,y1))
    if (xs[1]-xs[0])*w<5 or (ys[1]-ys[0])*h<5:raise ValueError("Seleziona un'area di almeno 5 × 5 mm.")
    # Round down so the drawn selection is never inadvertently tightened.
    import math
    return tuple(math.floor(max(0,v)*10+1e-8)/10 for v in (xs[0]*w,ys[0]*h,(1-xs[1])*w,(1-ys[1])*h))

class Optimizer(tk.Toplevel):
    def __init__(self,parent,paths=()):
        super().__init__(parent)
        self.colors=studio_colors(parent); self.configure(bg=self.colors["bg"])
        self.title("PDFPulito · Ottimizza PDF");self.geometry("1150x790");self.minsize(975,650)
        self.transient(parent);self.protocol("WM_DELETE_WINDOW",self.close)
        self.paths=[];self.controls=[];self.events=queue.Queue();self.abort=threading.Event()
        self.busy=False;self.closing=False;self.closed=False;self.thread=None
        self.images=None;self.photos=[];self.preview_box=None;self.physical_size=None;self.drag=None;self.drag_rect=None;self.preview_key=None
        self.directory=tk.StringVar();self.recursive=tk.BooleanVar(value=True);self.page=tk.StringVar(value="1")
        self.status=tk.StringVar(value="Aggiungi i PDF o una cartella.");self.note=tk.StringVar(value="Scegli un documento e aggiorna l’anteprima.")
        self.percent=tk.DoubleVar();self.preset=tk.StringVar(value="Compressione conservativa")
        self.vars={f.name:tk.StringVar(value=str(f.default)) for f in fields(Options)}
        self.build()
        self.applying=False
        for v in self.vars.values():v.trace_add("write",self.option_changed)
        self.page.trace_add("write",self.stale)
        self.add_paths(paths)
        self.wait_visibility();self.grab_set();self._poll_job=self.after(75,self.poll)
    def btn(self,parent,text,command,side=None,accent=False):
        b=ttk.Button(parent,text=text,command=command,style="Accent.TButton" if accent else "TButton")
        if side:b.pack(side=side,padx=(0,5),pady=2)
        else:b.pack(fill="x",pady=2)
        self.controls.append(b);return b
    def entry(self,parent,label,key,values=None,width=13):
        row=ttk.Frame(parent);row.pack(fill="x",pady=2)
        ttk.Label(row,text=label).pack(side="left")
        if values is None:e=(RangeEntry if key=="pages" else ttk.Entry)(row,textvariable=self.vars[key],width=width)
        else:e=ttk.Combobox(row,textvariable=self.vars[key],values=values,state="readonly",width=width)
        e.pack(side="right",fill="x");self.controls.append(e);return e
    def section(self,parent,text):
        ttk.Label(parent,text=text,font=("Segoe UI",12,"bold")).pack(anchor="w",pady=(9,3))
    def build(self):
        head=tk.Frame(self,bg=self.colors["card"]);head.pack(fill="x")
        tk.Label(head,text="Ottimizza PDF",bg=self.colors["card"],fg=self.colors["text"],font=("Segoe UI",22,"bold")).pack(side="left",padx=18,pady=11)
        tk.Label(head,text=f"PDFPulito {VERSION} · Offline",bg=self.colors["card"],fg=self.colors["muted"],font=("Segoe UI",10)).pack(side="right",padx=18)
        main=ttk.Frame(self,padding=10);main.pack(fill="both",expand=True)
        sidebar=ttk.Frame(main,width=360);sidebar.pack(side="left",fill="y",padx=(0,10));sidebar.pack_propagate(False)
        sc=ttk.Scrollbar(sidebar,orient="vertical");sc.pack(side="right",fill="y")
        c=tk.Canvas(sidebar,background=self.colors["bg"],highlightthickness=0,yscrollcommand=sc.set);c.pack(side="left",fill="both",expand=True);sc.config(command=c.yview)
        side=ttk.Frame(c,padding=(3,0,8,0));win=c.create_window(0,0,anchor="nw",window=side)
        side.bind("<Configure>",lambda e:c.configure(scrollregion=c.bbox("all")));c.bind("<Configure>",lambda e:c.itemconfigure(win,width=e.width))
        self.section(side,"Profili")
        preset=ttk.Combobox(side,textvariable=self.preset,state="readonly",values=(*PRESETS,"Personalizzato"));preset.pack(fill="x",pady=3);self.controls.append(preset)
        preset.bind("<<ComboboxSelected>>",self.apply_preset)
        row=ttk.Frame(side);row.pack(fill="x")
        self.btn(row,"Salva profilo…",self.save_profile,"left");self.btn(row,"Carica profilo…",self.load_profile,"left")
        self.section(side,"Compressione")
        self.entry(side,"Modalità","compression",("Nessuna","Senza perdita","Immagini JPEG"),17)
        self.entry(side,"Qualità JPEG (40–95)","quality")
        self.entry(side,"Dpi massimi indicativi","dpi")
        ttk.Label(side,text="Senza perdita: comprime gli oggetti. JPEG: ricomprime immagini, mantiene testo e vettori.",wraplength=310).pack(anchor="w")
        self.section(side,"Ritaglio pagine")
        self.entry(side,"Modalità","crop",("Nessuno","Automatico","Manuale"))
        self.entry(side,"Bordo di sicurezza (mm)","padding_mm")
        self.entry(side,"Sinistra (mm)","left_mm")
        self.entry(side,"Alto (mm)","top_mm")
        self.entry(side,"Destra (mm)","right_mm")
        self.entry(side,"Basso (mm)","bottom_mm")
        ttk.Label(side,text="Per il manuale inserisci i margini da togliere o trascina un rettangolo sull’originale. Il ritaglio non cancella i dati nascosti.",wraplength=310).pack(anchor="w")
        self.section(side,"Uniforma formato")
        self.entry(side,"Formato","paper",("Originale",*PAPER,"Personalizzato"),16)
        self.entry(side,"Larghezza (mm)","width_mm")
        self.entry(side,"Altezza (mm)","height_mm")
        self.entry(side,"Orientamento","orientation",("Auto","Verticale","Orizzontale"))
        self.entry(side,"Margine bianco (mm)","margin_mm")
        ttk.Label(side,text="Adattamento proporzionale; dimensioni personalizzate 10–2000 mm.",wraplength=310).pack(anchor="w")
        self.entry(side,"Pagine (es. 1,3-5)","pages",width=16)
        ttk.Label(side,text="Intervallo di ritaglio e formato per ogni PDF; la compressione agisce sul documento intero.",wraplength=310).pack(anchor="w")
        def wheel(e):
            c.yview_scroll((-1 if getattr(e,"num",0)==4 or getattr(e,"delta",0)>0 else 1)*3,"units");return "break"
        def bind(w):
            if not isinstance(w,ttk.Combobox):
                for event in ("<MouseWheel>","<Button-4>","<Button-5>"):w.bind(event,wheel,add="+")
            for child in w.winfo_children():bind(child)
        bind(side)
        right=ttk.Frame(main);right.pack(side="left",fill="both",expand=True)
        queuebar=ttk.Frame(right);queuebar.pack(fill="x")
        self.btn(queuebar,"Aggiungi PDF",self.add,"left");self.btn(queuebar,"Aggiungi cartella…",self.add_folder,"left")
        self.btn(queuebar,"Rimuovi",self.remove,"left")
        recursive=ttk.Checkbutton(queuebar,text="Sottocartelle",variable=self.recursive);recursive.pack(side="left",padx=5);self.controls.append(recursive)
        qframe=ttk.Frame(right);qframe.pack(fill="x",pady=4)
        self.list=tk.Listbox(qframe,height=4,selectmode="extended",exportselection=False,bg=self.colors["card"],fg=self.colors["text"],selectbackground=self.colors["selected"],selectforeground=self.colors["text"])
        sb=ttk.Scrollbar(qframe,orient="vertical",command=self.list.yview);self.list.config(yscrollcommand=sb.set)
        self.list.pack(side="left",fill="both",expand=True);sb.pack(side="right",fill="y")
        self.list.bind("<<ListboxSelect>>",self.selection)
        out=ttk.Frame(right);out.pack(fill="x")
        self.btn(out,"Destinazione…",self.choose_directory,"left")
        ttk.Entry(out,textvariable=self.directory,state="readonly").pack(side="left",fill="x",expand=True)
        bar=ttk.Frame(right);bar.pack(fill="x",pady=(5,2))
        ttk.Label(bar,text="Pagina").pack(side="left");e=ttk.Entry(bar,textvariable=self.page,width=7);e.pack(side="left",padx=5);self.controls.append(e)
        e.bind("<Return>",lambda e:self.start_preview())
        self.btn(bar,"‹",lambda:self.step(-1),"left");self.btn(bar,"›",lambda:self.step(1),"left")
        self.btn(bar,"Aggiorna anteprima",self.start_preview,"left")
        ttk.Label(right,textvariable=self.note,wraplength=740).pack(anchor="w",pady=(0,4))
        panes=ttk.Frame(right);panes.pack(fill="both",expand=True);panes.columnconfigure(0,weight=1,uniform="view");panes.columnconfigure(1,weight=1,uniform="view");panes.rowconfigure(1,weight=1)
        self.canvases=[]
        for i,label in enumerate(("Originale · area mantenuta","Dopo ritaglio e formato")):
            ttk.Label(panes,text=label,font=("Segoe UI",10,"bold")).grid(row=0,column=i,sticky="ew",padx=3)
            panel=tk.Canvas(panes,bg=self.colors["preview"],highlightthickness=0,width=220,height=170);panel.grid(row=1,column=i,sticky="nsew",padx=3,pady=3)
            panel.bind("<Configure>",lambda e:self.draw());self.canvases.append(panel)
        self.canvases[0].bind("<Button-1>",self.drag_start);self.canvases[0].bind("<B1-Motion>",self.drag_move);self.canvases[0].bind("<ButtonRelease-1>",self.drag_end)
        ttk.Label(right,text="Anteprima geometrica: non stima la qualità JPEG finale. Verifica prima di ritagliare.",wraplength=740).pack(anchor="w")
        self.log=tk.Text(right,height=4,wrap="word",state="disabled",font=("Segoe UI",9),bg=self.colors["card"],fg=self.colors["text"],selectbackground=self.colors["selected"],selectforeground=self.colors["text"]);self.log.pack(fill="x",pady=(4,0))
        footer=ttk.Frame(self,padding=(13,5,13,10));footer.pack(fill="x")
        ttk.Label(footer,textvariable=self.status,wraplength=1050).pack(anchor="w")
        ttk.Progressbar(footer,maximum=100,variable=self.percent).pack(fill="x",pady=4)
        buttons=ttk.Frame(footer);buttons.pack(fill="x")
        self.btn(buttons,"Avvia ottimizzazione",self.start,"right",True)
        self.cancel_button=ttk.Button(buttons,text="Interrompi",state="disabled",command=self.abort.set);self.cancel_button.pack(side="right",padx=5)
        self.btn(buttons,"Chiudi",self.close,"left")
    def options(self,*,for_preview=False):
        data={}
        for f in fields(Options):
            v=self.vars[f.name].get().strip()
            if isinstance(f.default,int):v=int(v)
            elif isinstance(f.default,float):v=float(v.replace(",","."))
            data[f.name]=v
        o=Options(**data);o.validate(for_preview=for_preview);return o
    def set_options(self,o):
        self.applying=True
        try:
            for k,v in asdict(o).items():self.vars[k].set(str(v))
        finally:self.applying=False
    def option_changed(self,*args):
        if not self.applying:self.preset.set("Personalizzato")
        self.stale()
    def apply_preset(self,event=None):
        if self.preset.get() in PRESETS:self.set_options(PRESETS[self.preset.get()])
    def save_profile(self):
        try:
            o=self.options();path=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Profilo PDFPulito","*.json")])
            if path:save_profile(path,o,"ottimizzazione");self.status.set("Profilo salvato.")
        except Exception as e:messagebox.showerror("Profilo",str(e),parent=self)
    def load_profile(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[("Profilo PDFPulito","*.json")])
        if path:
            try:self.set_options(load_profile(path,Options,"ottimizzazione"));self.preset.set("Personalizzato");self.status.set("Profilo caricato.")
            except Exception as e:messagebox.showerror("Profilo",str(e),parent=self)
    def stale(self,*args):
        self.preview_key=None
        if self.images:self.note.set("Impostazioni cambiate. Aggiorna l’anteprima prima di ritagliare.")
    def add_paths(self,paths):
        for p in paths:
            p=Path(p).resolve()
            if p not in self.paths and p.is_file():
                self.paths.append(p);self.list.insert("end",str(p))
        if self.paths and not self.list.curselection():self.list.selection_set(0)
        self.status.set(f"{len(self.paths)} PDF in coda.")
    def add(self):self.add_paths(filedialog.askopenfilenames(parent=self,filetypes=[("PDF","*.pdf")]))
    def add_folder(self):
        path=filedialog.askdirectory(parent=self)
        if path:
            recursive=self.recursive.get()
            self.task("folder",lambda:discover(path,recursive,self.abort.is_set),"Ricerca PDF nella cartella…")
    def remove(self):
        for i in reversed(self.list.curselection()):self.paths.pop(i);self.list.delete(i)
        if self.paths:self.list.selection_set(0)
        self.selection();self.status.set(f"{len(self.paths)} PDF in coda.")
    def selection(self,event=None):
        self.page.set("1");self.images=None;self.preview_key=None;self.draw();self.note.set("Aggiorna l’anteprima del PDF selezionato.")
    def choose_directory(self):
        path=filedialog.askdirectory(parent=self)
        if path:self.directory.set(path)
    def chosen_path(self):
        sel=self.list.curselection()
        if not sel:raise ValueError("Seleziona un PDF nella coda.")
        return self.paths[sel[0]]
    def step(self,delta):
        if self.busy:return
        try:self.page.set(str(max(1,int(self.page.get())+delta)));self.start_preview()
        except ValueError:pass
    def start_preview(self):
        if self.busy:return
        try:
            path=self.chosen_path();o=self.options(for_preview=True);idx=int(self.page.get())-1
            key=(path,idx,o)
            self.task("preview",lambda:(key,preview(path,idx,o)),"Calcolo anteprima…")
        except Exception as e:messagebox.showerror("Anteprima",str(e),parent=self)
    def draw(self):
        self.photos=[];self.preview_box=None
        for i,panel in enumerate(self.canvases):
            panel.delete("all")
            if not self.images:continue
            img=self.images[i];w=max(1,panel.winfo_width()-12);h=max(1,panel.winfo_height()-12)
            image=img.copy();image.thumbnail((w,h),Image.Resampling.LANCZOS)
            x=(panel.winfo_width()-image.width)/2;y=(panel.winfo_height()-image.height)/2
            photo=ImageTk.PhotoImage(image);self.photos.append(photo);panel.create_image(x,y,image=photo,anchor="nw")
            if i==0:self.preview_box=(x,y,image.width,image.height)
    def drag_start(self,e):
        if self.busy or not self.preview_box or not self.preview_key:return
        self.drag=(e.x,e.y);self.drag_rect=self.canvases[0].create_rectangle(e.x,e.y,e.x,e.y,outline="#e17013",width=2)
    def drag_move(self,e):
        if self.drag is not None and self.drag_rect is not None:self.canvases[0].coords(self.drag_rect,*self.drag,e.x,e.y)
    def drag_end(self,e):
        if self.drag is None:return
        start=self.drag;self.drag=None
        self.canvases[0].delete(self.drag_rect);self.drag_rect=None
        if abs(e.x-start[0])<4 or abs(e.y-start[1])<4:return
        try:
            margins=margins_from_selection(*start,e.x,e.y,self.preview_box,self.physical_size)
            if not any(margins):raise ValueError("Hai selezionato l’intera pagina.")
            self.vars["crop"].set("Manuale")
            for k,v in zip(("left_mm","top_mm","right_mm","bottom_mm"),margins):self.vars[k].set(str(v))
            self.preset.set("Personalizzato");self.start_preview()
        except Exception as ex:messagebox.showerror("Ritaglio",str(ex),parent=self)
    def set_busy(self,yes):
        self.busy=yes
        for c in self.controls:
            c.configure(state="disabled" if yes else "readonly" if isinstance(c,ttk.Combobox) else "normal")
        self.list.config(state="disabled" if yes else "normal")
        self.cancel_button.config(state="normal" if yes else "disabled")
    def task(self,kind,func,status):
        if self.busy:return
        self.abort.clear();self.set_busy(True);self.status.set(status);self.percent.set(0)
        def worker():
            try:self.events.put(("done",kind,func()))
            except Cancelled:self.events.put(("cancelled",kind,None))
            except Exception as e:self.events.put(("error",kind,str(e)))
        self.thread=threading.Thread(target=worker,daemon=True);self.thread.start()
    def log_line(self,line):
        self.log.config(state="normal");self.log.insert("end",tr(line)+"\n");self.log.see("end");self.log.config(state="disabled")
    def start(self):
        if self.busy:return
        try:
            o=self.options()
            if not self.directory.get():raise ValueError("Scegli la cartella di destinazione.")
            jobs=plan_batch(self.paths,self.directory.get())
            warning=f"Ottimizzare {len(jobs)} PDF? Gli originali e i risultati esistenti non vengono sovrascritti.\n"
            if o.crop!="Nessuno":warning+="\nIl ritaglio potrebbe nascondere contenuti chiari o vicino ai bordi. Controlla prima l’anteprima."
            if o.paper!="Originale":warning+="\nIl cambio formato ricrea la struttura: link e segnalibri non sono conservati, annotazioni e campi delle pagine formattate vengono appiattiti."
            if o.compression=="Immagini JPEG":warning+="\nJPEG riduce la qualità delle immagini. Il testo digitale resta ricercabile."
            warning+="\n\n"+ "\n".join(f"{p.name} → {q.name}" for p,q in jobs[:5])
            if len(jobs)>5:warning+=f"\n… e altri {len(jobs)-5} file."
            if not messagebox.askyesno("Conferma ottimizzazione",warning,parent=self):return
            self.log.config(state="normal");self.log.delete("1.0","end");self.log.config(state="disabled")
            self.task("batch",lambda:run_batch(jobs,o,lambda n,total,msg:self.events.put(("progress",n,total,msg)),self.abort.is_set,lambda kind,r:self.events.put(("result",kind,r))),"Ottimizzazione in corso…")
        except Exception as e:messagebox.showerror("Ottimizza PDF",str(e),parent=self)
    def poll(self):
        if self.closed:return
        try:
            while True:
                e=self.events.get_nowait();kind=e[0]
                if kind=="progress":
                    self.percent.set(max(self.percent.get(),100*e[1]/max(1,e[2])));self.status.set(e[3]);continue
                if kind=="result":
                    r=e[2]
                    if e[1]=="ok":
                        pct=100*(1-r["output_bytes"]/r["input_bytes"])
                        self.log_line(f"OK · {Path(r['output']).name} · {r['input_bytes']/1e6:.2f} → {r['output_bytes']/1e6:.2f} MB ({pct:+.1f}% riduzione) · {r['cropped']} ritagliate, {r['formatted']} formattate")
                    else:self.log_line(f"ERRORE · {Path(r['source']).name}: {r['error']}")
                    continue
                self.set_busy(False)
                if self.closing:self.finish_close();return
                if kind=="error":self.status.set("Operazione non riuscita.");messagebox.showerror("PDFPulito",e[2],parent=self)
                elif kind=="cancelled":self.status.set("Interrotto.")
                elif e[1]=="folder":self.add_paths(e[2])
                elif e[1]=="preview":
                    key,(before,after,size,note)=e[2];self.preview_key=key;self.images=(before,after);self.physical_size=size;self.note.set(note);self.draw();self.status.set("Anteprima pronta.")
                elif e[1]=="batch":
                    r=e[2];self.status.set(f"{'Interrotto' if r['cancelled'] else 'Completato'} · {len(r['results'])} file salvati, {len(r['errors'])} errori.")
                    if not r["cancelled"]:self.percent.set(100)
                    messagebox.showinfo("Risultati",self.status.get()+"\nDettagli nel resoconto della finestra.",parent=self)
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
            if messagebox.askyesno("Interrompi","Attendere l’interruzione dell’operazione in corso? I PDF già completati resteranno salvati.",parent=self):
                self.closing=True;self.abort.set();self.status.set("Attendo il completamento della fase corrente…")
        else:self.finish_close()
    def finish_close(self):
        self.closed=True
        try:self.grab_release()
        except tk.TclError:pass
        self.destroy()
