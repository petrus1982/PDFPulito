"""PDFPulito: bounded-memory scan cleaning and resumable PDF processing."""
from __future__ import annotations
import dataclasses, hashlib, io, json, math, os, re, shutil
from pathlib import Path
from typing import Callable
import pymupdf as pdf
import numpy as np
from PIL import Image, ImageFilter, ImageOps
from restoration import dark_border_box, suppress_shadows, remove_isolated_spots, fit_geometry, formatted_preview, MM_TO_PT

@dataclasses.dataclass(frozen=True)
class Settings:
    dpi: int = 300
    mode: str = "color"
    clean: int = 45
    contrast: int = 10
    sharpen: int = 25
    whiten: int = 0
    despeckle: bool = False
    deskew: bool = False
    auto_rotate: bool = False
    crop: bool = False
    border_crop: bool = False
    shadow: int = 0
    spot_remove: bool = False
    paper_size: str = "Originale"
    format_orientation: str = "Verticale"
    margin_mm: int = 5
    blank: bool = False
    preserve_text: bool = True
    ocr: bool = False
    ocr_enhance: bool = True  # recognition only; never alters the visible raster
    language: str = "ita"
    quality: int = 92
    max_pixels: int = 20_000_000

    def validate(self):
        if type(self.ocr_enhance) is not bool: raise ValueError("Impostazione OCR non valida.")
        if not 72 <= self.dpi <= 600 or self.mode not in ("color", "gray", "bw"):
            raise ValueError("Risoluzione o modalità non valida.")
        if any(not 0 <= v <= 100 for v in (self.clean,self.contrast,self.sharpen,self.whiten,self.shadow)):
            raise ValueError("Intensità non valida.")
        if not 50 <= self.quality <= 100 or not 1_000_000 <= self.max_pixels <= 50_000_000:
            raise ValueError("Qualità o limite pixel non valido.")
        if self.paper_size not in ("Originale","A3","A4","A5") or self.format_orientation not in ("Verticale","Orizzontale","Auto"):
            raise ValueError("Formato o orientamento di destinazione non valido.")
        if not isinstance(self.margin_mm,int) or not 0 <= self.margin_mm <= 30:
            raise ValueError("Margini non validi: 0–30 mm.")
        if not self.language or not all(c.isalnum() or c in "_+" for c in self.language):
            raise ValueError("Lingua OCR non valida.")

class Cancelled(Exception): pass

def is_encrypted_pdf(doc):
    """Treat an empty user password with an owner password as protected too."""
    return bool(doc.needs_pass or (doc.is_pdf and doc.xref_get_key(-1,"Encrypt")[0] not in ("none","null")))


def parse_ranges(value, total, *, all_allowed=False):
    """Return zero-based indices, or None for all. Reject ambiguous input."""
    value=value.strip().lower()
    if all_allowed and value in ("", "tutte", "all"): return None
    if value in ("", "nessuna", "none"): return set()
    indices=set()
    for part in value.split(","):
        match=re.fullmatch(r"\s*([0-9]{1,9})\s*(?:-\s*([0-9]{1,9})\s*)?",part)
        if not match:
            raise ValueError("Intervalli non validi: usa numeri e trattini, es. 1,3-5.")
        first=int(match[1]); last=int(match[2] or match[1])
        if first<1 or last<first or last>total:
            raise ValueError(f"Intervallo fuori limite: {part.strip()}. Pagine disponibili: 1–{total}.")
        indices.update(range(first-1,last))
    return indices

@dataclasses.dataclass(frozen=True)
class PagePlan:
    clean: str = "tutte"
    delete: str = ""
    rotations: str = ""  # one-based page:clockwise degrees, e.g. 2:90,4:180
    def rotation_map(self,total):
        result={}
        if not self.rotations.strip(): return result
        for part in self.rotations.split(","):
            match=re.fullmatch(r"\s*([0-9]{1,9})\s*:\s*(0|90|180|270)\s*",part)
            if not match:
                raise ValueError("Rotazione non valida: usa pagina:gradi (0,90,180,270).")
            index=int(match[1])-1
            if index<0 or index>=total or index in result:
                raise ValueError(f"Pagina di rotazione fuori limite o duplicata: {part.strip()}.")
            result[index]=int(match[2])
        return result
    def resolve(self,total):
        selected=parse_ranges(self.clean,total,all_allowed=True)
        deleted=parse_ranges(self.delete,total)
        if len(deleted)==total: raise ValueError("Non è possibile eliminare tutte le pagine.")
        self.rotation_map(total)
        return selected,deleted


# MuPDF's built-in Tesseract C++ engine needs only traineddata files.
# These official tessdata_fast files are distributed with the application.
BUNDLED_MODELS = {
    "ita": "b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827",
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
}

