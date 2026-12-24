"""Non-destructive, offline PDF page organization.

Page references are cheap; thumbnails and duplicate hashes are generated one
page at a time. Export copies PDF objects (no lossy rerendering) in bounded
page batches and publishes only fully staged files, without overwriting.
"""
from __future__ import annotations
from dataclasses import dataclass
from contextlib import contextmanager, ExitStack
from pathlib import Path
import hashlib, math, os, re, shutil, tempfile
import pymupdf as pdf
from engine import Cancelled, is_encrypted_pdf

def _cancel(cancel):
    if cancel(): raise Cancelled("Operazione annullata. Gli originali non sono stati modificati.")

def _stamp(path):
    st=Path(path).stat()
    return (st.st_size,st.st_mtime_ns,st.st_dev,st.st_ino)

@dataclass(frozen=True)
class Source:
    path: Path
    count: int
    stamp: tuple

@dataclass(frozen=True)
class PageRef:
    source: Source
    index: int

def load_source(path):
    path=Path(path).resolve(strict=True)
    if not path.is_file(): raise ValueError(f"Non è un file: {path.name}")
    stamp=_stamp(path)
    with pdf.open(path) as doc:
        if not doc.is_pdf or is_encrypted_pdf(doc) or len(doc)<1:
            raise ValueError(f"PDF non leggibile, vuoto o protetto: {path.name}")
        count=len(doc)
    if _stamp(path)!=stamp: raise RuntimeError(f"Sorgente cambiato: {path.name}")
    return Source(path,count,stamp)

def catalog(paths,cancel=lambda:False):
    pages=[]; sources={}
    for path in paths:
        _cancel(cancel)
        path=Path(path).resolve()
        src=sources.get(path)
        if src is None: src=sources[path]=load_source(path)
        pages.extend(PageRef(src,i) for i in range(src.count))
    return tuple(pages)

def check_source(src):
    if _stamp(src.path)!=src.stamp:
        raise RuntimeError(f"Il sorgente è cambiato: {src.path.name}. Ricaricalo nell'organizzatore.")

@contextmanager
def open_source(src):
    check_source(src)
    with pdf.open(src.path) as doc:
        if not doc.is_pdf or is_encrypted_pdf(doc) or len(doc)!=src.count:
            raise RuntimeError(f"Sorgente non più leggibile: {src.path.name}")
        yield doc
    check_source(src)

def _sources(pages):
    by_path={}
    for ref in pages:
        if not isinstance(ref,PageRef) or not 0<=ref.index<ref.source.count:
            raise ValueError("Riferimento pagina non valido.")
        if ref.source.path in by_path and by_path[ref.source.path]!=ref.source:
            raise RuntimeError("Lo stesso sorgente è stato caricato in versioni differenti. Ricaricalo.")
        by_path[ref.source.path]=ref.source
    return tuple(by_path.values())

def _fingerprint(src,cancel):
    check_source(src)
    digest=hashlib.sha256()
    with src.path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            _cancel(cancel);digest.update(block)
    check_source(src)
    return digest.digest()

def validate_indices(indices,n):
    ids=tuple(sorted(set(indices)))
    if any(not isinstance(i,int) or i<0 or i>=n for i in ids):
        raise ValueError("Selezione fuori intervallo.")
    return ids

def move_to(pages,indices,position):
    """Move selected rows as a block (original order), to final 0-based position."""
    selected=validate_indices(indices,len(pages))
    if not selected: return tuple(pages),()
    if not 0<=position<=len(pages)-len(selected): raise ValueError("Posizione di destinazione non valida.")
    chosen=set(selected); block=[pages[i] for i in selected]
    remaining=[p for i,p in enumerate(pages) if i not in chosen]
    return tuple(remaining[:position]+block+remaining[position:]),tuple(range(position,position+len(block)))

def move_boundary(pages,indices,boundary):
    """Drop at an insertion boundary in the original sequence (0..len)."""
    selected=validate_indices(indices,len(pages))
    if not 0<=boundary<=len(pages): raise ValueError("Destinazione non valida.")
    return move_to(pages,selected,boundary-sum(i<boundary for i in selected))

def split_every(pages,n):
    if not pages or not isinstance(n,int) or n<1: raise ValueError("Numero di pagine per parte non valido.")
    return tuple(tuple(pages[i:i+n]) for i in range(0,len(pages),n))

def split_after(pages,indices):
    if not pages: raise ValueError("Nessuna pagina.")
    end=tuple(i+1 for i in validate_indices(indices,len(pages)) if i+1<len(pages))
    start=(0,)+end; end=end+(len(pages),)
    return tuple(tuple(pages[a:b]) for a,b in zip(start,end))

