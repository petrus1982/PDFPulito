"""Offline positional comparison and bounded-memory PDF/image conversions."""
from __future__ import annotations
from dataclasses import dataclass,asdict
from pathlib import Path
import math,tempfile,hashlib,json
import numpy as np
from PIL import Image,ImageOps
import pymupdf as pdf
from archive_security import (inspect_input,opened,digest,check_input,_verify_source,
    destination,image_for_page,add_image_page,_append,_ensure_pages)
from organizer import _cancel,_publish,_stamp

@dataclass(frozen=True)
class Difference:
    page:int
    status:str
    different_pixels_pct:float|None
    text_changed:bool|None
    size_changed:bool|None

def _pair(a,b,dpi):
    # Same physical scale, no stretching. Extra white area is considered part
    # of the comparison canvas; page-size differences are also flagged.
    w=max(a.rect.width,b.rect.width);h=max(a.rect.height,b.rect.height)
    if not (math.isfinite(w*h) and w>0 and h>0):raise ValueError("Dimensione pagina non valida.")
    scale=min(dpi/72,math.sqrt(2_000_000/(w*h))*.98)
    sz=(math.ceil(w*scale)+2,math.ceil(h*scale)+2)
    result=[]
    for p in (a,b):
        pix=p.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False,annots=True)
        im=Image.new("RGB",sz,"white");im.paste(Image.frombytes("RGB",(pix.width,pix.height),pix.samples))
        result.append(im)
    return result

def _difference(a,b,threshold):
    return np.max(np.abs(np.asarray(a,dtype=np.int16)-np.asarray(b,dtype=np.int16)),axis=2)>threshold

def compare_pdfs(a,b,*,dpi=100,threshold=15,password_a=None,password_b=None,progress=lambda *a:None,cancel=lambda:False):
    if type(dpi)is not int or not 72<=dpi<=150 or type(threshold)is not int or not 0<=threshold<=100:raise ValueError("Confronto: 72–150 dpi, soglia 0–100.")
    sa=inspect_input(a,password_a);sb=inspect_input(b,password_b)
    ha=digest(sa,cancel);hb=digest(sb,cancel)
    rows=[]
    with opened(sa.path,password_a,owner=True) as da,opened(sb.path,password_b,owner=True) as db:
        total=max(len(da),len(db))
        for i in range(total):
            _cancel(cancel)
            if i>=len(da):row=Difference(i+1,"Solo B",None,None,None)
            elif i>=len(db):row=Difference(i+1,"Solo A",None,None,None)
            else:
                p,q=da[i],db[i]
                sizes=abs(p.rect.width-q.rect.width)>.05 or abs(p.rect.height-q.rect.height)>.05
                # Normalize whitespace only. Hidden/extracted layers are
                # compared too; images without OCR have no extractable text.
                txt=" ".join(p.get_text().split())!=" ".join(q.get_text().split())
                im1,im2=_pair(p,q,dpi);different=float(_difference(im1,im2,threshold).mean()*100)
                row=Difference(i+1,"Diversa" if sizes or txt or different>0 else "Uguale alla soglia",round(different,6),txt,sizes)
                del im1,im2
            rows.append(row);progress(i+1,total,"Confronto pagina per pagina")
            pdf.TOOLS.store_shrink(100)
    _verify_source(sa,ha,cancel);_verify_source(sb,hb,cancel)
    return {"pages_a":sa.pages,"pages_b":sb.pages,"dpi":dpi,"threshold":threshold,"different_pages":sum(r.status!="Uguale alla soglia" for r in rows),"rows":[asdict(r) for r in rows]}

def comparison_preview(a,b,index,*,dpi=100,threshold=15,password_a=None,password_b=None):
    if type(index)is not int or index<0:raise ValueError("Pagina non valida.")
    if type(dpi)is not int or not 72<=dpi<=150 or type(threshold)is not int or not 0<=threshold<=100:raise ValueError("Valori confronto non validi.")
    sa=inspect_input(a,password_a);sb=inspect_input(b,password_b)
    with opened(sa.path,password_a,owner=True) as da,opened(sb.path,password_b,owner=True) as db:
        if index>=min(len(da),len(db)):raise ValueError("La pagina non esiste in entrambi i PDF.")
        left,right=_pair(da[index],db[index],dpi)
        mask=_difference(left,right,threshold)
        overlay=np.asarray(right).copy();overlay[mask]=[240,25,55]
        result=left,right,Image.fromarray(overlay)
    check_input(sa);check_input(sb);return result

def save_comparison(report,target,cancel=lambda:False):
    target=destination(target,suffix=".json")
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-compare-",dir=target.parent) as tmp:
        stage=Path(tmp)/"report.json"
        stage.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
        _publish(stage,target,cancel)