def check_ocr(s):
    """Locate a complete model directory, with bundled languages preferred."""
    languages=s.language.split("+")
    if any(not re.fullmatch(r"[a-z0-9_]+",lang) for lang in languages):
        raise ValueError("Codici lingua OCR non validi.")
    bundled=Path(__file__).resolve().parent/"tessdata"
    candidates=[bundled]
    if os.environ.get("TESSDATA_PREFIX"):
        candidates.append(Path(os.environ["TESSDATA_PREFIX"]).expanduser())
    for directory in candidates:
        if all((directory/(lang+".traineddata")).is_file() for lang in languages):
            if directory==bundled:
                for lang in set(languages):
                    expected=BUNDLED_MODELS.get(lang)
                    if expected:
                        with (directory/(lang+".traineddata")).open("rb") as f:
                            actual=hashlib.file_digest(f,"sha256").hexdigest()
                        if actual!=expected:
                            raise RuntimeError(f"Modello OCR {lang} danneggiato. Estrai nuovamente il pacchetto completo.")
            return str(directory.resolve())
    raise RuntimeError("Modelli OCR mancanti: "+", ".join(languages)+". Italiano e inglese sono inclusi; per altre lingue indica la cartella tessdata tramite TESSDATA_PREFIX.")

def ocr_pdf(im,dpi,s,tessdata):
    """Return a one-page searchable PDF, entirely offline, no child process."""
    # The OCR interface expects RGB without transparency; converting gray/1-bit
    # images here preserves their appearance and avoids an empty text layer.
    if im.mode!="RGB":
        im=im.convert("RGB")
    pix=pdf.Pixmap(pdf.csRGB,im.width,im.height,im.tobytes(),False)
    dpi_int=max(1,round(dpi))
    pix.set_dpi(dpi_int,dpi_int)
    try:
        return pix.pdfocr_tobytes(compress=True,language=s.language,tessdata=tessdata)
    except Exception as e:
        raise RuntimeError(f"OCR integrato ({s.language}): {e}") from e

def ocr_probe(im):
    """Recognition-only grayscale with conservative local illumination flattening.
    Same dimensions as the displayed image so native text boxes remain aligned.
    """
    gray=ImageOps.grayscale(im)
    preview=gray.copy();preview.thumbnail((384,384),Image.Resampling.LANCZOS)
    hist=preview.histogram();count=sum(hist)
    if not count or sum(hist[:235])<count*.001:return gray
    bg=preview.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(8)).resize(gray.size,Image.Resampling.BILINEAR)
    out=Image.new("L",gray.size)
    for y in range(0,gray.height,256):
        box=(0,y,gray.width,min(gray.height,y+256))
        p=np.asarray(gray.crop(box),dtype=np.float32)
        b=np.asarray(bg.crop(box),dtype=np.float32)
        block=np.clip(p*(255/np.maximum(b,100)),0,255)
        out.paste(Image.fromarray(block.astype(np.uint8)),(0,y))
    return ImageOps.autocontrast(out,cutoff=.3)


def encoded_image(im,s):
    stream=io.BytesIO()
    if im.mode=="1" or s.quality==100:im.save(stream,"PNG")
    else:im.save(stream,"JPEG",quality=s.quality,subsampling=0)
    return stream.getvalue()


def searchable_ocr_pdf(im,dpi,s,tessdata):
    """OCR the enhanced or original raster, then restore its visible image.
    Native OCR positions, fonts and invisible text are preserved. JPEG quality
    also applies to OCR output; PNG remains lossless at quality 100.
    """
    probe=ocr_probe(im) if s.ocr_enhance else im
    with pdf.open("pdf",ocr_pdf(probe,dpi,s,tessdata)) as native:
        page=native[0];images=page.get_images(full=True)
        if len(images)!=1 or images[0][2:4]!=(im.width,im.height):
            raise RuntimeError("Struttura OCR inattesa: impossibile conservare l’immagine.")
        page.replace_image(images[0][0],stream=encoded_image(im,s))
        page.clean_contents(sanitize=True)
        return native.tobytes(garbage=4,deflate=True)


def page_image(page, s, preview=False):
    rect = page.rect
    if rect.width <= 0 or rect.height <= 0: raise ValueError("Pagina non valida.")
    target = min(s.dpi, 110) if preview else s.dpi
    limit = min(s.max_pixels, 1_800_000) if preview else s.max_pixels
    scale = min(target/72, math.sqrt(limit/(rect.width*rect.height))*0.995)
    pix = page.get_pixmap(matrix=pdf.Matrix(scale,scale), colorspace=pdf.csRGB, alpha=False)
    return Image.frombytes("RGB",(pix.width,pix.height),pix.samples), scale*72

