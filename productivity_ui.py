"""Desktop document center. Tk operations remain on the main thread."""
import json,queue,threading,time
from ui_i18n import tk, studio_colors
from pathlib import Path
from ui_i18n import ttk,filedialog,messagebox
from version import VERSION
from i18n import tr
from PIL import ImageTk
from engine import Settings,Cancelled
from profiles import load_profile
from productivity import (input_paths,search_documents,extract_batch,inventory,save_report,
    document_info,save_document,split_bookmarks,Workflow,workflow_batch,META_KEYS,validate_toc)
from archive_security import opened,image_for_page

def parse_outline(text,total):
    rows=[]
    for line in text.splitlines():
        if not line.strip():continue
        parts=line.split("|",2)
        if len(parts)!=3:raise ValueError("Ogni riga deve essere: livello | pagina | titolo.")
        try:level,page=int(parts[0]),int(parts[1])
        except ValueError:raise ValueError("Livello e pagina devono essere numeri interi.") from None
        rows.append([level,parts[2].strip(),page])
    return validate_toc(rows,total)

def format_outline(toc):
    return "\n".join(f"{l} | {p} | {str(t).replace(chr(10),' ').replace(chr(13),' ')}" for l,t,p in toc)

def summary_report(result):
    if "results" in result:
        return f"{len(result['results'])}/{result['total']} documenti completati; {len(result['errors'])} errori"+(" · interrotto" if result.get("cancelled") else "")
    if "matching_pages" in result:
        return f"{result['matches']} occorrenze · {result['matching_pages']} pagine · {result['scanned_files']}/{result['files']} file · {len(result['errors'])} errori"+(" · risultati parziali" if result.get("cancelled") or result.get("truncated") else "")
    if "rows" in result:
        return f"{len(result['rows'])}/{result['total']} PDF · {len(result['duplicate_groups'])} gruppi SHA-256 identici"+(" · interrotto" if result.get("cancelled") else "")
    return f"Operazione completata · {result.get('pages',0)} pagine"

