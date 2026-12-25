"""Desktop page organizer; all MuPDF work serialized on one worker thread."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import io, queue, threading
from ui_i18n import tk, studio_colors
from ui_i18n import ttk,filedialog,messagebox,simpledialog
from version import VERSION
from i18n import tr
from PIL import Image,ImageTk
from engine import parse_ranges,Cancelled
from organizer import (PageCollection,catalog,thumbnails,find_duplicates,export,
                       split_every,split_after,split_targets)

class Organizer(tk.Toplevel):
    PAGE_SIZE=36
    def __init__(self,parent,paths=()):
        super().__init__(parent)
        self.colors=studio_colors(parent); self.configure(bg=self.colors["bg"])
        self.title("PDFPulito · Organizza pagine")
        self.geometry("1080x740");self.minsize(890,560)
        self.transient(parent);self.protocol("WM_DELETE_WINDOW",self.close)
        self.model=PageCollection();self.start_index=0
        self.busy=False;self.closed=False;self.closing=False
        self.events=queue.Queue();self.worker=ThreadPoolExecutor(max_workers=1,thread_name_prefix="PDFPulito")
        self.abort=threading.Event();self.thumb_abort=threading.Event();self.generation=0;self.thumb_future=None
        self.photos={};self.controls=[];self.drag=None;self.dragging=False
        self.status=tk.StringVar(value="Aggiungi i PDF da organizzare.")
        self.counter=tk.StringVar();self.view_label=tk.StringVar();self.progress=tk.DoubleVar(value=0)
        self.build();self.refresh();self.wait_visibility();self.grab_set();self._poll_job=self.after(60,self.poll)
        if paths:self.add_paths(tuple(paths))
    def button(self,parent,text,command,side="left",accent=False):
        b=ttk.Button(parent,text=text,command=command,style="Accent.TButton" if accent else "TButton")
        b.pack(side=side,padx=(0,5),pady=2);self.controls.append(b);return b
    def build(self):
        head=tk.Frame(self,bg=self.colors["card"]);head.pack(fill="x")
        tk.Label(head,text="Organizza pagine",bg=self.colors["card"],fg=self.colors["text"],font=("Segoe UI",22,"bold")).pack(side="left",padx=18,pady=13)
        tk.Label(head,text=f"PDFPulito {VERSION} · Offline",bg=self.colors["card"],fg=self.colors["muted"],font=("Segoe UI",10)).pack(side="right",padx=18)
        main=ttk.Frame(self,padding=12);main.pack(fill="both",expand=True)
        actions=ttk.Frame(main);actions.pack(fill="x")
        self.button(actions,"Aggiungi PDF",self.add)
        self.button(actions,"Seleziona intervalli…",self.choose_ranges)
        self.button(actions,"Seleziona tutto",self.choose_all)
        self.button(actions,"Deseleziona",self.clear_selection)
        self.button(actions,"Annulla modifica",self.undo)
        ttk.Label(main,textvariable=self.counter,font=("Segoe UI",11,"bold")).pack(anchor="w",pady=(4,4))
        frame=ttk.Frame(main);frame.pack(fill="both",expand=True)
        style=ttk.Style(self);style.configure("Organizer.Treeview",rowheight=89,font=("Segoe UI",10))
        self.tree=ttk.Treeview(frame,columns=("position","source","page","duplicate"),show="tree headings",selectmode="extended",style="Organizer.Treeview")
        for key,label,width,stretch in (("#0","Miniatura",114,False),("position","Posizione",90,False),("source","Documento originale",280,True),("page","Pagina",78,False),("duplicate","Confronto duplicati",185,True)):
            self.tree.heading(key,text=label);self.tree.column(key,width=width,minwidth=60,stretch=stretch,anchor="w")
        self.tree.tag_configure("duplicate",background=self.colors["duplicate"],foreground=self.colors["text"])
        self.tree.tag_configure("first",background=self.colors["first"],foreground=self.colors["text"])
        sc=ttk.Scrollbar(frame,orient="vertical",command=self.tree.yview)
        self.tree.configure(yscrollcommand=sc.set)
        self.tree.pack(side="left",fill="both",expand=True);sc.pack(side="right",fill="y")
        self.tree.bind("<<TreeviewSelect>>",self.selection_changed)
        self.tree.bind("<ButtonPress-1>",self.drag_press,add="+")
        self.tree.bind("<B1-Motion>",self.drag_motion,add="+")
        self.tree.bind("<ButtonRelease-1>",self.drag_release,add="+")
        self.tree.bind("<Double-1>",lambda e:self.preview_selected())
        nav=ttk.Frame(main);nav.pack(fill="x",pady=(4,0))
        self.button(nav,"‹ Precedenti",lambda:self.navigate(-1))
        self.button(nav,"Successive ›",lambda:self.navigate(1))
        ttk.Label(nav,textvariable=self.view_label).pack(side="left",padx=4)
        self.button(nav,"Vai a pagina…",self.jump,side="right")
        row=ttk.Frame(main);row.pack(fill="x",pady=(5,0))
        self.button(row,"Sposta a posizione…",self.move_selected)
        self.button(row,"Anteprima",self.preview_selected)
        self.button(row,"Rimuovi selezionate",self.remove_selected)
        ttk.Label(row,text="Trascina le righe per riordinarle.").pack(side="right")
        row=ttk.Frame(main);row.pack(fill="x")
        self.button(row,"Cerca duplicati",self.scan_duplicates)
        self.button(row,"Confronta gruppo",self.review_duplicate)
        self.button(row,"Rimuovi copie rilevate…",self.remove_duplicates)
        row=ttk.Frame(main);row.pack(fill="x",pady=(5,0))
        self.button(row,"Salva PDF completo",self.save_all,accent=True)
        self.button(row,"Estrai selezionate",self.extract_selected)
        self.button(row,"Dividi ogni N pagine",self.split_fixed)
        self.button(row,"Dividi dopo selezionate",self.split_selected)
        self.cancel_button=ttk.Button(row,text="Interrompi",command=self.abort.set,state="disabled")
        self.cancel_button.pack(side="right")
        ttk.Progressbar(main,variable=self.progress,maximum=100).pack(fill="x",pady=(5,2))
        ttk.Label(main,textvariable=self.status,wraplength=1050).pack(anchor="w")
        ttk.Label(main,text="I file originali non vengono modificati. Ordine e selezione appartengono alla nuova composizione.",wraplength=1050).pack(anchor="w")
    def update_counts(self):
        total=len(self.model.pages);selected=len(self.model.selected)
        self.counter.set(f"{total} pagine · {selected} selezionate · {len(self.model.groups)} gruppi duplicati")
        end=min(total,self.start_index+self.PAGE_SIZE)
        self.view_label.set(f"Mostrate {self.start_index+1}–{end} di {total}" if total else "Nessuna pagina")
    def stop_thumbs(self):
        self.thumb_abort.set();self.generation+=1
        if self.thumb_future:self.thumb_future.cancel()
    def refresh(self):
        self.stop_thumbs();self.thumb_abort=threading.Event();cancel=self.thumb_abort
        total=len(self.model.pages)
        self.start_index=max(0,min(self.start_index,((max(0,total-1))//self.PAGE_SIZE)*self.PAGE_SIZE))
        old_start=getattr(self,"last_view_start",None); old_y=self.tree.yview()[0] if self.tree.get_children() else 0
        children=self.tree.get_children()
        if children:self.tree.delete(*children)
        self.photos.clear();self.last_view_start=self.start_index
        group_map={}
        for group in self.model.groups:
            group_map[group[0]]=("Mantieni prima","first")
            for i in group[1:]:group_map[i]=(f"Copia di {group[0]+1}","duplicate")
        portion=self.model.pages[self.start_index:self.start_index+self.PAGE_SIZE]
        for local,ref in enumerate(portion):
            i=self.start_index+local;mark,tag=group_map.get(i,("",""))
            self.tree.insert("","end",iid=str(i),text="…",values=(i+1,ref.source.path.name,ref.index+1,tr(mark)),tags=(tag,) if tag else ())
        visible=[str(i) for i in self.model.selected if self.start_index<=i<self.start_index+len(portion)]
        if visible:self.tree.selection_set(visible)
        if old_start==self.start_index:self.tree.yview_moveto(old_y)
        self.update_counts()
        if portion and not self.busy:
            generation=self.generation;start=self.start_index
            def work():
                try:
                    for idx,data in thumbnails(portion,cancel=cancel.is_set):
                        self.events.put(("thumb",generation,start+idx,data))
                except Cancelled:pass
                except Exception as e:self.events.put(("thumb_error",generation,str(e)))
            self.thumb_future=self.worker.submit(work)
    def selection_changed(self,event=None):
        if self.busy or self.closed:return
        visible=set(range(self.start_index,min(len(self.model.pages),self.start_index+self.PAGE_SIZE)))
        self.model.select((self.model.selected-visible)|{int(i) for i in self.tree.selection()})
        self.update_counts()
    def navigate(self,direction):
        if self.busy:return
        self.start_index+=direction*self.PAGE_SIZE;self.refresh()
    def jump(self):
        if self.busy or not self.model.pages:return
        position=simpledialog.askinteger("Vai a pagina","Posizione nella composizione:",parent=self,minvalue=1,maxvalue=len(self.model.pages))
        if position is not None:
            self.start_index=((position-1)//self.PAGE_SIZE)*self.PAGE_SIZE;self.refresh()
            iid=str(position-1);self.tree.see(iid);self.tree.focus(iid)
    def choose_all(self):
        if not self.busy:self.model.select(range(len(self.model.pages)));self.refresh()
    def clear_selection(self):
        if not self.busy:self.model.select(());self.refresh()
    def choose_ranges(self):
        if self.busy or not self.model.pages:return
        text=simpledialog.askstring("Seleziona intervalli","Posizioni nella composizione (es. 1,3-5):",parent=self)
        if text is None:return
        try:self.model.select(parse_ranges(text,len(self.model.pages)));self.refresh()
        except ValueError as e:messagebox.showerror("Selezione",str(e),parent=self)
    def drag_press(self,e):
        if self.busy:return
        row=self.tree.identify_row(e.y)
        if not row:self.drag=None;return
        idx=int(row)
        # Preserve multiselection when starting a drag on a selected row.
        selected=set(self.model.selected) if idx in self.model.selected else {idx}
        self.drag=(e.x,e.y,selected);self.dragging=False
    def drag_motion(self,e):
        if not self.drag or self.busy:return
        x,y,_=self.drag
        if abs(e.y-y)+abs(e.x-x)>6:self.dragging=True;self.tree.configure(cursor="fleur")
        if self.dragging:
            row=self.tree.identify_row(e.y)
            if row:
                bbox=self.tree.bbox(row)
                if bbox:self.status.set(f"Rilascia {'dopo' if e.y>=bbox[1]+bbox[3]/2 else 'prima di'} pagina {int(row)+1}.")
            return "break"
    def drag_release(self,e):
        drag=self.drag;dragging=self.dragging;self.drag=None;self.dragging=False
        self.tree.configure(cursor="")
        if not drag or not dragging or self.busy:return
        row=self.tree.identify_row(e.y)
        if row:
            bbox=self.tree.bbox(row)
            boundary=int(row)+int(bool(bbox) and e.y>=bbox[1]+bbox[3]/2)
        else:boundary=min(len(self.model.pages),self.start_index+self.PAGE_SIZE)
        self.model.select(drag[2]);self.model.drop(boundary)
        self.status.set("Ordine modificato. Puoi annullare la modifica.");self.refresh()
        return "break"
    def move_selected(self):
        if self.busy or not self.model.selected:return
        n=len(self.model.pages)-len(self.model.selected)+1
        position=simpledialog.askinteger("Sposta pagine",f"Nuova posizione iniziale del blocco (1–{n}):",parent=self,minvalue=1,maxvalue=n)
        if position is not None:
            self.model.move(position-1);self.start_index=((position-1)//self.PAGE_SIZE)*self.PAGE_SIZE;self.refresh()
    def remove_selected(self):
        if self.busy or not self.model.selected:return
        if messagebox.askyesno("Rimuovi pagine",f"Rimuovere {len(self.model.selected)} pagine dalla nuova composizione? Gli originali restano intatti.",parent=self):
            self.model.remove();self.status.set("Pagine rimosse dalla composizione. Puoi annullare.");self.refresh()
    def undo(self):
        if self.busy:return
        self.model.undo();self.status.set("Ordine precedente ripristinato.");self.refresh()
    def add(self):
        if self.busy:return
        paths=filedialog.askopenfilenames(parent=self,filetypes=[("PDF","*.pdf")])
        if paths:self.add_paths(paths)
    def add_paths(self,paths):
        def done(pages):
            self.model.append(pages);self.status.set(f"Aggiunte {len(pages)} pagine.")
        self.start_job("Caricamento dei documenti…",lambda progress,cancel:catalog(paths,cancel),done)
    def scan_duplicates(self):
        if self.busy or not self.model.pages:return
        pages=self.model.pages
        def done(value):
            groups,skipped=value;self.model.set_groups(groups)
            count=len(self.model.selected)
            if groups:self.start_index=(groups[0][0]//self.PAGE_SIZE)*self.PAGE_SIZE
            self.status.set(f"{len(groups)} gruppi, {count} copie candidate; {skipped} pagine interattive escluse. Verifica prima di rimuovere.")
            messagebox.showinfo("Ricerca duplicati",f"{len(groups)} gruppi, {count} copie candidate.\nConfronto RGB e testo alla risoluzione di analisi.\n{skipped} pagine con link, annotazioni o moduli escluse.\nNessuna pagina è stata rimossa.",parent=self)
        self.start_job("Ricerca duplicati…",lambda progress,cancel:find_duplicates(pages,progress,cancel),done)
    def remove_duplicates(self):
        if self.busy or not self.model.groups:return
        indices={i for group in self.model.groups for i in group[1:]}
        if messagebox.askyesno("Rimuovere duplicati?",f"Rimuovere {len(indices)} copie candidate, mantenendo la prima pagina di ogni gruppo?\nVerifica le anteprime prima di confermare. Gli originali restano intatti.",parent=self):
            self.model.select(indices);self.model.remove();self.status.set("Copie rimosse dalla composizione; annullamento disponibile.");self.refresh()
    def focused_index(self):
        row=self.tree.focus()
        if row and row.isdigit() and int(row)<len(self.model.pages):return int(row)
        return min(self.model.selected) if self.model.selected else None
    def preview_selected(self):
        if self.busy:return
        index=self.focused_index()
        if index is None:return
        self.show_pages((index,))
    def review_duplicate(self):
        if self.busy or not self.model.groups:return
        i=self.focused_index(); group=next((g for g in self.model.groups if i in g),self.model.groups[0])
        other=i if i in group[1:] else group[1]
        self.show_pages((group[0],other))
    def show_pages(self,indices):
        refs=tuple(self.model.pages[i] for i in indices)
        def done(data):
            dlg=tk.Toplevel(self);dlg.title("Anteprima pagine originali");dlg.transient(self)
            container=ttk.Frame(dlg,padding=10);container.pack(fill="both",expand=True);photos=[]
            for col,(i,ref,raw) in enumerate(zip(indices,refs,data)):
                frame=ttk.Frame(container);frame.grid(row=0,column=col,padx=5,sticky="n")
                ttk.Label(frame,text=f"Posizione {i+1} · {ref.source.path.name} · p. {ref.index+1}",wraplength=410).pack()
                photo=ImageTk.PhotoImage(Image.open(io.BytesIO(raw)),master=dlg);photos.append(photo)
                ttk.Label(frame,image=photo).pack(pady=5)
            ttk.Button(container,text="Chiudi",command=dlg.destroy).grid(row=1,column=0,columnspan=len(indices),pady=5)
            dlg.photos=photos
            dlg.wait_visibility();dlg.grab_set();self.wait_window(dlg)
            if not self.closed:self.grab_set()
        self.start_job("Generazione anteprima…",lambda progress,cancel:tuple(raw for _,raw in thumbnails(refs,400,520,cancel)),done)
    def save_all(self):
        if not self.busy and self.model.pages:self.save_group(self.model.pages,"PDF_unito.pdf")
    def extract_selected(self):
        if not self.busy and self.model.selected:self.save_group(self.model.selection(),"PDF_estratto.pdf")
    def save_group(self,pages,default):
        path=filedialog.asksaveasfilename(parent=self,initialfile=default,defaultextension=".pdf",filetypes=[("PDF","*.pdf")])
        if path:self.export_groups((tuple(pages),),(Path(path),))
    def split_fixed(self):
        if self.busy or not self.model.pages:return
        n=simpledialog.askinteger("Dividi PDF","Numero massimo di pagine per file:",parent=self,minvalue=1,maxvalue=len(self.model.pages))
        if n is not None:self.choose_split(split_every(self.model.pages,n))
    def split_selected(self):
        if self.busy or not self.model.selected:return
        self.choose_split(split_after(self.model.pages,self.model.selected))
    def choose_split(self,groups):
        directory=filedialog.askdirectory(parent=self)
        if not directory:return
        prefix=simpledialog.askstring("Nome parti","Nome base dei file (es. Documento):",initialvalue="PDFPulito",parent=self)
        if prefix is None:return
        try: targets=split_targets(directory,prefix,len(groups))
        except ValueError as e:messagebox.showerror("Divisione",str(e),parent=self);return
        if messagebox.askyesno("Esportazione",f"Creare {len(groups)} PDF in {directory}? I file già esistenti non vengono sovrascritti.",parent=self):
            self.export_groups(groups,targets)
    def export_groups(self,groups,targets):
        def done(report):
            self.status.set(f"Salvati {report['files']} PDF, {report['pages']} pagine.")
            messagebox.showinfo("PDF salvati",f"{report['files']} PDF · {report['pages']} pagine.\nI documenti originali sono rimasti intatti.",parent=self)
        self.start_job("Preparazione esportazione…",lambda progress,cancel:export(groups,targets,progress,cancel),done)
    def set_busy(self,yes):
        self.busy=yes
        for button in self.controls:button.configure(state="disabled" if yes else "normal")
        self.cancel_button.configure(state="normal" if yes else "disabled")
    def start_job(self,label,job,done):
        if self.busy:return
        self.stop_thumbs();self.abort=threading.Event();self.set_busy(True);self.progress.set(0);self.status.set(label);self.on_done=done
        def work():
            try:
                def progress(n,total,msg):self.events.put(("progress",n,total,msg))
                self.events.put(("result",job(progress,self.abort.is_set)))
            except Cancelled as e:self.events.put(("cancelled",str(e)))
            except Exception as e:self.events.put(("error",str(e)))
        self.worker.submit(work)
    def poll(self):
        if self.closed:return
        try:
            for _ in range(100):
                try:e=self.events.get_nowait()
                except queue.Empty:break
                kind=e[0]
                if kind=="thumb":
                    _,g,i,data=e
                    if g==self.generation and self.tree.exists(str(i)):
                        image=ImageTk.PhotoImage(Image.open(io.BytesIO(data)),master=self)
                        self.photos[i]=image;self.tree.item(str(i),image=image,text="")
                elif kind=="thumb_error":
                    if e[1]==self.generation:self.status.set("Miniature: "+e[2])
                elif kind=="progress":
                    self.progress.set(100*e[1]/max(1,e[2]));self.status.set(e[3])
                elif kind in ("result","error","cancelled"):
                    self.set_busy(False)
                    if self.closing:self.finish_close();return
                    if kind=="result":
                        try:self.progress.set(100);self.on_done(e[1])
                        except Exception as ex:messagebox.showerror("Organizzatore",str(ex),parent=self)
                    else:
                        self.status.set(e[1])
                        if kind=="error":messagebox.showerror("Organizzatore",e[1],parent=self)
                    if not self.closed:self.refresh()
        finally:
            if not self.closed:self._poll_job=self.after(60,self.poll)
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
            if messagebox.askyesno("Organizzatore","Interrompere l'operazione e chiudere?",parent=self):
                self.closing=True;self.abort.set();self.status.set("Interruzione in corso…")
        else:self.finish_close()
    def finish_close(self):
        self.closed=True;self.stop_thumbs();self.abort.set()
        self.worker.shutdown(wait=True,cancel_futures=True)
        self.grab_release();self.destroy()