def is_digital(page):
    # Preserve real text unless a page-sized image indicates an OCRed scan.
    if len(page.get_text("text").strip()) < 4: return False
    unrotated=page.rect*page.derotation_matrix
    area=max(1,unrotated.get_area())
    for item in page.get_image_info():
        if (pdf.Rect(item["bbox"]) & unrotated).get_area() > area*0.55:
            return False
    return True

# Clockwise angles relative to the displayed original page, not its PDF /Rotate.
def rotated_image(im,angle):
    if angle==0: return im
    if angle==90: return im.transpose(Image.Transpose.ROTATE_270)
    if angle==180: return im.transpose(Image.Transpose.ROTATE_180)
    if angle==270: return im.transpose(Image.Transpose.ROTATE_90)
    raise ValueError("Angolo di rotazione non valido.")

def digital_orientation(page):
    """Infer a right-angle correction from dominant horizontal writing direction.
    Return None if sparse, mixed, vertical-writing or not near a right angle.
    """
    votes={0:0,90:0,180:0,270:0}
    lines=0
    data=page.get_text("dict",flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)
    for block in data.get("blocks",[]):
        for line in block.get("lines",[]):
            if line.get("wmode",0)!=0: continue
            weight=sum(c.isalpha() for span in line.get("spans",[]) for c in span.get("text",""))
            if weight<6: continue
            dx,dy=line.get("dir",(1,0))
            angle=(math.degrees(math.atan2(dy,dx))+page.rotation)%360
            nearest=(round(angle/90)*90)%360
            if abs((angle-nearest+180)%360-180)>12: continue
            votes[(-nearest)%360]+=weight
            lines+=1
    best=max(votes,key=votes.get); total=sum(votes.values())
    if lines<2 or total<30 or votes[best]<.90*total: return None
    return best

# Frequent Italian/English words provide conservative lexical evidence, not
# a calibrated probability. Unknown or sparse content is left unchanged.
_ORIENTATION_WORDS=frozenset("""
il lo la le gli i un una uno di del della delle dei degli nel nella nelle sul sulla
per con che e ed o ma non si è sono come dove quando questo questa questi queste
quello quella anche testo pagina pagine documento documenti italiano italiana
prova istruzioni leggere lettura riferimento informazioni esempio utente
the a an and or but is are was were of in on for to from with by as at not
this that these those your you our we it its be been have has can will
document page pages text english information example instructions reading
test report result automatic orientation processing scanned italiano document
""".split())

def orientation_score(text):
    words=re.findall(r"[^\W\d_]+",text.casefold(),flags=re.UNICODE)
    # Ignore token fragments and probable OCR noise. Common short words still
    # supply evidence, but do not by themselves determine the orientation.
    long=[w for w in words if len(w)>=3 and any(c in "aeiouàèéìòùy" for c in w)]
    known=[w for w in words if w in _ORIENTATION_WORDS]
    letters=sum(min(len(w),20) for w in long)
    score=letters+8*len(known)+4*len(set(known))
    return score,letters,len(long),len(set(known))

def scan_orientation(page,s,tessdata,cancel=lambda:False):
    """Examine a bounded thumbnail in all four directions using native OCR."""
    probe=dataclasses.replace(s,dpi=130,max_pixels=min(s.max_pixels,2_000_000),
        clean=0,contrast=0,sharpen=0,whiten=0,deskew=False,ocr=False,
        language="ita+eng")
    original,dpi=page_image(page,probe)
    if is_blank(original): return None
    results=[]
    for angle in (0,90,180,270):
        if cancel(): raise Cancelled("Interrotto: avanzamento salvato.")
        with pdf.open("pdf",ocr_pdf(rotated_image(original,angle),dpi,probe,tessdata)) as recognized:
            results.append((orientation_score(recognized[0].get_text()),angle))
    results.sort(reverse=True)
    (score,letters,words,known),best=results[0]
    second=results[1][0][0]
    # Require multiple distinct common words plus a clear margin: sparse text,
    # photographs, diagrams, tables of numbers and mixed orientation stay put.
    if letters<30 or words<5 or known<2 or score<max(65,second*1.35+15):
        return None
    return best

def rotation_decision(page,s,manual,orientation_data=None,cancel=lambda:False):
    if manual is not None: return manual,"manual"
    if not s.auto_rotate: return 0,"none"
    angle=digital_orientation(page) if is_digital(page) else scan_orientation(page,s,orientation_data,cancel)
    if angle is None: return 0,"uncertain"
    return angle,"auto"