class DocumentStudio(tk.Toplevel):
    def __init__(self,parent,paths=()):
        super().__init__(parent)
        self.colors=studio_colors(parent); self.configure(bg=self.colors["bg"])
        self.title("PDFPulito · Centro documenti");self.geometry("1190x790");self.minsize(900,650)
        self.transient(parent);self.protocol("WM_DELETE_WINDOW",self.close)
        self.paths=list(dict.fromkeys(Path(p) for p in paths));self.controls=[]
        self.events=queue.Queue();self.abort=threading.Event();self.busy=False;self.closing=False
        self.search_result=None;self.inventory_result=None;self.batch_result=None;self.loaded=None
        self.clean_settings=Settings();self.vars={}
        head=tk.Frame(self,bg=self.colors["card"]);head.pack(fill="x")
        tk.Label(head,text="Centro documenti",font=("Segoe UI",22,"bold"),bg=self.colors["card"],fg=self.colors["text"]).pack(side="left",padx=18,pady=13)
        tk.Label(head,text=f"PDFPulito {VERSION} · Offline",font=("Segoe UI",10),bg=self.colors["card"],fg=self.colors["muted"]).pack(side="right",padx=18)
        bottom=ttk.Frame(self,padding=10);bottom.pack(side="bottom",fill="x")
        self.status=tk.StringVar(value="Aggiungi i PDF o una cartella.");self.percent=tk.DoubleVar(value=0)
        ttk.Label(bottom,textvariable=self.status,wraplength=790).pack(anchor="w",fill="x")
        ttk.Progressbar(bottom,variable=self.percent,maximum=100).pack(side="left",fill="x",expand=True,pady=5)
        self.cancel_button=ttk.Button(bottom,text="Annulla operazione",command=self.abort.set,state="disabled");self.cancel_button.pack(side="right",padx=6)
        body=ttk.Frame(self,padding=10);body.pack(fill="both",expand=True)
        sidebar=ttk.Frame(body,width=265);sidebar.pack(side="left",fill="y",padx=(0,12));sidebar.pack_propagate(False)
        ttk.Label(sidebar,text="Documenti",font=("Segoe UI",13,"bold")).pack(anchor="w")
        self.button(sidebar,"Aggiungi PDF…",self.add_files)
        self.button(sidebar,"Aggiungi cartella…",self.add_folder)
        self.check(sidebar,"Includi sottocartelle","recursive",False)
        self.files=tk.Listbox(sidebar,selectmode="extended",exportselection=False,font=("Segoe UI",10),bg=self.colors["card"],fg=self.colors["text"],selectbackground=self.colors["selected"],selectforeground=self.colors["text"]);self.files.pack(fill="both",expand=True);self.controls.append(self.files)
        self.count=tk.StringVar();ttk.Label(sidebar,textvariable=self.count).pack(anchor="w",pady=4)
        self.button(sidebar,"Rimuovi selezionati",self.remove)
        self.button(sidebar,"Svuota elenco",self.clear)
        self.note(sidebar,"Ricerca, inventario e coda usano tutti i PDF elencati. Per metadati e segnalibri selezionane uno.",242)
        self.tabs=ttk.Notebook(body);self.tabs.pack(fill="both",expand=True)
        self.build_search();self.build_inventory();self.build_catalog();self.build_workflow()
        self.refresh();self.wait_visibility();self.grab_set();self._poll_job=self.after(75,self.poll)
    def value(self,k,default="",boolean=False):
        self.vars[k]=tk.BooleanVar(value=default) if boolean else tk.StringVar(value=default);return self.vars[k]
    def get(self,k):return self.vars[k].get()
    def button(self,parent,text,fn,side=None):
        b=ttk.Button(parent,text=text,command=lambda:self.call(fn))
        if side:b.pack(side=side,padx=(0,5),pady=3)
        else:b.pack(fill="x",pady=3)
        self.controls.append(b);return b
    def check(self,parent,label,k,default):
        b=ttk.Checkbutton(parent,text=label,variable=self.value(k,default,True));b.pack(anchor="w",pady=3);self.controls.append(b);return b
    def entry(self,parent,label,k,default="",choices=None):
        row=ttk.Frame(parent);row.pack(fill="x",pady=3);ttk.Label(row,text=label,width=25).pack(side="left")
        var=self.value(k,default)
        widget=ttk.Combobox(row,textvariable=var,values=choices,state="readonly",width=14) if choices else ttk.Entry(row,textvariable=var)
        widget.pack(side="left",fill="x",expand=True);self.controls.append(widget);return widget
    def note(self,parent,text,width=730):
        ttk.Label(parent,text=text,wraplength=width,justify="left").pack(anchor="w",pady=(4,6))
    def tab(self,title):
        f=ttk.Frame(self.tabs,padding=10);self.tabs.add(f,text=title);return f
    def scroll_tab(self,title):
        outer=self.tab(title);scroll=ttk.Scrollbar(outer,orient="vertical");scroll.pack(side="right",fill="y")
        canvas=tk.Canvas(outer,bg=self.colors["bg"],highlightthickness=0,yscrollcommand=scroll.set);canvas.pack(side="left",fill="both",expand=True);scroll.configure(command=canvas.yview)
        inside=ttk.Frame(canvas,padding=(4,4,10,4));win=canvas.create_window(0,0,anchor="nw",window=inside)
        inside.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")));canvas.bind("<Configure>",lambda e:canvas.itemconfigure(win,width=e.width))
        return inside
    def tree(self,parent,cols,widths):
        frame=ttk.Frame(parent);frame.pack(fill="both",expand=True,pady=4)
        tr=ttk.Treeview(frame,columns=tuple(cols),show="headings",selectmode="browse",height=7)
        for col,w in zip(cols,widths):tr.heading(col,text=col);tr.column(col,width=w,minwidth=60,stretch=True)
        s=ttk.Scrollbar(frame,orient="vertical",command=tr.yview);tr.configure(yscrollcommand=s.set)
        tr.pack(side="left",fill="both",expand=True);s.pack(side="right",fill="y");return tr
    def text_area(self,parent,height=5,editable=False):
        t=tk.Text(parent,height=height,wrap="word",font=("Segoe UI",10),bg=self.colors["card"],fg=self.colors["text"],selectbackground=self.colors["selected"],selectforeground=self.colors["text"],relief="solid",bd=1)
        t.pack(fill="both",expand=False,pady=4);t.configure(state="normal" if editable else "disabled")
        if editable:self.controls.append(t)
        return t
    def set_text(self,widget,value,editable=False):
        widget.configure(state="normal");widget.delete("1.0","end");widget.insert("1.0",value);widget.configure(state="normal" if editable else "disabled")
    def call(self,fn):
        if self.busy:return
        try:fn()
        except Exception as e:self.error(e)
    def error(self,e):
        self.status.set("Operazione non completata.");messagebox.showerror("PDFPulito",str(e),parent=self)
    def run(self,work,on_done):
        if self.busy:return
        self.busy=True;self.abort.clear();self.percent.set(0);self.status.set("Elaborazione…")
        self.states=[]
        for w in self.controls:
            state=str(w.cget("state"));self.states.append((w,state));w.configure(state="disabled")
        self.cancel_button.configure(state="normal");self.on_done=on_done
        def worker():
            last=0.0
            def progress(n,t,m):
                nonlocal last
                now=time.monotonic()
                if now-last>=.08 or n>=t:self.events.put(("progress",(n,t,m)));last=now
            try:self.events.put(("done",work(progress,self.abort.is_set)))
            except Cancelled:self.events.put(("cancelled",None))
            except Exception as exc:self.events.put(("error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="progress":
                    n,t,m=value;self.percent.set(max(0,min(100,100*n/max(t,1))));self.status.set(m);continue
                self.busy=False
                for w,state in self.states:w.configure(state=state)
                self.cancel_button.configure(state="disabled")
                if self.closing:self.destroy();return
                if kind=="done":
                    self.percent.set(100)
                    try:self.on_done(value)
                    except Exception as exc:self.error(exc)
                elif kind=="cancelled":self.status.set("Annullato: nessuna nuova copia incompleta pubblicata.")
                else:self.error(value)
        except queue.Empty:pass
        self._poll_job=self.after(75,self.poll)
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
            if messagebox.askyesno("Interrompere?","Annullare il lavoro? I documenti già completati restano disponibili.",parent=self):
                self.closing=True;self.abort.set();self.status.set("Annullamento in corso…")
        else:self.destroy()
    def refresh(self):
        self.files.delete(0,"end")
        for p in self.paths:self.files.insert("end",p.name)
        if self.paths:self.files.selection_set(0)
        self.count.set(f"{len(self.paths)} PDF")
    def add_files(self):
        paths=filedialog.askopenfilenames(parent=self,filetypes=[("PDF","*.pdf")])
        if paths:self.merge_paths(input_paths(paths))
    def add_folder(self):
        folder=filedialog.askdirectory(parent=self)
        if folder:
            recursive=self.get("recursive")
            self.run(lambda p,c:input_paths([folder],recursive,c),self.merge_paths)
    def merge_paths(self,paths):
        self.paths=list(dict.fromkeys([*self.paths,*paths]));self.refresh();self.status.set(f"{len(self.paths)} PDF disponibili.")
    def remove(self):
        indices=set(self.files.curselection())
        self.paths=[p for i,p in enumerate(self.paths) if i not in indices];self.refresh()
    def clear(self):self.paths=[];self.refresh()
    def all_paths(self):
        if not self.paths:raise ValueError("Aggiungi almeno un PDF.")
        return tuple(self.paths)
    def selected_path(self):
        sel=self.files.curselection()
        if len(sel)!=1:raise ValueError("Seleziona un solo PDF dall’elenco.")
        return self.paths[sel[0]]
    def output_folder(self):
        return filedialog.askdirectory(parent=self)
    def result_file(self,report,include_snippets=False):
        if report is None:raise ValueError("Esegui prima l'operazione.")
        target=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Report JSON","*.json"),("Tabella CSV","*.csv")])
        if target:
            self.run(lambda p,c:save_report(report,target,include_snippets=include_snippets,cancel=c),lambda path:self.status.set(f"Rapporto salvato: {path.name}"))
    def build_search(self):
        f=self.tab("Ricerca e testo")
        self.entry(f,"Parola o frase","query")
        self.check(f,"Distingui maiuscole e minuscole","case",False)
        line=ttk.Frame(f);line.pack(fill="x");self.check(line,"OCR solo se manca il testo","search_ocr",False)
        self.entry(f,"Lingua OCR","search_lang","ita+eng",choices=("ita","eng","ita+eng"))
        self.entry(f,"Risoluzione OCR (DPI)","search_dpi","200",choices=("150","200","300","400"))
        bar=ttk.Frame(f);bar.pack(fill="x");self.button(bar,"Cerca in tutti i PDF",self.search,"left");self.button(bar,"Estrai testo in TXT…",self.extract,"left")
        self.search_tree=self.tree(f,("Documento","Pagina","Occorrenze","Origine"),(260,80,100,100));self.search_tree.bind("<<TreeviewSelect>>",self.show_snippet)
        self.search_detail=self.text_area(f,4)
        b=ttk.Frame(f);b.pack(fill="x");self.button(b,"Anteprima pagina",self.preview_hit,"left");self.button(b,"Esporta risultati…",self.export_search,"left")
        self.check(f,"Includi estratti testuali nel rapporto (dati potenzialmente sensibili)","snippets",False)
        self.note(f,"Ricerca letterale (non regex), normalizza gli spazi. L’OCR legge solo pagine prive di testo estraibile; non riconosce automaticamente il testo nelle immagini di pagine miste. I TXT e gli estratti possono contenere dati personali.")
    def search_options(self):
        return dict(ocr=self.get("search_ocr"),dpi=int(self.get("search_dpi")),language=self.get("search_lang"))
    def search(self):
        paths=self.all_paths();query=self.get("query");opts=self.search_options();case=self.get("case")
        self.search_result=None;self.search_tree.delete(*self.search_tree.get_children());self.set_text(self.search_detail,"")
        self.run(lambda p,c:search_documents(paths,query,case_sensitive=case,**opts,progress=p,cancel=c),self.show_search)
    def show_search(self,r):
        self.search_result=r
        for i,row in enumerate(r["rows"]):self.search_tree.insert("","end",iid=str(i),values=(Path(row["file"]).name,row["page"],row["matches"],tr(row["source"])))
        self.status.set(summary_report(r))
        if r["errors"]:self.set_text(self.search_detail,tr("File non elaborati:\n")+"\n".join(f"{Path(x['file']).name}: {tr(x['error'])}" for x in r["errors"][:20]))
        if r["truncated"]:self.status.set(self.status.get()+" · prime 10.000 pagine in elenco")
    def selected_hit(self):
        if self.search_result is None or not self.search_tree.selection():raise ValueError("Seleziona un risultato della ricerca.")
        return self.search_result["rows"][int(self.search_tree.selection()[0])]
    def show_snippet(self,event=None):
        if self.busy or not self.search_tree.selection() or self.search_result is None:return
        row=self.selected_hit();self.set_text(self.search_detail,tr(f"{row['file']} · pagina {row['page']}\n\n{row['snippet']}"))
    def preview_hit(self):
        row=self.selected_hit();path=row["file"];n=row["page"]
        def work(p,c):
            with opened(path,owner=True) as d:
                if not 1<=n<=len(d):raise ValueError("La pagina non esiste più.")
                im,_=image_for_page(d[n-1],100,2_000_000);im.thumbnail((840,700));return im
        def done(im):
            window=tk.Toplevel(self);window.title(f"{Path(path).name} · pagina {n} (file attuale)");window.transient(self)
            photo=ImageTk.PhotoImage(im);widget=ttk.Label(window,image=photo);widget.image=photo;widget.pack(padx=10,pady=10)
            ttk.Button(window,text="Chiudi",command=window.destroy).pack(pady=5)
            self.status.set("Anteprima disponibile.")
        self.run(work,done)
    def export_search(self):self.result_file(self.search_result,self.get("snippets"))
    def extract(self):
        paths=self.all_paths();opts=self.search_options();folder=self.output_folder()
        if folder and messagebox.askyesno("Estrazione testo","I nuovi file TXT conterranno il testo dei PDF. Salvarli nella cartella scelta?",parent=self):
            self.run(lambda p,c:extract_batch(paths,folder,**opts,progress=p,cancel=c),self.show_batch)
    def build_inventory(self):
        f=self.tab("Inventario")
        self.note(f,"Inventario in sola lettura: formato, pagine con testo, pagine con immagini senza testo, orientamento, allegati e segnalibri. La presenza di un campo firma non verifica la firma.")
        self.check(f,"Calcola SHA-256 e trova duplicati esatti","hashes",True)
        self.check(f,"Includi metadati descrittivi (opzionale)","audit_meta",False)
        bar=ttk.Frame(f);bar.pack(fill="x");self.button(bar,"Analizza tutti i PDF",self.audit,"left");self.button(bar,"Esporta inventario…",lambda:self.result_file(self.inventory_result),"left")
        self.audit_tree=self.tree(f,("Documento","Stato","Pagine","Con testo","Immagini"),(240,110,80,85,90));self.audit_tree.bind("<<TreeviewSelect>>",self.show_audit_detail)
        self.audit_detail=self.text_area(f,9)
        self.note(f,"I duplicati sono identificati solo se hanno lo stesso SHA-256. Nessun file viene eliminato. I risultati 'immagini senza testo' sono indizi di scansione, non verifiche OCR.")
    def audit(self):
        paths=self.all_paths();h=self.get("hashes");m=self.get("audit_meta")
        self.inventory_result=None;self.audit_tree.delete(*self.audit_tree.get_children());self.set_text(self.audit_detail,"")
        self.run(lambda p,c:inventory(paths,sha256=h,include_metadata=m,progress=p,cancel=c),self.show_audit)
    def show_audit(self,result):
        self.inventory_result=result
        for i,r in enumerate(result["rows"]):self.audit_tree.insert("","end",iid=str(i),values=(Path(r["file"]).name,tr(r["status"]),r.get("pages","—"),r.get("text_pages","—"),r.get("image_only_pages","—")))
        self.status.set(summary_report(result))
        if result["duplicate_groups"]:self.set_text(self.audit_detail,tr("Duplicati esatti:\n")+"\n\n".join("\n".join(g) for g in result["duplicate_groups"][:10]))
    def show_audit_detail(self,event=None):
        if self.busy or not self.audit_tree.selection() or self.inventory_result is None:return
        r=self.inventory_result["rows"][int(self.audit_tree.selection()[0])]
        labels={"file":"File","bytes":"Byte","status":"Stato","pages":"Pagine","formats":"Formati","portrait":"Verticali","landscape":"Orizzontali","square":"Quadrate","text_pages":"Con testo","image_only_pages":"Immagini senza testo","no_text_other_pages":"Altre senza testo","bookmarks":"Segnalibri","attachments":"Allegati","signature_fields":"Campi firma","xmp":"XMP","encrypted":"Cifrato","repaired":"Riparato in apertura","sha256":"SHA-256","metadata":"Metadati","error":"Errore"}
        text="\n".join(f"{tr(labels.get(k,k))}: {json.dumps(v,ensure_ascii=False) if isinstance(v,dict) else tr(v) if k in ('status','error') else v}" for k,v in r.items())
        groups=[g for g in self.inventory_result["duplicate_groups"] if r["file"] in g]
        if groups:text+=tr("\n\nDuplicati esatti:\n")+"\n".join(groups[0])
        self.set_text(self.audit_detail,text)
    def build_catalog(self):
        f=self.scroll_tab("Metadati e segnalibri")
        self.loaded_label=tk.StringVar(value="Seleziona un PDF e premi Carica.");ttk.Label(f,textvariable=self.loaded_label,wraplength=730).pack(anchor="w")
        self.button(f,"Carica il PDF selezionato",self.load_document)
        for k,label in (("title","Titolo"),("author","Autore"),("subject","Oggetto"),("keywords","Parole chiave")):self.entry(f,label,"meta_"+k)
        self.check(f,"Applica i quattro campi descrittivi","apply_meta",True)
        self.check(f,"Svuota tutti i campi Info e rimuovi XMP (non è anonimizzazione)","clear_meta",False)
        self.check(f,"Rimuovi XMP separato","remove_xmp",False)
        ttk.Label(f,text="Segnalibri (una riga: livello | pagina | titolo)").pack(anchor="w",pady=(5,0))
        self.outline=self.text_area(f,7,editable=True)
        self.check(f,"Sostituisci segnalibri con questo elenco (destinazioni interne)","apply_toc",False)
        bar=ttk.Frame(f);bar.pack(fill="x");self.button(bar,"Salva nuova copia…",self.write_document,"left")
        self.entry(f,"Livello per divisione","split_level","1",choices=tuple(map(str,range(1,9))))
        self.button(f,"Dividi per segnalibri originali…",self.split_document)
        self.note(f,"La sostituzione dei segnalibri ricrea i collegamenti interni per pagina, senza stili e destinazioni esterne originali. La divisione crea parti separate senza link, segnalibri e metadati globali. I PDF protetti, firmati o dichiarati PDF/A non vengono modificati dal salvataggio metadati.")
    def load_document(self):
        path=self.selected_path();self.run(lambda p,c:document_info(path),self.show_document)
    def show_document(self,r):
        self.loaded=r;self.loaded_label.set(f"{r['source'].path.name} · {r['pages']} pagine · {len(r['toc'])} segnalibri · XMP {'sì' if r['has_xmp'] else 'no'}"+(" · campi firma presenti" if r["signed"] else ""))
        for k in ("title","author","subject","keywords"):self.vars["meta_"+k].set(r["metadata"][k])
        self.set_text(self.outline,format_outline(r["toc"]),True)
        self.vars["apply_meta"].set(True);self.vars["apply_toc"].set(False);self.vars["clear_meta"].set(False);self.vars["remove_xmp"].set(False)
        self.status.set("Documento caricato.")
    def loaded_source(self):
        if self.loaded is None:raise ValueError("Carica prima il PDF selezionato.")
        return self.loaded["source"]
    def write_document(self):
        src=self.loaded_source();clear=self.get("clear_meta");meta=None
        if clear:meta={k:"" for k in META_KEYS}
        elif self.get("apply_meta"):meta={k:self.get("meta_"+k) for k in ("title","author","subject","keywords")}
        toc=parse_outline(self.outline.get("1.0","end-1c"),src.pages) if self.get("apply_toc") else None
        if toc is not None and not messagebox.askyesno("Sostituzione segnalibri","I segnalibri originali verranno sostituiti dalle destinazioni interne dell'elenco; stili e link esterni non saranno mantenuti. Procedere?",parent=self):return
        target=filedialog.asksaveasfilename(parent=self,defaultextension=".pdf",initialfile=src.path.stem+"_documento.pdf",filetypes=[("PDF","*.pdf")])
        remove=clear or self.get("remove_xmp")
        if target:self.run(lambda p,c:save_document(src,target,metadata=meta,toc=toc,remove_xmp=remove,progress=p,cancel=c),self.show_single)
    def split_document(self):
        src=self.loaded_source();level=int(self.get("split_level"));folder=self.output_folder()
        if folder and messagebox.askyesno("Divisione per segnalibri","Dividere alle pagine dei segnalibri originali di questo livello? Ogni parte sarà una nuova copia senza segnalibri, collegamenti o metadati globali.",parent=self):
            self.run(lambda p,c:split_bookmarks(src,folder,level,progress=p,cancel=c),self.show_single)
    def show_single(self,r):
        self.status.set(summary_report(r));messagebox.showinfo("Completato",json.dumps(r,ensure_ascii=False,indent=2),parent=self)
    def build_workflow(self):
        f=self.scroll_tab("Coda di lavoro")
        self.note(f,"Applica le fasi selezionate in quest'ordine a ciascun PDF. Ogni documento ha una sola uscita finale; i risultati già completati rimangono in caso di annullamento.")
        self.check(f,"1. Pulizia e restauro","wf_clean",False)
        self.profile_label=tk.StringVar(value="Profilo pulizia: standard (conserva testo digitale)")
        ttk.Label(f,textvariable=self.profile_label,wraplength=700).pack(anchor="w")
        bar=ttk.Frame(f);bar.pack(fill="x");self.button(bar,"Carica profilo pulizia JSON…",self.choose_profile,"left");self.button(bar,"Profilo standard",self.reset_profile,"left")
        self.check(f,"2. Compressione senza perdita","wf_opt",True)
        self.check(f,"3. PDF/A-2b con validazione veraPDF","wf_archive",False)
        self.entry(f,"DPI archivio","wf_dpi","300",choices=("72","150","200","300","400","600"))
        self.check(f,"OCR ricercabile nell'archivio PDF/A","wf_ocr",False)
        self.entry(f,"Lingua OCR archivio","wf_lang","ita+eng",choices=("ita","eng","ita+eng"))
        self.note(f,"Pulizia e PDF/A possono ricostruire pagine e perdere l'interattività o metadati; PDF/A rasterizza le pagine. La sola compressione senza perdita mantiene la struttura. I PDF protetti o firmati non vengono elaborati qui.")
        b=ttk.Frame(f);b.pack(fill="x");self.button(b,"Avvia coda…",self.workflow,"left");self.button(b,"Esporta rapporto ultimo batch…",lambda:self.result_file(self.batch_result),"left")
        self.batch_detail=self.text_area(f,8)
    def choose_profile(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[("Profilo JSON","*.json")])
        if path:
            s=load_profile(path,Settings,"pulizia");self.clean_settings=s;self.profile_label.set("Profilo pulizia: "+Path(path).name)
    def reset_profile(self):
        self.clean_settings=Settings();self.profile_label.set("Profilo pulizia: standard (conserva testo digitale)")
    def workflow(self):
        paths=self.all_paths();w=Workflow(self.get("wf_clean"),self.get("wf_opt"),self.get("wf_archive"),int(self.get("wf_dpi")),self.get("wf_ocr"),self.get("wf_lang"));w.validate()
        s=self.clean_settings;folder=self.output_folder()
        if folder and messagebox.askyesno("Avvia coda",f"Elaborare {len(paths)} PDF? Verrà salvata una nuova copia per ogni file completato.",parent=self):
            self.run(lambda p,c:workflow_batch(paths,folder,w,s,progress=p,cancel=c),self.show_batch)
    def show_batch(self,r):
        self.batch_result=r;self.status.set(summary_report(r))
        rows=[f"OK: {Path(x['source']).name} → {Path(x['output']).name}" for x in r["results"]]
        rows.extend(tr(f"ERRORE: {Path(x['source']).name}: {tr(x['error'])}") for x in r["errors"])
        self.set_text(self.batch_detail,"\n".join(rows))
        messagebox.showinfo("Elaborazione documenti",summary_report(r)+"\n\nIl rapporto è esportabile dalla scheda Coda di lavoro.",parent=self)