FORMATS={"PNG":(".png","PNG"),"JPEG":(".jpg","JPEG"),"TIFF":(".tif","TIFF")}
def pdf_to_images(source,folder,*,format="PNG",dpi=300,quality=95,password=None,pages="tutte",progress=lambda *a:None,cancel=lambda:False):
    from engine import parse_ranges
    if format not in FORMATS:raise ValueError("Formato immagine non valido.")
    if type(quality)is not int or not 1<=quality<=100:raise ValueError("Qualità JPEG: 1–100.")
    src=inspect_input(source,password);folder=Path(folder).resolve(strict=True)
    if not folder.is_dir():raise ValueError("Seleziona una cartella esistente.")
    selected=parse_ranges(pages,src.pages,all_allowed=True);indices=sorted(selected) if selected is not None else list(range(src.pages))
    if not indices:raise ValueError("Nessuna pagina selezionata.")
    ext,fmt=FORMATS[format];names=[folder/(src.path.stem+f"-p{i+1:0{max(4,len(str(src.pages)))}d}"+ext) for i in indices]
    if any(n.exists() or n.is_symlink() for n in names):raise FileExistsError("Esistono già immagini con questi nomi. Scegli un'altra cartella.")
    before=digest(src,cancel);created=[];total=len(indices);reduced=0
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-images-",dir=folder) as tmp:
        temp=Path(tmp)
        with opened(src.path,password,owner=True) as d:
            for n,(index,target) in enumerate(zip(indices,names),1):
                _cancel(cancel);im,actual=image_for_page(d[index],dpi);reduced+=actual<dpi-.1
                stage=temp/target.name
                options={"dpi":(actual,actual)}
                if fmt=="JPEG":options.update(quality=quality,subsampling=0)
                if fmt=="TIFF":options["compression"]="tiff_lzw"
                im.save(stage,fmt,**options)
                with Image.open(stage) as check:check.verify()
                del im;progress(n,total,"Conversione in "+format);pdf.TOOLS.store_shrink(100)
        _verify_source(src,before,cancel)
        try:
            for target in names:
                _publish(temp/target.name,target,cancel);created.append((target,_stamp(target)))
        except BaseException:
            for path,stamp in created:
                try:
                    if _stamp(path)==stamp:path.unlink()
                except OSError:pass
            raise
    return {"images":total,"format":format,"reduced_dpi_pages":int(reduced),"folder":str(folder)}

def _hash_file(path,stamp,cancel):
    if _stamp(path)!=stamp:raise RuntimeError("Immagine sorgente modificata.")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):_cancel(cancel);h.update(chunk)
    if _stamp(path)!=stamp:raise RuntimeError("Immagine sorgente modificata.")
    return h.digest()

def images_to_pdf(sources,target,*,dpi=300,progress=lambda *a:None,cancel=lambda:False):
    if type(dpi)is not int or not 72<=dpi<=600:raise ValueError("Risoluzione: da 72 a 600 dpi.")
    sources=[Path(s).resolve(strict=True) for s in sources]
    if not sources:raise ValueError("Aggiungi almeno un'immagine.")
    target=destination(target);info=[]
    for path in sources:
        _cancel(cancel);stamp=_stamp(path);h=_hash_file(path,stamp,cancel)
        with Image.open(path) as im:
            if im.format not in ("PNG","JPEG","TIFF"):raise ValueError("Sono accettati solo JPEG, PNG e TIFF.")
            n=getattr(im,"n_frames",1)
            if not 1<=n<=10000:raise ValueError("Numero fotogrammi non valido.")
        info.append((path,stamp,h,n))
    total=sum(x[3] for x in info)
    if total>100000:raise ValueError("Troppe pagine.")
    done=0
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-import-",dir=target.parent) as tmp:
        stage=Path(tmp)/"images.pdf"
        for path,stamp,h,n in info:
            with Image.open(path) as im:
                for index in range(n):
                    _cancel(cancel);im.seek(index)
                    if im.width*im.height>50_000_000:raise ValueError("Immagine oltre 50 megapixel; ridimensionala prima di importarla.")
                    oriented=ImageOps.exif_transpose(im)
                    if "A" in oriented.getbands() or "transparency" in oriented.info:
                        rgba=oriented.convert("RGBA");rgb=Image.new("RGB",rgba.size,"white");rgb.paste(rgba,mask=rgba.getchannel("A"))
                    else:rgb=oriented.convert("RGB")
                    # Reconstruct only pixels; remove metadata and original encoded bytes.
                    rgb.info.clear()
                    with pdf.open() as chunk:
                        add_image_page(chunk,rgb,rgb.width*72/dpi,rgb.height*72/dpi)
                        _append(chunk,stage,done)
                    del rgb,oriented
                    done+=1;progress(done,total,"Importazione immagini in PDF");pdf.TOOLS.store_shrink(100)
        for path,stamp,h,n in info:
            if _hash_file(path,stamp,cancel)!=h:raise RuntimeError("Immagine sorgente modificata.")
        _ensure_pages(stage,total);_publish(stage,target,cancel)
    return {"pages":total,"bytes":target.stat().st_size,"dpi":dpi}