def rotation_note(angle,kind):
    if kind=="manual": return f" · Rotazione manuale: {angle}°" if angle else " · Orientamento bloccato manualmente"
    if kind=="auto": return f" · Rotazione automatica: {angle}°" if angle else " · Orientamento corretto"
    if kind=="uncertain": return " · Orientamento incerto: mantenuto originale"
    return ""


def straighten(im):
    thumb=ImageOps.grayscale(im.copy())
    thumb.thumbnail((850,850))
    arr=np.asarray(thumb)
    if np.mean(arr<150)<0.002: return im
    def score(a):
        test=np.asarray(thumb.rotate(a,resample=Image.Resampling.BILINEAR,fillcolor=255))
        ink=np.sum(test<170,axis=1).astype(float)
        return float(np.mean(np.diff(ink)**2))
    base=score(0)
    angle=max(np.arange(-4,4.01,0.5),key=score)
    if abs(angle)>=0.5 and score(angle)>base*1.12:
        return im.rotate(float(angle),resample=Image.Resampling.BICUBIC,fillcolor=(255,255,255) if im.mode=="RGB" else 255)
    return im

def crop_box(im):
    thumb=ImageOps.grayscale(im.copy()); thumb.thumbnail((1200,1200))
    a=np.asarray(thumb)<205
    rows=np.flatnonzero(a.sum(1)>=max(2,round(a.shape[1]*.004)))
    cols=np.flatnonzero(a.sum(0)>=max(2,round(a.shape[0]*.004)))
    if not len(rows) or not len(cols): return (0,0,*im.size)
    sx=im.width/thumb.width; sy=im.height/thumb.height
    pad=max(5,int(min(im.size)*.015))
    return (max(0,int(cols[0]*sx)-pad),max(0,int(rows[0]*sy)-pad),
            min(im.width,int((cols[-1]+1)*sx)+pad),min(im.height,int((rows[-1]+1)*sy)+pad))

def clean_image(im,s):
    if s.deskew: im=straighten(im)
    if s.mode != "color": im=ImageOps.grayscale(im)
    if s.despeckle: im=im.filter(ImageFilter.MedianFilter(3))
    if s.clean:
        # Estimate illumination from a small grayscale image; apply in strips to cap memory.
        gray=ImageOps.grayscale(im)
        gray.thumbnail((384,384))
        bg=gray.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(8))
        bg=bg.resize(im.size,Image.Resampling.BILINEAR)
        out=Image.new(im.mode, im.size)
        strength=s.clean/100
        for y in range(0,im.height,256):
            region=(0,y,im.width,min(im.height,y+256))
            block=np.asarray(im.crop(region),dtype=np.float32)
            illum=np.asarray(bg.crop(region),dtype=np.float32)
            gain=1+strength*(255/np.maximum(illum,100)-1)
            if im.mode=="RGB": gain=gain[:,:,None]
            block=np.uint8(np.clip(block*gain,0,255))
            out.paste(Image.fromarray(block),(0,y))
        im=out
    if s.contrast:
        # Increase separation towards a white background without nuking shadows.
        factor=1+s.contrast/100
        im=im.point([max(0,min(255,round(255-(255-i)*factor))) for i in range(256)]*(3 if im.mode=="RGB" else 1))
    if s.whiten:
        # Optional highlight-only whitening: fade bright nearly neutral pixels
        # while avoiding dark strokes and saturated colours. Work in strips.
        out=Image.new(im.mode,im.size)
        strength=s.whiten/100
        for y in range(0,im.height,256):
            region=(0,y,im.width,min(im.height,y+256))
            block=np.asarray(im.crop(region),dtype=np.float32)
            if im.mode=="RGB":
                low=block.min(axis=2); chroma=block.max(axis=2)-low
                mask=(np.clip((low-190)/45,0,1)*np.clip((45-chroma)/30,0,1)*strength)[:,:,None]
            else: mask=np.clip((block-190)/45,0,1)*strength
            out.paste(Image.fromarray(np.uint8(np.round(block+(255-block)*mask))),(0,y))
        im=out
    if s.sharpen:
        im=im.filter(ImageFilter.UnsharpMask(radius=1.2,percent=s.sharpen*2,threshold=3))
    if s.mode=="bw":
        im=im.point(lambda i: 255 if i>=170 else 0,mode="1")
    return im

def is_blank(im):
    gray=ImageOps.grayscale(im.copy()); gray.thumbnail((800,800))
    return float(np.mean(np.asarray(gray)<190))<0.0004

