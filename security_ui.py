"""PDF/A, privacy, comparison and image conversion studio for PDFPulito."""
import json,queue,threading
from ui_i18n import tk, studio_colors
from pathlib import Path
from ui_i18n import ttk,filedialog,messagebox,RangeEntry
from version import VERSION
from i18n import tr
from PIL import Image,ImageTk
from engine import Cancelled
from archive_security import (archive_pdf,validate_pdfa,inspect_input,protect_pdf,decrypt_pdf,
    search_redactions,redaction_preview,redact_pdf,from_pixels,check_input,PERMISSIONS)
from compare_convert import compare_pdfs,comparison_preview,save_comparison,pdf_to_images,images_to_pdf

class SecurityStudio(tk.Toplevel):
    def __init__(self,parent,paths=()):
        super().__init__(parent)
        self.colors=studio_colors(parent); self.configure(bg=self.colors["bg"])
        self.title("PDFPulito · Archivio, sicurezza e conversioni");self.geometry("1150x790");self.minsize(890,650)
        self.transient(parent);self.protocol("WM_DELETE_WINDOW",self.close)
        self.controls=[];self.events=queue.Queue();self.abort=threading.Event();self.busy=False;self.closing=False
        self.vars={};self.paths=tuple(map(str,paths));self.red_src=None;self.regions=[];self.red_index=None
        self.red_image=None;self.red_photo=None;self.red_box=None;self.drag=None;self.drag_id=None
        self.compare_result=None;self.compare_images=None;self.compare_photos=[]
        self.image_paths=[]
        head=tk.Frame(self,bg=self.colors["card"]);head.pack(fill="x")
        tk.Label(head,text="Archivio, sicurezza e conversioni",bg=self.colors["card"],fg=self.colors["text"],font=("Segoe UI",22,"bold")).pack(side="left",padx=18,pady=13)
        tk.Label(head,text=f"PDFPulito {VERSION} · Offline",bg=self.colors["card"],fg=self.colors["muted"],font=("Segoe UI",10)).pack(side="right",padx=18)
        bottom=ttk.Frame(self,padding=10);bottom.pack(side="bottom",fill="x")
        self.status=tk.StringVar(value="Seleziona uno strumento.");self.percent=tk.DoubleVar(value=0)
        ttk.Label(bottom,textvariable=self.status,wraplength=790).pack(anchor="w",fill="x")
        ttk.Progressbar(bottom,variable=self.percent,maximum=100).pack(side="left",fill="x",expand=True,pady=5)
        self.cancel_button=ttk.Button(bottom,text="Annulla operazione",command=self.abort.set,state="disabled");self.cancel_button.pack(side="right",padx=6)
        self.tabs=ttk.Notebook(self);self.tabs.pack(fill="both",expand=True,padx=12,pady=10)
        self.build_archive();self.build_protect();self.build_redact();self.build_compare();self.build_convert()
        self.wait_visibility();self.grab_set();self._poll_job=self.after(75,self.poll)
    def tab(self,name):
        f=ttk.Frame(self.tabs,padding=14);self.tabs.add(f,text=name);return f
    def var(self,k,value="",boolean=False):
        self.vars[k]=tk.BooleanVar(value=value) if boolean else tk.StringVar(value=value)
        return self.vars[k]
    def get(self,k):return self.vars[k].get()
    def button(self,parent,text,command,side=None):
        b=ttk.Button(parent,text=text,command=command)
        if side:b.pack(side=side,padx=(0,6),pady=3)
        else:b.pack(anchor="w",pady=4)
        self.controls.append(b);return b
    def note(self,parent,text,width=840):
        ttk.Label(parent,text=text,wraplength=width,justify="left").pack(anchor="w",pady=(4,9))
    def entry(self,parent,label,k,value="",*,secret=False,choices=None,width=26):
        line=ttk.Frame(parent);line.pack(fill="x",pady=4)
        ttk.Label(line,text=label,width=29).pack(side="left")
        v=self.var(k,value)
        if choices:
            e=ttk.Combobox(line,textvariable=v,values=choices,state="readonly",width=width)
        else:e=(RangeEntry if k=="a_pages" else ttk.Entry)(line,textvariable=v,show="*" if secret else "",width=width)
        e.pack(side="left",fill="x",expand=True);self.controls.append(e);return e
    def file(self,parent,label,k,start="",folder=False,save=False):
        line=ttk.Frame(parent);line.pack(fill="x",pady=4)
        ttk.Label(line,text=label,width=29).pack(side="left")
        v=self.var(k,start);e=ttk.Entry(line,textvariable=v);e.pack(side="left",fill="x",expand=True);self.controls.append(e)
        def choose():
            if folder:x=filedialog.askdirectory(parent=self)
            elif save:x=filedialog.asksaveasfilename(parent=self,defaultextension=".pdf",filetypes=[("PDF","*.pdf")])
            else:x=filedialog.askopenfilename(parent=self,filetypes=[("PDF","*.pdf")])
            if x:v.set(x)
        self.button(line,"Sfoglia…",choose,"right")
    def check(self,parent,label,k,value=False):
        b=ttk.Checkbutton(parent,text=label,variable=self.var(k,value,True));b.pack(anchor="w",pady=3);self.controls.append(b)
    def default(self,i=0):return self.paths[i] if len(self.paths)>i else ""
    def target(self,src,suffix):
        if not src:return ""
        p=Path(src);return str(p.with_name(p.stem+suffix+".pdf"))
    def require(self,*keys):
        result=[str(self.get(k)).strip() for k in keys]
        if not all(result):raise ValueError("Compila tutti i percorsi richiesti.")
        return result
    def run(self,work,on_done=None):
        if self.busy:return
        self.busy=True;self.abort.clear();self.percent.set(0);self.status.set("Elaborazione in corso…")
        self.states=[]
        for w in self.controls:
            state=str(w.cget("state"));self.states.append((w,state));w.configure(state="disabled")
        self.cancel_button.configure(state="normal");self.on_done=on_done
        def progress(n,t,m):self.events.put(("progress",(n,t,m)))
        def worker():
            try:self.events.put(("done",work(progress,self.abort.is_set)))
            except Cancelled:self.events.put(("cancelled",None))
            except Exception as e:self.events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="progress":
                    n,t,m=value;self.percent.set(100*n/max(t,1));self.status.set(f"{n}/{t} · {m}");continue
                self.busy=False
                for w,state in self.states:w.configure(state=state)
                self.cancel_button.configure(state="disabled")
                if self.closing:self.destroy();return
                if kind=="done":
                    self.percent.set(100);self.status.set("Operazione completata.")
                    if self.on_done:
                        try:self.on_done(value)
                        except Exception as exc:self.error(exc)
                    else:self.show_result(value)
                elif kind=="cancelled":self.status.set("Operazione annullata.")
                else:self.error(value)
        except queue.Empty:pass
        self._poll_job=self.after(75,self.poll)
    def error(self,e):
        self.status.set("Operazione non completata.");messagebox.showerror("PDFPulito",str(e),parent=self)
    def call(self,fn):
        if self.busy:return
        try:fn()
        except Exception as e:self.error(e)
    def show_result(self,r):
        labels={"pages":"Pagine","images":"Immagini","regions":"Aree oscurate","bytes":"Byte","compliant":"Conforme","profile":"Profilo","validator":"Validatore","failures":"Violazioni","ocr":"OCR","reduced_dpi_pages":"Pagine a DPI ridotti","encryption":"Cifratura","format":"Formato","folder":"Cartella","dpi":"DPI"}
        text=[]
        for k,v in r.items():
            label=labels.get(k,k)
            if isinstance(v,bool):v="Sì" if v else "No"
            elif isinstance(v,list):v="\n".join(map(str,v)) or "Nessuna"
            text.append(f"{tr(label)}: {tr(str(v)) if isinstance(v,str) else v}")
        messagebox.showinfo("Risultato","\n".join(text),parent=self)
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
            if messagebox.askyesno("Interrompere?","Annullare il lavoro e chiudere dopo la pulizia dei file temporanei?",parent=self):
                self.closing=True;self.abort.set();self.status.set("Annullamento in corso…")
        else:self.destroy()
    def build_archive(self):
        f=self.tab("PDF/A")
        self.note(f,"PDF/A-2b per archiviazione a lungo termine. La copia ricostruisce l'aspetto delle pagine: non mantiene vettori, firme, moduli, collegamenti o testo originale. L'OCR facoltativo aggiunge un nuovo livello di testo. veraPDF controlla il profilo prima del salvataggio.")
        self.file(f,"PDF sorgente","a_src",self.default());self.file(f,"Nuovo PDF/A","a_out",self.target(self.default(),"_PDF-A"),save=True)
        self.entry(f,"Password proprietario (se serve)","a_pw",secret=True)
        self.entry(f,"Pagine","a_pages","tutte")
        self.entry(f,"Risoluzione","a_dpi","300",choices=("72","150","200","300","400","600"))
        self.check(f,"Aggiungi OCR ricercabile", "a_ocr")
        self.entry(f,"Lingua OCR","a_lang","ita+eng",choices=("ita","eng","ita+eng"))
        self.button(f,"Crea e valida PDF/A-2b",lambda:self.call(self.create_archive))
        self.button(f,"Controlla sorgente con veraPDF",lambda:self.call(self.validate_archive))
        self.note(f,"Il validatore opera offline. Se il controllo non viene superato, la nuova copia PDF/A non viene pubblicata. L'esito riguarda PDF/A-2b, non PDF/A-1 o PDF/A-3.")
    def create_archive(self):
        src,out=self.require("a_src","a_out");pw=self.get("a_pw") or None;dpi=int(self.get("a_dpi"));ocr=self.get("a_ocr");lang=self.get("a_lang");pages=self.get("a_pages")
        self.run(lambda p,c:archive_pdf(src,out,dpi=dpi,ocr=ocr,language=lang,password=pw,pages=pages,progress=p,cancel=c))
    def validate_archive(self):
        src,=self.require("a_src");self.run(lambda p,c:validate_pdfa(src,c,p))
    def build_protect(self):
        f=self.tab("Password")
        self.note(f,"Protezione AES-256. Conserva entrambe le password: non sono salvate da PDFPulito. Le restrizioni di stampa e copia sono rispettate dai lettori conformi, ma non costituiscono DRM. La rimozione richiede la password proprietario.")
        self.file(f,"PDF sorgente","p_src",self.default());self.file(f,"Nuovo PDF","p_out",self.target(self.default(),"_protetto"),save=True)
        self.entry(f,"Password proprietario sorgente","p_srcpw",secret=True)
        self.entry(f,"Nuova password apertura","p_user",secret=True)
        self.entry(f,"Ripeti password apertura","p_user2",secret=True)
        self.entry(f,"Nuova password proprietario","p_owner",secret=True)
        self.entry(f,"Ripeti password proprietario","p_owner2",secret=True)
        for k in PERMISSIONS:self.check(f,"Consenti "+k,k,True)
        bar=ttk.Frame(f);bar.pack(fill="x",pady=4)
        self.button(bar,"Proteggi PDF",lambda:self.call(self.protect),"left")
        self.button(bar,"Rimuovi protezione",lambda:self.call(self.decrypt),"left")
    def protect(self):
        src,out=self.require("p_src","p_out");pw=self.get("p_srcpw") or None;u,o=self.get("p_user"),self.get("p_owner")
        if u!=self.get("p_user2") or o!=self.get("p_owner2"):raise ValueError("Le password non coincidono con la conferma.")
        perm=tuple(k for k in PERMISSIONS if self.get(k))
        self.run(lambda p,c:protect_pdf(src,out,u,o,perm,source_password=pw,progress=p,cancel=c),self.password_done)
    def decrypt(self):
        src,out=self.require("p_src","p_out");pw=self.get("p_srcpw")
        self.run(lambda p,c:decrypt_pdf(src,out,pw,progress=p,cancel=c),self.password_done)
    def password_done(self,r):
        for k in ("p_srcpw","p_user","p_user2","p_owner","p_owner2"):self.vars[k].set("")
        self.show_result(r)
    def build_redact(self):
        f=self.tab("Oscuramento")
        self.file(f,"PDF sorgente","r_src",self.default());self.entry(f,"Password proprietario (se serve)","r_pw",secret=True)
        for k in ("r_src","r_pw"):self.vars[k].trace_add("write",self.reset_redaction)
        top=ttk.Frame(f);top.pack(fill="x")
        self.button(top,"Carica PDF",lambda:self.call(self.load_redact),"left")
        self.var("r_page","1");ttk.Label(top,text="Pagina").pack(side="left")
        e=ttk.Entry(top,textvariable=self.vars["r_page"],width=7);e.pack(side="left",padx=4);self.controls.append(e)
        self.button(top,"Mostra",lambda:self.call(self.show_redact),"left")
        self.r_count=tk.StringVar(value="Nessun PDF caricato");ttk.Label(top,textvariable=self.r_count).pack(side="left",padx=6)
        mid=ttk.Frame(f);mid.pack(fill="both",expand=True)
        left=ttk.Frame(mid,width=330);left.pack(side="left",fill="y",padx=(0,8));left.pack_propagate(False)
        self.note(left,"Trascina un rettangolo sull'anteprima. La ricerca trova solo testo estraibile; per scansioni seleziona manualmente. Controlla tutte le pagine.",310)
        self.var("r_search");en=ttk.Entry(left,textvariable=self.vars["r_search"]);en.pack(fill="x");self.controls.append(en)
        self.button(left,"Trova e aggiungi tutte le occorrenze",lambda:self.call(self.find_redact))
        self.button(left,"Annulla ultimo rettangolo",lambda:self.call(self.undo_redact))
        self.button(left,"Rimuovi aree nella pagina",lambda:self.call(self.clear_page))
        self.button(left,"Rimuovi tutte le aree",lambda:self.call(self.clear_rects))
        self.red_status=tk.StringVar(value="0 aree");ttk.Label(left,textvariable=self.red_status).pack(anchor="w",pady=6)
        self.note(left,"La copia finale è composta solo da pixel, senza testo, annotazioni o allegati originali. Non rende automaticamente anonime le zone che non hai selezionato. L'originale resta intatto.",310)
        self.canvas=tk.Canvas(mid,bg=self.colors["preview"],highlightthickness=0);self.canvas.pack(side="right",fill="both",expand=True)
        self.canvas.bind("<Configure>",lambda e:self.draw_redact())
        self.canvas.bind("<ButtonPress-1>",self.drag_start);self.canvas.bind("<B1-Motion>",self.drag_move);self.canvas.bind("<ButtonRelease-1>",self.drag_end)
        self.file(f,"Nuovo PDF oscurato","r_out",self.target(self.default(),"_oscurato"),save=True)
        self.entry(f,"Risoluzione","r_dpi","300",choices=("72","150","200","300","400","600"))
        self.button(f,"Esporta copia oscurata",lambda:self.call(self.export_redact))
    def reset_redaction(self,*_):
        self.red_src=None;self.regions=[];self.red_image=None;self.red_index=None
        if hasattr(self,"canvas"):
            self.r_count.set("Ricarica il PDF");self.red_status.set("0 aree");self.draw_redact()
    def load_redact(self):
        src,=self.require("r_src");pw=self.get("r_pw") or None
        self.run(lambda p,c:(lambda s:(s,redaction_preview(s,0,(),pw)))(inspect_input(src,pw)),self.redact_loaded)
    def redact_loaded(self,result):
        self.red_src,self.red_image=result;self.regions=[];self.red_index=0;self.vars["r_page"].set("1");self.r_count.set(f"Pagina visualizzata 1/{self.red_src.pages}");self.draw_redact()
    def ensure_redact(self):
        if self.red_src is None:raise ValueError("Carica prima il PDF.")
        check_input(self.red_src)
        return self.red_src,int(self.get("r_page"))-1,self.get("r_pw") or None
    def show_redact(self):
        s,i,pw=self.ensure_redact()
        self.run(lambda p,c:(i,redaction_preview(s,i,(),pw)),self.redact_shown)
    def redact_shown(self,result):
        self.red_index,self.red_image=result;self.r_count.set(f"Pagina visualizzata {self.red_index+1}/{self.red_src.pages}");self.draw_redact()
    def draw_redact(self):
        if not hasattr(self,"canvas"):return
        self.canvas.delete("all");self.red_box=None
        self.red_status.set(f"{len(self.regions)} aree selezionate")
        if self.red_image is None:return
        w,h=max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height())
        if w<10 or h<10:return
        im=self.red_image.copy();im.thumbnail((w-10,h-10),Image.Resampling.LANCZOS)
        x,y=(w-im.width)//2,(h-im.height)//2;self.red_box=(x,y,im.width,im.height)
        self.red_photo=ImageTk.PhotoImage(im);self.canvas.create_image(x,y,image=self.red_photo,anchor="nw")
        for r in self.regions:
            if r.page==self.red_index:self.canvas.create_rectangle(x+r.x0*im.width,y+r.y0*im.height,x+r.x1*im.width,y+r.y1*im.height,fill="black",outline="#ef5661",width=2)
    def drag_start(self,e):
        if self.busy or not self.red_box:return
        x,y,w,h=self.red_box
        if x<=e.x<=x+w and y<=e.y<=y+h:
            self.drag=(e.x,e.y);self.drag_id=self.canvas.create_rectangle(e.x,e.y,e.x,e.y,outline="#e85160",width=2)
    def drag_move(self,e):
        if self.drag and self.drag_id:self.canvas.coords(self.drag_id,*self.drag,e.x,e.y)
    def drag_end(self,e):
        if not self.drag or not self.red_box:return
        try:
            x,y,w,h=self.red_box;u,v=self.drag
            if abs(e.x-u)>=4 and abs(e.y-v)>=4:
                self.regions.append(from_pixels(self.red_index,(u-x,v-y,e.x-x,e.y-y),(w,h)))
        except Exception as exc:self.error(exc)
        finally:self.drag=None;self.drag_id=None;self.draw_redact()
    def find_redact(self):
        s,i,pw=self.ensure_redact();query=self.get("r_search").strip()
        self.run(lambda p,c:search_redactions(s,query,pw,progress=p,cancel=c),self.found_redactions)
    def found_redactions(self,regions):
        self.regions=list(dict.fromkeys([*self.regions,*regions]));self.draw_redact()
        self.status.set(f"Ricerca completata: {len(regions)} rettangoli trovati. Verificali visivamente.")
    def undo_redact(self):
        if self.regions:self.regions.pop();self.draw_redact()
    def clear_page(self):self.regions=[r for r in self.regions if r.page!=self.red_index];self.draw_redact()
    def clear_rects(self):self.regions=[];self.draw_redact()
    def export_redact(self):
        s,i,pw=self.ensure_redact();out,=self.require("r_out");dpi=int(self.get("r_dpi"));regions=tuple(self.regions)
        if not regions:raise ValueError("Seleziona almeno un'area.")
        if messagebox.askyesno("Conferma oscuramento","Hai verificato tutte le pagine e le aree sensibili? Verrà generata una copia solo-immagini, senza il testo originale.",parent=self):
            self.run(lambda p,c:redact_pdf(s,out,regions,dpi=dpi,password=pw,progress=p,cancel=c))
    def build_compare(self):
        f=self.tab("Confronto")
        self.file(f,"Documento A","c_a",self.default());self.file(f,"Documento B","c_b",self.default(1))
        self.entry(f,"Password proprietario A","c_pa",secret=True);self.entry(f,"Password proprietario B","c_pb",secret=True)
        bar=ttk.Frame(f);bar.pack(fill="x")
        ttk.Label(bar,text="DPI 72–150").pack(side="left");self.var("c_dpi","100")
        e=ttk.Entry(bar,textvariable=self.vars["c_dpi"],width=6);e.pack(side="left",padx=4);self.controls.append(e)
        ttk.Label(bar,text="Soglia pixel 0–100").pack(side="left");self.var("c_threshold","15")
        e=ttk.Entry(bar,textvariable=self.vars["c_threshold"],width=6);e.pack(side="left",padx=4);self.controls.append(e)
        self.button(bar,"Confronta",lambda:self.call(self.compare),"left");self.button(bar,"Salva rapporto JSON",lambda:self.call(self.save_report),"left")
        self.note(f,"Confronto per numero di pagina, scala fisica comune e testo estraibile. Non riallinea pagine inserite o spostate; identico alla soglia non significa identico byte per byte.")
        table=ttk.Frame(f);table.pack(fill="both",expand=True)
        self.tree=ttk.Treeview(table,columns=("page","state","pixels","text","size"),show="headings",height=6)
        for name,label,width in (("page","Pag.",60),("state","Esito",220),("pixels","Pixel diversi %",125),("text","Testo diverso",110),("size","Misure diverse",115)):
            self.tree.heading(name,text=label);self.tree.column(name,width=width,anchor="center")
        self.tree.pack(side="left",fill="both",expand=True);sc=ttk.Scrollbar(table,orient="vertical",command=self.tree.yview);sc.pack(side="right",fill="y");self.tree.configure(yscrollcommand=sc.set)
        self.tree.bind("<Double-1>",lambda e:self.call(self.preview_compare))
        self.button(f,"Mostra pagina selezionata: A / B / differenze",lambda:self.call(self.preview_compare))
        self.preview_frame=ttk.Frame(f);self.preview_frame.pack(fill="both",expand=True)
        self.compare_labels=[]
        for name in ("Documento A","Documento B","Differenze in rosso"):
            col=ttk.Frame(self.preview_frame);col.pack(side="left",fill="both",expand=True)
            ttk.Label(col,text=name).pack();label=ttk.Label(col,anchor="center");label.pack(fill="both",expand=True);self.compare_labels.append(label)
        for k in ("c_a","c_b","c_pa","c_pb","c_dpi","c_threshold"):self.vars[k].trace_add("write",self.reset_compare)
    def reset_compare(self,*_):
        self.compare_result=None;children=self.tree.get_children()
        if children:self.tree.delete(*children)
        self.compare_photos=[]
        for l in self.compare_labels:l.configure(image="")
    def compare_args(self):
        a,b=self.require("c_a","c_b")
        return a,b,dict(dpi=int(self.get("c_dpi")),threshold=int(self.get("c_threshold")),password_a=self.get("c_pa") or None,password_b=self.get("c_pb") or None)
    def compare(self):
        a,b,kw=self.compare_args();self.reset_compare()
        self.run(lambda p,c:compare_pdfs(a,b,**kw,progress=p,cancel=c),self.compared)
    def compared(self,r):
        self.compare_result=r
        for row in r["rows"]:
            val=lambda k:"—" if row[k] is None else ("Sì" if row[k] else "No")
            self.tree.insert("", "end",iid=str(row["page"]),values=(row["page"],tr(row["status"]),row["different_pixels_pct"] if row["different_pixels_pct"] is not None else "—",tr(val("text_changed")),tr(val("size_changed"))))
        self.status.set(f"A: {r['pages_a']} pagine · B: {r['pages_b']} pagine · {r['different_pages']} diverse")
    def preview_compare(self):
        if not self.compare_result or not self.tree.selection():raise ValueError("Esegui il confronto e seleziona una pagina presente in entrambi i PDF.")
        i=int(self.tree.selection()[0])-1;a,b,kw=self.compare_args()
        self.run(lambda p,c:comparison_preview(a,b,i,**kw),self.show_comparison)
    def show_comparison(self,images):
        self.compare_photos=[]
        for im,label in zip(images,self.compare_labels):
            im.thumbnail((300,245),Image.Resampling.LANCZOS)
            photo=ImageTk.PhotoImage(im);self.compare_photos.append(photo);label.configure(image=photo)
    def save_report(self):
        if self.compare_result is None:raise ValueError("Esegui prima il confronto.")
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Rapporto JSON","*.json")])
        if path:
            save_comparison(self.compare_result,path);self.status.set("Rapporto salvato.")
    def build_convert(self):
        outer=self.tab("Conversioni")
        scroll=ttk.Scrollbar(outer,orient="vertical");scroll.pack(side="right",fill="y")
        canvas=tk.Canvas(outer,bg=self.colors["bg"],highlightthickness=0,yscrollcommand=scroll.set);canvas.pack(side="left",fill="both",expand=True);scroll.configure(command=canvas.yview)
        f=ttk.Frame(canvas,padding=(4,4,12,4));win=canvas.create_window(0,0,anchor="nw",window=f)
        f.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(win,width=e.width))
        ttk.Label(f,text="Da PDF a immagini",font=("Segoe UI",12,"bold")).pack(anchor="w")
        self.file(f,"PDF sorgente","v_src",self.default());self.file(f,"Cartella immagini","v_folder",folder=True)
        self.entry(f,"Password proprietario","v_pw",secret=True)
        self.entry(f,"Formato","v_fmt","PNG",choices=("PNG","JPEG","TIFF"))
        self.entry(f,"Pagine","v_pages","tutte")
        self.entry(f,"Risoluzione","v_dpi","300",choices=("72","150","200","300","400","600"))
        self.entry(f,"Qualità JPEG (1–100)","v_quality","95")
        self.button(f,"Esporta immagini",lambda:self.call(self.export_images))
        ttk.Separator(f).pack(fill="x",pady=7)
        ttk.Label(f,text="Da immagini a PDF",font=("Segoe UI",12,"bold")).pack(anchor="w")
        self.note(f,"PNG, JPEG e TIFF multipagina; ordine della lista. Trasparenza su bianco e orientamento EXIF applicato. La risoluzione scelta determina le dimensioni fisiche delle pagine.")
        bar=ttk.Frame(f);bar.pack(fill="x")
        for label,cmd in (("Aggiungi immagini",self.add_images),("Rimuovi",self.remove_image),("Su",lambda:self.move_image(-1)),("Giù",lambda:self.move_image(1))):self.button(bar,label,lambda fn=cmd:self.call(fn),"left")
        self.images_list=tk.Listbox(f,height=4,exportselection=False);self.images_list.pack(fill="both",expand=True)
        self.file(f,"Nuovo PDF","v_out",save=True);self.entry(f,"Risoluzione","v_in_dpi","300",choices=("72","150","200","300","400","600"))
        self.button(f,"Crea PDF",lambda:self.call(self.import_images))
        def wheel(e):
            canvas.yview_scroll(-3 if getattr(e,"num",0)==4 or getattr(e,"delta",0)>0 else 3,"units");return "break"
        def bind(w):
            if not isinstance(w,ttk.Combobox):
                for event in ("<MouseWheel>","<Button-4>","<Button-5>"):w.bind(event,wheel,add="+")
            for child in w.winfo_children():bind(child)
        bind(f)
    def export_images(self):
        src,folder=self.require("v_src","v_folder")
        kw=dict(format=self.get("v_fmt"),dpi=int(self.get("v_dpi")),quality=int(self.get("v_quality")),password=self.get("v_pw") or None,pages=self.get("v_pages"))
        self.run(lambda p,c:pdf_to_images(src,folder,**kw,progress=p,cancel=c))
    def add_images(self):
        paths=filedialog.askopenfilenames(parent=self,filetypes=[("Immagini","*.png *.jpg *.jpeg *.tif *.tiff")])
        self.image_paths.extend(paths);self.refresh_images()
    def refresh_images(self,select=None):
        self.images_list.delete(0,"end")
        for p in self.image_paths:self.images_list.insert("end",p)
        if select is not None:self.images_list.selection_set(select)
    def remove_image(self):
        if self.images_list.curselection():self.image_paths.pop(self.images_list.curselection()[0]);self.refresh_images()
    def move_image(self,delta):
        sel=self.images_list.curselection()
        if sel:
            i=sel[0];j=i+delta
            if 0<=j<len(self.image_paths):self.image_paths[i],self.image_paths[j]=self.image_paths[j],self.image_paths[i];self.refresh_images(j)
    def import_images(self):
        out,=self.require("v_out");paths=tuple(self.image_paths);dpi=int(self.get("v_in_dpi"))
        self.run(lambda p,c:images_to_pdf(paths,out,dpi=dpi,progress=p,cancel=c))