class PageCollection:
    """Small, testable UI model. Undo applies only to the composition."""
    def __init__(self,pages=()):
        self.pages=tuple(pages);self.history=[]; self.selected=set();self.groups=()
    def change(self,pages,selection=()):
        pages=tuple(pages)
        if pages==self.pages:
            self.selected=set(selection);return
        self.history.append(self.pages)
        self.history=self.history[-10:]
        self.pages=pages; self.selected=set(selection); self.groups=()
    def append(self,pages):
        pages=tuple(pages)
        _sources(self.pages+pages)
        self.change(self.pages+pages)
    def select(self,indices): self.selected=set(validate_indices(indices,len(self.pages)))
    def remove(self):
        if not self.selected:return
        self.change(p for i,p in enumerate(self.pages) if i not in self.selected)
    def move(self,position):
        pages,selected=move_to(self.pages,self.selected,position); self.change(pages,selected)
    def drop(self,boundary):
        pages,selected=move_boundary(self.pages,self.selected,boundary);self.change(pages,selected)
    def undo(self):
        if self.history:
            self.pages=self.history.pop();self.selected=set();self.groups=()
    def selection(self):
        return tuple(self.pages[i] for i in sorted(self.selected))
    def set_groups(self,groups):
        self.groups=tuple(tuple(group) for group in groups)
        self.select(i for group in self.groups for i in group[1:])

def _pix(page,max_w,max_h,dpi=None,max_pixels=3_000_000):
    r=page.rect
    if r.width<=0 or r.height<=0: raise ValueError("Pagina con geometria non valida.")
    scale=min(max_w/r.width,max_h/r.height,math.sqrt(max_pixels/(r.width*r.height))*.995)
    if dpi:scale=min(scale,dpi/72)
    return page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False,annots=True)

def thumbnails(pages,max_w=100,max_h=78,cancel=lambda:False):
    """Yield (local index, PNG) with at most one source PDF open."""
    with ExitStack() as stack:
        current=None;doc=None
        for i,ref in enumerate(pages):
            _cancel(cancel)
            if ref.source!=current:
                stack.close();doc=stack.enter_context(open_source(ref.source));current=ref.source
            yield i,_pix(doc[ref.index],max_w,max_h).tobytes("png")

def _signature(page):
    # Interactive or annotated pages can differ in invisible behavior.
    # Do not recommend their deletion based on visual equivalence.
    if page.get_links() or page.first_annot is not None or page.first_widget is not None:
        return None
    pix=_pix(page,4096,4096,dpi=144)
    h=hashlib.sha256()
    h.update(repr((round(page.rect.width,3),round(page.rect.height,3),pix.width,pix.height)).encode())
    h.update(pix.samples)
    h.update(b"\x00TEXT\x00");h.update(page.get_text("text").encode("utf-8","replace"))
    return h.digest()

def find_duplicates(pages,progress=lambda *a:None,cancel=lambda:False):
    """Exact rendered RGB+text+geometry matches at bounded 144dpi.
    Not a byte-identity proof. No automatic deletion; keep review mandatory.
    """
    sources=_sources(pages); cache={}; buckets={};skipped=0
    before={s:_fingerprint(s,cancel) for s in sources}
    with ExitStack() as stack:
        current=None;doc=None
        for i,ref in enumerate(pages):
            _cancel(cancel)
            if ref not in cache:
                if ref.source!=current:
                    stack.close();doc=stack.enter_context(open_source(ref.source));current=ref.source
                cache[ref]=_signature(doc[ref.index])
            sig=cache[ref]
            if sig is None:skipped+=1
            else:buckets.setdefault(sig,[]).append(i)
            progress(i+1,len(pages),f"Confronto pagina {i+1}/{len(pages)}")
    for s in sources:
        if _fingerprint(s,cancel)!=before[s]:
            raise RuntimeError(f"Sorgente modificato durante il confronto: {s.path.name}")
    return tuple(tuple(group) for group in buckets.values() if len(group)>1),skipped

def split_targets(directory,prefix,count):
    # The prefix is a single basename, not a path (including Windows separators).
    prefix=prefix.strip()
    if not prefix or prefix in (".","..") or re.search(r'[<>:"/\\|?*\x00-\x1f]',prefix) or prefix.endswith((".", " ")):
        raise ValueError("Nome base non valido.")
    if prefix.casefold().endswith(".pdf"):prefix=prefix[:-4]
    if not prefix or not 1<=count:raise ValueError("Nome o numero di parti non valido.")
    width=max(3,len(str(count)))
    return tuple(Path(directory)/f"{prefix}_parte_{i:0{width}d}.pdf" for i in range(1,count+1))