def restore_scan(im,w,h,s,dpi):
    """Same restoration sequence for preview and export. Returns physical size."""
    stats={"border_cropped":0,"shadow_corrected":0,"spot_pages":0}
    if s.border_crop:
        box=dark_border_box(im)
        if box!=(0,0,*im.size):
            ow,oh=im.size
            im=im.crop(box); w*=im.width/ow; h*=im.height/oh
            stats["border_cropped"]=1
    if s.shadow:
        im=suppress_shadows(im,s.shadow); stats["shadow_corrected"]=1
    if s.spot_remove:
        im,removed=remove_isolated_spots(im,dpi); stats["spot_pages"]=int(removed>0)
    im=clean_image(im,s)
    # Blank detection must use restored content, before generic cropping or
    # format padding. It must not be influenced by large white margins.
    blank=s.blank and is_blank(im)
    if s.crop and not blank:
        box=crop_box(im); ow,oh=im.size
        im=im.crop(box); w*=im.width/ow; h*=im.height/oh
    return im,w,h,blank,stats

def size_note(w,h,tw,th):
    return f" · {w/MM_TO_PT:.1f}×{h/MM_TO_PT:.1f} mm → {tw/MM_TO_PT:.1f}×{th/MM_TO_PT:.1f} mm"

def preview(path,index,s,plan=None):
    s.validate()
    plan=plan or PagePlan()
    with pdf.open(path) as d:
        if not d.is_pdf or is_encrypted_pdf(d): raise ValueError("PDF non valido o cifrato: sbloccalo prima con la password proprietario.")
        p=d[index]; before,dpi=page_image(p,s,True)
        before.info["preview_pt_size"]=(p.rect.width,p.rect.height)
        selected,deleted=plan.resolve(len(d))
        if index in deleted: return before,before.copy(),"Pagina da eliminare manualmente"
        manual=plan.rotation_map(len(d)).get(index)
        orientation_data=check_ocr(dataclasses.replace(s,language="ita+eng")) if s.auto_rotate and manual is None else None
        angle,kind=rotation_decision(p,s,manual,orientation_data)
        note=rotation_note(angle,kind)
        after=rotated_image(before.copy(),angle)
        orig_w,orig_h=p.rect.width,p.rect.height
        w,h=orig_w,orig_h
        if angle in (90,270): w,h=h,w
        if selected is not None and index not in selected:
            detail="Pagina non selezionata: copiata senza pulizia"
        elif s.preserve_text and is_digital(p):
            detail="Pagina digitale: testo conservato"
        else:
            after,w,h,blank,stats=restore_scan(after,w,h,s,dpi)
            detail="Possibile pagina bianca" if blank else f"Anteprima a {dpi:.0f} dpi"
            if s.border_crop: detail+=" · Bordi scuri "+("ritagliati" if stats["border_cropped"] else "non rilevati")
            if s.shadow: detail+=" · Correzione ombre"
            if s.spot_remove: detail+=" · "+("Puntinatura ridotta" if stats["spot_pages"] else "Nessun punto isolato rilevato")
            if blank:
                after.info["preview_pt_size"]=(w,h)
                return before,after,detail+note+" · Sarà rimossa"
        tw,th,_=fit_geometry(w,h,s)
        after=formatted_preview(after,w,h,s,dpi)
        after.info["preview_pt_size"]=(tw,th)
        return before,after,detail+note+size_note(orig_w,orig_h,tw,th)


def fingerprint(path,cancel=lambda:False):
    """Full streaming SHA-256, with stat checks before and after reading."""
    stat=path.stat()
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            if cancel():raise Cancelled("Interrotto durante il controllo di integrità.")
            h.update(block)
    end=path.stat()
    if (stat.st_size,stat.st_mtime_ns)!=(end.st_size,end.st_mtime_ns):
        raise RuntimeError("Il PDF sorgente è cambiato durante la verifica.")
    return {"size":stat.st_size,"mtime_ns":stat.st_mtime_ns,"sha256":h.hexdigest()}

