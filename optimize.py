"""Offline geometry, compression and folder processing without rasterizing pages.

Only the preview and whitespace detection render images. Optional lossy
compression rewrites PDF image objects, not the page as a whole.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import math, os, tempfile
import numpy as np
from PIL import Image, ImageDraw
import pymupdf as pdf
from engine import parse_ranges, Cancelled, is_encrypted_pdf
from organizer import load_source, open_source, _fingerprint, _publish, _cancel
from restoration import MM_TO_PT

PAPER={"A0":(841,1189),"A1":(594,841),"A2":(420,594),"A3":(297,420),"A4":(210,297),"A5":(148,210),"A6":(105,148)}

@dataclass(frozen=True)
class Options:
    compression:str="Senza perdita"
    quality:int=85
    dpi:int=200
    crop:str="Nessuno"
    padding_mm:float=5.0
    left_mm:float=0.0
    top_mm:float=0.0
    right_mm:float=0.0
    bottom_mm:float=0.0
    paper:str="Originale"
    width_mm:float=210.0
    height_mm:float=297.0
    orientation:str="Auto"
    margin_mm:float=5.0
    pages:str="tutte"
    def validate(self,*,for_preview=False):
        if self.compression not in ("Nessuna","Senza perdita","Immagini JPEG"):
            raise ValueError("Compressione non valida.")
        if type(self.quality) is not int or not 40<=self.quality<=95 or type(self.dpi) is not int or not 72<=self.dpi<=600:
            raise ValueError("Qualità JPEG 40–95 e risoluzione 72–600 dpi.")
        if self.crop not in ("Nessuno","Automatico","Manuale"):raise ValueError("Ritaglio non valido.")
        if self.paper not in ("Originale","Personalizzato",*PAPER) or self.orientation not in ("Auto","Verticale","Orizzontale"):
            raise ValueError("Formato o orientamento non valido.")
        for n in (self.padding_mm,self.left_mm,self.top_mm,self.right_mm,self.bottom_mm,self.margin_mm):
            if type(n) not in (int,float) or not math.isfinite(n) or not 0<=n<=1000:raise ValueError("Margini non validi: 0–1000 mm.")
        for n in (self.width_mm,self.height_mm):
            if type(n) not in (int,float) or not math.isfinite(n) or not 10<=n<=2000:raise ValueError("Formato personalizzato: 10–2000 mm.")
        if not isinstance(self.pages,str) or len(self.pages)>10000:raise ValueError("Intervalli non validi.")
        if not for_preview and self.crop=="Manuale" and not any((self.left_mm,self.top_mm,self.right_mm,self.bottom_mm)):raise ValueError("Indica almeno un margine da ritagliare.")
        if self.paper!="Originale":
            a,b=(self.width_mm,self.height_mm) if self.paper=="Personalizzato" else PAPER[self.paper]
            if 2*self.margin_mm>=min(a,b):raise ValueError("Margine di uscita troppo grande.")
        if not for_preview and self.compression=="Nessuna" and self.crop=="Nessuno" and self.paper=="Originale":raise ValueError("Seleziona almeno un'operazione.")

PRESETS={
    "Compressione conservativa":Options(),
    "Archivio compatto":Options(compression="Immagini JPEG",quality=85,dpi=200),
    "Invio e-mail":Options(compression="Immagini JPEG",quality=65,dpi=125),
    "Scansioni da stampare":Options(compression="Immagini JPEG",quality=92,dpi=300,crop="Automatico",paper="A4"),
    "Solo ritaglio automatico":Options(compression="Nessuna",crop="Automatico"),
}
def discover(folder,recursive=False,cancel=lambda:False):
    """Snapshot PDF paths; do not follow directory or file symlinks, skip work dirs."""
    folder=Path(folder).resolve(strict=True)
    if not folder.is_dir():raise ValueError("Cartella non valida.")
    result=[]
    def onerror(exc):raise exc
    for root,dirs,files in os.walk(folder,followlinks=False,onerror=onerror):
        _cancel(cancel)
        dirs[:]=sorted(d for d in dirs if recursive and not d.startswith(".") and not (Path(root)/d).is_symlink())
        for name in sorted(files,key=str.casefold):
            _cancel(cancel)
            p=Path(root)/name
            if not name.startswith(".") and p.suffix.casefold()==".pdf" and p.is_file() and not p.is_symlink():result.append(p.resolve())
    return tuple(result)

def plan_batch(paths,directory,suffix="_ottimizzato"):
    directory=Path(directory).resolve(strict=True)
    if not directory.is_dir():raise ValueError("Scegli una cartella di destinazione.")
    paths=tuple(dict.fromkeys(Path(p).resolve(strict=True) for p in paths))
    if not paths:raise ValueError("Aggiungi almeno un PDF.")
    reserved={str(p).casefold() for p in paths};jobs=[]
    for src in paths:
        n=1
        while True:
            name=src.stem+suffix+(f"_{n}" if n>1 else "")+".pdf"
            out=directory/name
            key=str(out).casefold()
            if key not in reserved and not out.exists() and not out.is_symlink():break
            n+=1
        reserved.add(key);jobs.append((src,out))
    return tuple(jobs)

def _thumbnail(page,max_pixels=1_800_000,dpi=144):
    w,h=page.rect.width,page.rect.height
    if w<=0 or h<=0:raise ValueError("Pagina non valida.")
    scale=min(dpi/72,math.sqrt(max_pixels/(w*h))*.99)
    p=page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False,annots=True)
    return Image.frombytes("RGB",(p.width,p.height),p.samples)

def crop_rect(page,o,im=None):
    """Displayed-page coordinates, converted to physical points."""
    r=page.rect
    if o.crop=="Nessuno":return pdf.Rect(r)
    if o.crop=="Manuale":
        margins=[x*MM_TO_PT for x in (o.left_mm,o.top_mm,o.right_mm,o.bottom_mm)]
        rect=pdf.Rect(r.x0+margins[0],r.y0+margins[1],r.x1-margins[2],r.y1-margins[3])
        if rect.width<5*MM_TO_PT or rect.height<5*MM_TO_PT:raise ValueError("Il ritaglio lascia meno di 5 mm di pagina.")
        return rect
    if im is None:im=_thumbnail(page)
    # Include any pixel with a channel below 250: designed for light margins;
    # all-white or nearly-white pages remain untouched. Padding protects edges.
    a=np.asarray(im)
    mask=np.min(a,axis=2)<250
    ys=np.flatnonzero(mask.any(axis=1));xs=np.flatnonzero(mask.any(axis=0))
    if not len(xs) or not len(ys):return pdf.Rect(r)
    # Expand to include digital text boxes (including very pale text).
    sx=r.width/im.width;sy=r.height/im.height
    content=pdf.Rect(xs[0]*sx,ys[0]*sy,(xs[-1]+1)*sx,(ys[-1]+1)*sy)
    for word in page.get_text("words"):
        box=pdf.Rect(word[:4])*page.rotation_matrix
        box &= r
        if not box.is_empty:content|=box
    padding=o.padding_mm*MM_TO_PT
    rect=pdf.Rect(content.x0-padding,content.y0-padding,content.x1+padding,content.y1+padding)&r
    if rect.width<5*MM_TO_PT or rect.height<5*MM_TO_PT:return pdf.Rect(r)
    return rect

def apply_crop(page,rect):
    if rect==page.rect:return False
    # CropBox is in unrotated page coordinates relative to the MediaBox.
    unrotated=rect*page.derotation_matrix + pdf.Rect(page.cropbox_position,page.cropbox_position)
    page.set_cropbox(unrotated)
    return True

def dimensions(w,h,o):
    if o.paper=="Originale":return w,h,pdf.Rect(0,0,w,h)
    a,b=(o.width_mm,o.height_mm) if o.paper=="Personalizzato" else PAPER[o.paper]
    lo,hi=sorted((a,b))
    tw,th=(hi,lo) if o.orientation=="Orizzontale" or (o.orientation=="Auto" and w>h) else (lo,hi)
    tw*=MM_TO_PT;th*=MM_TO_PT;m=o.margin_mm*MM_TO_PT
    s=min((tw-2*m)/w,(th-2*m)/h)
    fw,fh=w*s,h*s
    return tw,th,pdf.Rect((tw-fw)/2,(th-fh)/2,(tw+fw)/2,(th+fh)/2)

def _selected(o,total):
    return parse_ranges(o.pages,total,all_allowed=True)

def preview(path,index,o):
    o.validate(for_preview=True)
    with pdf.open(path) as d:
        if not d.is_pdf or is_encrypted_pdf(d):raise ValueError("PDF non leggibile o protetto.")
        if not 0<=index<len(d):raise ValueError(f"Pagina fuori intervallo (1–{len(d)}).")
        selected=_selected(o,len(d));p=d[index];r=p.rect
        im=_thumbnail(p)
        # Reuse the same analysis thumbnail as export.
        rect=crop_rect(p,o,im) if selected is None or index in selected else pdf.Rect(r)
        box=(rect.x0/r.width*im.width,rect.y0/r.height*im.height,rect.x1/r.width*im.width,rect.y1/r.height*im.height)
        annotated=im.copy();draw=ImageDraw.Draw(annotated);draw.rectangle(box,outline="#007e76",width=max(2,im.width//300))
        # Display after crop and centered on the selected paper format.
        after=im.crop(tuple(round(v) for v in box))
        if selected is None or index in selected:tw,th,dst=dimensions(rect.width,rect.height,o)
        else:tw,th,dst=rect.width,rect.height,pdf.Rect(0,0,rect.width,rect.height)
        scale=min(144/72,math.sqrt(1_800_000/(tw*th))*.99)
        if o.paper!="Originale" and (selected is None or index in selected):
            after=after.resize((max(1,round(dst.width*scale)),max(1,round(dst.height*scale))),Image.Resampling.LANCZOS)
            sheet=Image.new("RGB",(max(1,round(tw*scale)),max(1,round(th*scale))),"white")
            sheet.paste(after,(round(dst.x0*scale),round(dst.y0*scale)));after=sheet
        note=f"Pagina {index+1}/{len(d)} · {r.width/MM_TO_PT:.1f}×{r.height/MM_TO_PT:.1f} → {tw/MM_TO_PT:.1f}×{th/MM_TO_PT:.1f} mm"
        if selected is not None and index not in selected:note+=" · non selezionata per geometria"
        return annotated,after,(r.width/MM_TO_PT,r.height/MM_TO_PT),note

def _save(doc,path,compress):
    # No deduplication pass over potentially huge image streams; compress
    # uncompressed streams without resampling in the lossless mode.
    doc.save(path,garbage=2 if compress else 0,deflate=compress,
             deflate_images=compress,deflate_fonts=compress,use_objstms=int(compress))

def _reformat(source,target,o,selected,progress,cancel):
    """Work page batches on disk; format selected pages without flattening text."""
    formatted=0
    for start in range(0,len(source),8):
        _cancel(cancel)
        with pdf.open() as chunk:
            for i in range(start,min(start+8,len(source))):
                _cancel(cancel)
                p=source[i]
                if selected is not None and i not in selected:
                    chunk.insert_pdf(source,from_page=i,to_page=i,links=False,annots=True,widgets=True)
                else:
                    with pdf.open() as tmp:
                        tmp.insert_pdf(source,from_page=i,to_page=i,links=False,annots=True,widgets=True)
                        tmp.bake(annots=True,widgets=True)
                        pg=tmp[0]
                        if pg.rotation:pg.remove_rotation()
                        tw,th,dst=dimensions(pg.rect.width,pg.rect.height,o)
                        out=chunk.new_page(width=tw,height=th)
                        if pg.get_contents():out.show_pdf_page(dst,tmp,0,keep_proportion=False)
                    formatted+=1
                progress(i+1,len(source),"Uniformazione formato")
            if start==0:_save(chunk,target,False)
            else:
                with pdf.open(target) as final:
                    final.insert_pdf(chunk,links=False,annots=True,widgets=True)
                    final.saveIncr()
    return formatted

def optimize(source,target,o,progress=lambda *args:None,cancel=lambda:False):
    o.validate();src=load_source(source);target=Path(target)
    if target.is_symlink() or target.exists():raise FileExistsError(f"Destinazione esistente: {target.name}")
    target=target.resolve()
    if target.suffix.casefold()!=".pdf" or target==src.path or not target.parent.is_dir():raise ValueError("Destinazione non valida.")
    phases=int(o.crop!="Nessuno")+int(o.paper!="Originale")+int(o.compression!="Nessuna")
    total_steps=src.count*phases
    progress(0,total_steps,"Verifica sorgente SHA-256")
    before=_fingerprint(src,cancel);cropped=formatted=0
    phase=0
    def report_phase(n,total,msg):progress(phase*src.count+n*src.count/max(total,1),total_steps,msg)
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-opt-",dir=target.parent) as temp:
        tmp=Path(temp);geometry=tmp/"geometry.pdf";final=tmp/"final.pdf"
        with open_source(src) as doc:
            if doc.get_sigflags()>0:raise ValueError("PDF con campi firma digitale: usa una copia non firmata.")
            selected=_selected(o,len(doc))
            if o.crop!="Nessuno":
                for i,p in enumerate(doc):
                    _cancel(cancel)
                    if selected is None or i in selected:cropped+=int(apply_crop(p,crop_rect(p,o)))
                    report_phase(i+1,len(doc),"Analisi e ritaglio")
                phase+=1
            if o.paper!="Originale":
                formatted=_reformat(doc,geometry,o,selected,report_phase,cancel);phase+=1
            elif o.crop!="Nessuno":_save(doc,geometry,False)
        base=geometry if geometry.exists() else src.path
        _cancel(cancel)
        if o.compression!="Nessuna":
            report_phase(0,src.count,"Compressione immagini / oggetti PDF (attendere)")
            with pdf.open(base) as doc:
                if o.compression=="Immagini JPEG":
                    # Native object rewriting retains searchable text and vectors.
                    # Skip bitonal images and convert eligible RGB/gray images only.
                    doc.rewrite_images(dpi_threshold=o.dpi+max(15,o.dpi//10),
                                       dpi_target=o.dpi,quality=o.quality,bitonal=False)
                _cancel(cancel)
                _save(doc,final,True)
            _cancel(cancel)
            # If compression makes the result larger, retain the uncompressed
            # geometry (or exact original bytes). Never promise a fixed reduction.
            if final.stat().st_size>base.stat().st_size:
                final.unlink()
                if base==src.path:
                    # Do not publish a hardlink to the original, even when
                    # the compressor cannot shrink it. Use a distinct inode.
                    with base.open("rb") as f,final.open("xb") as dst:
                        for block in iter(lambda:f.read(1024*1024),b""):
                            _cancel(cancel);dst.write(block)
                else:final=base
        else:final=base
        with pdf.open(final) as check:
            if not check.is_pdf or is_encrypted_pdf(check) or len(check)!=src.count:raise RuntimeError("Verifica del risultato fallita.")
            for p in check:
                if p.rect.is_empty:raise RuntimeError("Geometria finale non valida.")
        progress(total_steps,total_steps,"Verifica finale sorgente e salvataggio")
        if _fingerprint(src,cancel)!=before:raise RuntimeError("Il sorgente è cambiato durante il lavoro.")
        _publish(final,target,cancel)
    return {"source":str(src.path),"output":str(target),"pages":src.count,"cropped":cropped,"formatted":formatted,"input_bytes":src.stamp[0],"output_bytes":target.stat().st_size}

def run_batch(jobs,o,progress=lambda *args:None,cancel=lambda:False,on_result=lambda *args:None):
    """Independent document transactions; completed outputs survive interruption."""
    o.validate();results=[];errors=[]
    for i,(src,out) in enumerate(jobs):
        if cancel():break
        try:
            def update(n,total,msg):progress(i+min(n/max(total,1),.98),len(jobs),f"{i+1}/{len(jobs)} · {Path(src).name} · {msg}")
            report=optimize(src,out,o,update,cancel)
            results.append(report);on_result("ok",report)
        except Cancelled:break
        except Exception as exc:
            error={"source":str(src),"error":str(exc)}
            errors.append(error);on_result("error",error)
        progress(i+1,len(jobs),f"{i+1}/{len(jobs)} file")
    return {"results":results,"errors":errors,"cancelled":bool(cancel())}