def _publish(source,target,cancel):
    """Exclusive publication, including filesystems that forbid hardlinks."""
    _cancel(cancel)
    try:os.link(source,target)
    except FileExistsError:raise
    except OSError:
        created=False
        try:
            with target.open("xb") as dst:
                created=True
                with source.open("rb") as src:
                    while True:
                        _cancel(cancel)
                        block=src.read(1024*1024)
                        if not block:break
                        dst.write(block)
        except BaseException:
            if created:target.unlink(missing_ok=True)
            raise

def _write_pdf(pages,path,progress,cancel,batch):
    """Copy page objects in chunks. Existing image compression is retained."""
    for start in range(0,len(pages),batch):
        _cancel(cancel)
        portion=pages[start:start+batch]
        with pdf.open() as chunk,ExitStack() as opened:
            current=None;doc=None
            i=0
            while i<len(portion):
                _cancel(cancel)
                ref=portion[i]
                if ref.source!=current:
                    opened.close();doc=opened.enter_context(open_source(ref.source));current=ref.source
                j=i+1
                while j<len(portion) and portion[j].source==ref.source and portion[j].index==ref.index+(j-i):
                    j+=1
                # Preserve text, vector objects, images, visible annotations
                # and widgets; links may target deleted or reordered pages.
                chunk.insert_pdf(doc,from_page=ref.index,to_page=portion[j-1].index,
                                 links=False,annots=True,widgets=True)
                i=j;progress(start+i)
            if start==0:
                chunk.save(path,garbage=3,deflate=False)
            else:
                with pdf.open(path) as final:
                    final.insert_pdf(chunk,links=False,annots=True,widgets=True)
                    final.saveIncr()
        _cancel(cancel)
    with pdf.open(path) as result:
        if len(result)!=len(pages):raise RuntimeError("Numero di pagine esportato non valido.")

def export(groups,targets,progress=lambda *a:None,cancel=lambda:False,batch=12):
    """Stage all parts then exclusively publish. On orderly failure roll back
    outputs created by this invocation; never delete existing user files.
    """
    groups=tuple(tuple(group) for group in groups)
    raw_paths=tuple(Path(p) for p in targets)
    if any(p.is_symlink() for p in raw_paths):raise FileExistsError("La destinazione è un collegamento simbolico già esistente.")
    paths=tuple(p.resolve() for p in raw_paths)
    if not groups or len(groups)!=len(paths) or any(not g for g in groups):
        raise ValueError("Nessuna pagina o destinazione non valida.")
    if not isinstance(batch,int) or not 1<=batch<=100:raise ValueError("Lotto non valido.")
    sources=_sources(ref for group in groups for ref in group)
    if len(set(paths))!=len(paths):raise ValueError("Destinazioni duplicate.")
    source_paths={s.path for s in sources}
    for path in paths:
        if path.suffix.casefold()!=".pdf":raise ValueError("La destinazione deve avere estensione .pdf.")
        if path in source_paths or path.exists():raise FileExistsError(f"Destinazione già esistente: {path.name}")
        if not path.parent.is_dir():raise ValueError(f"Cartella non disponibile: {path.parent}")
    total=sum(map(len,groups));completed=0;published=[]
    with ExitStack() as stack:
        dirs={}
        for path in paths:
            if path.parent not in dirs:dirs[path.parent]=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".pdfpulito-organizer-",dir=path.parent)))
        before={}
        for src in sources:
            progress(0,total,f"Verifica sorgente: {src.path.name}")
            before[src]=_fingerprint(src,cancel)
        staged=[]
        for i,(group,path) in enumerate(zip(groups,paths)):
            temp=dirs[path.parent]/f"part-{i:08d}.pdf"
            _write_pdf(group,temp,lambda n:progress(completed+n,total,f"Composizione {completed+n}/{total}"),cancel,batch)
            staged.append(temp);completed+=len(group)
        for src in sources:
            progress(total,total,f"Verifica finale: {src.path.name}")
            if _fingerprint(src,cancel)!=before[src]:raise RuntimeError(f"Sorgente modificato: {src.path.name}")
        _cancel(cancel)
        try:
            for temp,path in zip(staged,paths):
                _publish(temp,path,cancel);published.append((path,_stamp(path)))
            _cancel(cancel)
        except BaseException:
            # Delete only the unchanged outputs that this invocation created.
            for path,stamp in published:
                try:
                    if _stamp(path)==stamp:path.unlink()
                except OSError:pass
            raise
    return {"files":len(paths),"pages":total,"bytes":sum(p.stat().st_size for p in paths)}