def atomic_json(path,value):
    import tempfile
    fd,name=tempfile.mkstemp(prefix=".state-",suffix=".tmp",dir=path.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(value,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

CHECKPOINT_COUNTERS=("removed","manual_removed","unchanged","preserved","reduced_dpi","auto_rotated","manual_rotated","orientation_uncertain","border_cropped","shadow_corrected","spot_pages","formatted")
CHUNK_NAME=re.compile(r"chunk-([0-9]{8})-([0-9]{8})\.pdf")

def _checkpoint_file(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Checkpoint non valido: file mancante o collegamento simbolico.")
    return path

def _validate_checkpoint(work,state,identity,total,cancel):
    """Validate schema-4 checkpoints and enrich older ones with per-chunk hashes."""
    def invalid():raise RuntimeError("Checkpoint non valido o danneggiato. Conserva la cartella e scegli una nuova destinazione.")
    if not isinstance(state,dict) or state.get("identity")!=identity:
        raise RuntimeError("Checkpoint incompatibile (file, impostazioni, selezione o versione differente). Scegli un altro nome di destinazione.")
    done=state.get("next")
    if type(done) is not int or not 0<=done<=total:invalid()
    for key in CHECKPOINT_COUNTERS:
        if type(state.get(key)) is not int or not 0<=state[key]<=done:invalid()
    if state["manual_removed"]>state["removed"] or state["preserved"]+state["unchanged"]+state["removed"]>done:invalid()
    chunks=state.get("chunks")
    if not isinstance(chunks,list) or len(chunks)>done:invalid()
    hashes=state.get("chunk_hashes")
    if hashes is not None and (not isinstance(hashes,dict) or len(hashes)!=len(chunks)):invalid()
    verified={};previous=0;pages=0
    for name in chunks:
        if cancel():raise Cancelled("Verifica checkpoint interrotta.")
        if not isinstance(name,str):invalid()
        m=CHUNK_NAME.fullmatch(name)
        if not m:invalid()
        a,b=map(int,m.groups())
        if not previous<=a<b<=done:invalid()
        previous=b
        part=_checkpoint_file(work/name)
        try:
            actual=fingerprint(part,cancel)["sha256"]
            with pdf.open(part) as d:
                if not d.is_pdf or is_encrypted_pdf(d) or d.is_repaired or not 0<len(d)<=b-a:invalid()
                pages+=len(d)
        except Cancelled:raise
        except Exception as exc:raise RuntimeError("Checkpoint illeggibile o danneggiato.") from exc
        if hashes is not None and hashes.get(name)!=actual:invalid()
        verified[name]=actual
    if pages!=done-state["removed"]:invalid()
    state["chunk_hashes"]=verified
    return state

def _cleanup_checkpoint(work,names):
    """Never recursively remove a checkpoint directory or its unknown content."""
    failures=0
    for name in (*names,"state.json","final.pdf"):
        try:(work/name).unlink(missing_ok=True)
        except OSError:failures+=1
    # lock remains held until owner's finally; unrecognized files remain.
    return failures

def add_cleaned(chunk, page, s, tessdata, angle=0):
    im,dpi=page_image(page,s)
    w,h=page.rect.width,page.rect.height
    if angle in (90,270): w,h=h,w
    im,w,h,blank,stats=restore_scan(rotated_image(im,angle),w,h,s,dpi)
    if blank: return False,dpi,stats
    tw,th,box=fit_geometry(w,h,s)
    result=chunk.new_page(width=tw,height=th)
    target=pdf.Rect(box)
    if tessdata:
        recognized_bytes=searchable_ocr_pdf(im,dpi,s,tessdata)
        with pdf.open("pdf",recognized_bytes) as recognized:
            result.show_pdf_page(target,recognized,0,keep_proportion=False)
    else:
        result.insert_image(target,stream=encoded_image(im,s),keep_proportion=False)
    return True,dpi,stats

def copy_page(chunk,src,idx,s,angle):
    """Keep vector/text content; only the optional paper fit creates a new page."""
    p=src[idx]
    if s.paper_size=="Originale":
        chunk.insert_pdf(src,from_page=idx,to_page=idx,links=False,annots=True,widgets=False)
        if angle: chunk[-1].set_rotation((p.rotation+angle)%360)
        return
    # Use a separate one-page document; never change the input. Flatten
    # visible annotations/widgets before the proportional form placement.
    with pdf.open() as temp:
        temp.insert_pdf(src,from_page=idx,to_page=idx,links=False,annots=True,widgets=True)
        page=temp[0]
        if angle: page.set_rotation((p.rotation+angle)%360)
        temp.bake(annots=True,widgets=True)
        page=temp[0]
        if page.rotation: page.remove_rotation()
        w,h=page.rect.width,page.rect.height
        tw,th,box=fit_geometry(w,h,s)
        result=chunk.new_page(width=tw,height=th)
        if page.get_contents():
            result.show_pdf_page(pdf.Rect(box),temp,0,keep_proportion=False)


def process(source,output,s:Settings,progress:Callable=lambda *a:None,cancel:Callable=lambda:False, batch=15, plan:PagePlan|None=None):
    s.validate()
    if not isinstance(batch,int) or batch<1: raise ValueError("Dimensione lotto non valida.")
    plan=plan or PagePlan()
    source=Path(source).resolve(); output=Path(output)
    if output.is_symlink():raise FileExistsError("La destinazione è un collegamento simbolico.")
    output=output.resolve()
    if source==output: raise ValueError("Il PDF originale non può essere sovrascritto.")
    if output.exists(): raise FileExistsError(f"Esiste già: {output.name}")
    # Validate selection and encryption before creating a checkpoint.
    with pdf.open(source) as check:
        if not check.is_pdf or is_encrypted_pdf(check): raise ValueError("PDF non valido o cifrato: sbloccalo prima con la password proprietario.")
        if not len(check): raise ValueError("PDF senza pagine.")
        if check.get_sigflags()>0 or (check.xref_get_key(check.pdf_catalog(),"AcroForm")[0] not in ("none","null") and any(w.field_type==pdf.PDF_WIDGET_TYPE_SIGNATURE for p in check for w in (p.widgets() or ()))):
            raise ValueError("PDF con campi firma digitale: usa una copia non firmata.")
        total=len(check)
        selected,deleted=plan.resolve(total)
    needs_cleaning=selected is None or bool(selected-deleted)
    output.parent.mkdir(parents=True,exist_ok=True)
    work=output.parent/("."+output.name+".pdfpulito")
    if work.is_symlink():raise RuntimeError("Cartella checkpoint non valida: collegamento simbolico.")
    work.mkdir(exist_ok=True)
    # Lock prevents two sessions from modifying the same checkpoint.
    lock=work/"lock"
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError: raise RuntimeError("Lavoro già in uso o arrestato in modo anomalo; verifica il file lock nella cartella di ripresa.")
    os.close(fd)
    finished=False
    try:
        tessdata=check_ocr(s) if s.ocr and needs_cleaning else None
        manual_plan=plan.rotation_map(total)
        orientation_data=check_ocr(dataclasses.replace(s,language="ita+eng")) if s.auto_rotate and any(i not in manual_plan and i not in deleted for i in range(total)) else None
        manifest=work/"state.json"
        identity={"source":str(source),"fingerprint":fingerprint(source,cancel),"settings":dataclasses.asdict(s),"plan":dataclasses.asdict(plan),"schema":4}
        if s.ocr: identity["ocr_engine"]="mupdf-tesseract-native-v2-image-preserving"
        state={"identity":identity,"next":0,"chunks":[],"chunk_hashes":{},"removed":0,"manual_removed":0,"unchanged":0,"preserved":0,"reduced_dpi":0,"auto_rotated":0,"manual_rotated":0,"orientation_uncertain":0,"border_cropped":0,"shadow_corrected":0,"spot_pages":0,"formatted":0}
        if manifest.exists() or manifest.is_symlink():
            _checkpoint_file(manifest)
            try:
                if manifest.stat().st_size>64*1024*1024:raise ValueError("Dimensione stato")
                state=json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError,ValueError) as exc:raise RuntimeError("Checkpoint illeggibile o danneggiato.") from exc
            state=_validate_checkpoint(work,state,identity,total,cancel)
            atomic_json(manifest,state)
        else:
            if any(p.name!="lock" for p in work.iterdir()):
                raise RuntimeError("Cartella checkpoint già occupata e senza stato valido. Scegli una nuova destinazione.")
            atomic_json(manifest,state)
        with pdf.open(source) as src:
            if not src.is_pdf or is_encrypted_pdf(src): raise ValueError("PDF non valido o cifrato: sbloccalo prima con la password proprietario.")
            total=len(src)
            if not total: raise ValueError("PDF senza pagine.")
            selected,deleted=plan.resolve(total)
            progress(state["next"],total,"Ripresa" if state["next"] else "Avvio")
            while state["next"]<total:
                start=state["next"]; end=min(total,start+batch)
                local_removed=local_preserved=local_reduced=local_manual=local_unchanged=0
                auto_rotated=manual_rotated=orientation_uncertain=0
                border_cropped=shadow_corrected=spot_pages=formatted=0
                done=start
                with pdf.open() as chunk:
                    for idx in range(start,end):
                        if cancel(): break
                        p=src[idx]
                        if idx in deleted:
                            local_removed+=1; local_manual+=1
                        else:
                            # Auto-rotation applies independently of the cleaning selection.
                            # Manual 0 explicitly preserves orientation, overriding auto.
                            try:
                                angle,kind=rotation_decision(p,s,manual_plan.get(idx),orientation_data,cancel)
                            except Cancelled:
                                break
                            added=True
                            if selected is not None and idx not in selected:
                                copy_page(chunk,src,idx,s,angle)
                                local_unchanged+=1
                            elif s.preserve_text and is_digital(p):
                                copy_page(chunk,src,idx,s,angle)
                                local_preserved+=1
                            else:
                                added,dpi,stats=add_cleaned(chunk,p,s,tessdata,angle)
                                if added:
                                    border_cropped+=stats["border_cropped"]
                                    shadow_corrected+=stats["shadow_corrected"]
                                    spot_pages+=stats["spot_pages"]
                                local_removed+=int(not added)
                                local_reduced+=int(dpi<s.dpi-.5)
                            if added:
                                formatted+=int(s.paper_size!="Originale")
                                auto_rotated+=int(kind=="auto" and bool(angle))
                                manual_rotated+=int(kind=="manual" and bool(angle))
                                orientation_uncertain+=int(kind=="uncertain")
                        done=idx+1
                        progress(done,total,f"Pagina {done} di {total}")
                    if done>start:
                        if len(chunk):
                            name=f"chunk-{start:08d}-{done:08d}.pdf"
                            temp=work/(name+".tmp")
                            if temp.is_symlink() or (work/name).is_symlink():raise RuntimeError("Checkpoint non valido: collegamento simbolico.")
                            if temp.exists():temp.unlink()
                            # A previous interrupted write may have left this exact orphan.
                            chunk.save(temp,garbage=3,deflate=True)
                            os.replace(temp,work/name)
                            state["chunks"].append(name)
                            state["chunk_hashes"][name]=fingerprint(work/name)["sha256"]
                        state.update(next=done,removed=state["removed"]+local_removed,
                                     preserved=state["preserved"]+local_preserved,
                                     reduced_dpi=state["reduced_dpi"]+local_reduced,
                                     manual_removed=state["manual_removed"]+local_manual,
                                     unchanged=state["unchanged"]+local_unchanged,
                                     auto_rotated=state["auto_rotated"]+auto_rotated,
                                     manual_rotated=state["manual_rotated"]+manual_rotated,
                                     orientation_uncertain=state["orientation_uncertain"]+orientation_uncertain,
                                     border_cropped=state["border_cropped"]+border_cropped,
                                     shadow_corrected=state["shadow_corrected"]+shadow_corrected,
                                     spot_pages=state["spot_pages"]+spot_pages,
                                     formatted=state["formatted"]+formatted)
                        atomic_json(manifest,state)
                pdf.TOOLS.store_shrink(100) # release page/image caches at each committed batch
                if cancel(): raise Cancelled("Interrotto: avanzamento salvato.")
            if not state["chunks"]: raise ValueError("Tutte le pagine sono state eliminate; nessun PDF creato.")
            progress(total,total,"Composizione finale…")
            assembling=work/"final.pdf"
            if assembling.is_symlink():raise RuntimeError("Checkpoint non valido: collegamento simbolico.")
            if assembling.exists(): assembling.unlink()
            # Incremental save and close each batch, keeping image streams on disk.
            for i,name in enumerate(state["chunks"]):
                if cancel(): raise Cancelled("Interrotto: ripresa disponibile.")
                with pdf.open(work/name) as part:
                    if i==0: shutil.copyfile(work/name,assembling)
                    else:
                        with pdf.open(assembling) as final:
                            final.insert_pdf(part)
                            final.saveIncr()
                pdf.TOOLS.store_shrink(100)
            with pdf.open(assembling) as final:
                if len(final)!=total-state["removed"]: raise RuntimeError("Conteggio pagine finale non valido.")
            if fingerprint(source,cancel)!=identity["fingerprint"]:
                raise RuntimeError("Il PDF sorgente è cambiato durante il lavoro. Nessun risultato pubblicato.")
            if cancel():raise Cancelled("Interrotto: ripresa disponibile.")
            if output.exists() or output.is_symlink(): raise FileExistsError(f"Esiste già: {output.name}")
            # Exclusive destination; atomic hard link on the same volume where supported.
            try: os.link(assembling,output)
            except OSError:
                created=False
                try:
                    with output.open("xb") as dst:
                        created=True
                        with assembling.open("rb") as srcfile:
                            while True:
                                if cancel():raise Cancelled("Pubblicazione interrotta: ripresa disponibile.")
                                block=srcfile.read(1024*1024)
                                if not block:break
                                dst.write(block)
                except BaseException:
                    if created: output.unlink(missing_ok=True)
                    raise
        report={"pages":total,"output_pages":total-state["removed"],"removed":state["removed"],
                "preserved":state["preserved"],"unchanged":state["unchanged"],
                "manual_removed":state["manual_removed"],"blank_removed":state["removed"]-state["manual_removed"],
                "reduced_dpi":state["reduced_dpi"],"auto_rotated":state["auto_rotated"],
                "manual_rotated":state["manual_rotated"],"orientation_uncertain":state["orientation_uncertain"],
                "border_cropped":state["border_cropped"],"shadow_corrected":state["shadow_corrected"],
                "spot_pages":state["spot_pages"],"formatted":state["formatted"],
                "bytes":output.stat().st_size}
        report["checkpoint_cleanup_warnings"]=_cleanup_checkpoint(work,state["chunks"])
        finished=True
        return report
    finally:
        lock.unlink(missing_ok=True)
        if finished:
            try:work.rmdir()
            except OSError:pass # Preserve unknown files and directories.
