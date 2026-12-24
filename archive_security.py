"""Offline archival PDF/A, encryption and fail-closed visual redaction.

Redaction deliberately reconstructs *every* page from sanitized pixels; it
never copies source PDF objects or text layers. PDF/A output is independently
validated by veraPDF before publication, not merely labelled PDF/A.
"""
from __future__ import annotations
from dataclasses import dataclass
from contextlib import contextmanager
from datetime import datetime,timezone
from pathlib import Path
import math, os, shutil, tempfile, subprocess, time, io, xml.etree.ElementTree as ET
import pymupdf as pdf
from PIL import Image,ImageDraw,ImageCms
from organizer import _cancel,_publish,_stamp
from engine import parse_ranges,Settings,check_ocr,ocr_pdf,Cancelled

ROOT=Path(__file__).resolve().parent
VALIDATOR=ROOT/"validator"/"cli-1.30.4.jar"
MAX_PIXELS=20_000_000
PERMISSIONS={"stampa":pdf.PDF_PERM_PRINT|pdf.PDF_PERM_PRINT_HQ,
             "copia":pdf.PDF_PERM_COPY,"modifica":pdf.PDF_PERM_MODIFY|pdf.PDF_PERM_ASSEMBLE,
             "annotazioni":pdf.PDF_PERM_ANNOTATE|pdf.PDF_PERM_FORM}

@dataclass(frozen=True)
class Input:
    path:Path
    pages:int
    stamp:tuple
    encrypted:bool=False

@contextmanager
def opened(path,password=None,*,owner=False):
    """Never defeat PDF permissions. For protected inputs require owner auth."""
    path=Path(path).resolve(strict=True)
    with pdf.open(path) as d:
        if not d.is_pdf:raise ValueError("PDF non valido.")
        encrypted=d.xref_get_key(-1,"Encrypt")[0] not in ("null","none")
        # Authenticate exactly once. Re-authenticating an already-unlocked
        # document can corrupt lazy MuPDF decryption of object streams.
        if d.needs_pass or (encrypted and owner):
            if not password:raise ValueError("È necessaria la password proprietario." if owner else "Il PDF richiede la password.")
            auth=d.authenticate(password)
            if not auth or (owner and not auth&4):raise ValueError("Password proprietario errata o non autorizzata.")
        if not len(d):raise ValueError("PDF vuoto.")
        yield d

def inspect_input(path,password=None,*,owner=True):
    path=Path(path).resolve(strict=True);stamp=_stamp(path)
    with opened(path,password,owner=owner) as d:
        info=Input(path,len(d),stamp,d.xref_get_key(-1,"Encrypt")[0] not in ("null","none"))
    check_input(info);return info

def check_input(src):
    if _stamp(src.path)!=src.stamp:raise RuntimeError("Il sorgente è cambiato: ricaricalo prima di continuare.")

def digest(src,cancel=lambda:False):
    import hashlib
    check_input(src);h=hashlib.sha256()
    with src.path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):_cancel(cancel);h.update(b)
    check_input(src);return h.digest()

def destination(path,sources=(),suffix=".pdf"):
    p=Path(path)
    if p.exists() or p.is_symlink():raise FileExistsError(f"Destinazione esistente: {p.name}")
    p=p.resolve()
    if p.suffix.lower()!=suffix or not p.parent.is_dir():raise ValueError(f"Scegli un nuovo file {suffix} in una cartella esistente.")
    if any(p==s.path for s in sources):raise ValueError("Non sovrascrivere il sorgente.")
    return p

def _verify_source(src,before,cancel):
    if digest(src,cancel)!=before:raise RuntimeError("Il sorgente è cambiato durante il lavoro.")

def image_for_page(page,dpi=300,max_pixels=MAX_PIXELS):
    if type(dpi) is not int or not 72<=dpi<=600:raise ValueError("Risoluzione: da 72 a 600 dpi.")
    r=page.rect
    if r.width<=0 or r.height<=0 or not math.isfinite(r.width*r.height):raise ValueError("Geometria pagina non valida.")
    scale=min(dpi/72,math.sqrt(max_pixels/(r.width*r.height))*.995)
    if scale<=0:raise ValueError("Pagina non valida.")
    pix=page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False,annots=True)
    image=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    return image,scale*72

def _append(chunk,path,start):
    if start==0:chunk.save(path,garbage=2,deflate=True)
    else:
        with pdf.open(path) as d:
            d.insert_pdf(chunk,links=False,annots=False,widgets=False);d.saveIncr()

def add_image_page(doc,im,w,h,*,jpeg=False,quality=95,ocr=False,dpi=300,language="ita+eng",tessdata=None):
    if not (0<w<=14400 and 0<h<=14400):raise ValueError("Dimensione della pagina non valida o superiore a 200 pollici.")
    pg=doc.new_page(width=w,height=h)
    if ocr:
        settings=Settings(ocr=True,language=language)
        with pdf.open("pdf",ocr_pdf(im,dpi,settings,tessdata)) as tmp:
            pg.show_pdf_page(pg.rect,tmp,0,keep_proportion=False)
    elif jpeg:
        stream=io.BytesIO();im.save(stream,"JPEG",quality=quality,subsampling=0)
        pg.insert_image(pg.rect,stream=stream.getvalue(),keep_proportion=False)
    else:
        # Only the RGB pixels from this fresh image are persisted. No EXIF,
        # thumbnail, source image data, attachment or hidden text is copied.
        stream=io.BytesIO();im.save(stream,"PNG")
        pg.insert_image(pg.rect,stream=stream.getvalue(),keep_proportion=False)

def _ensure_pages(path,n):
    with pdf.open(path) as d:
        if d.needs_pass or not d.is_pdf or len(d)!=n:raise RuntimeError("Controllo PDF risultante fallito.")
        for p in d:
            if p.rect.is_empty:raise RuntimeError("Geometria risultante non valida.")

def _java_command():
    bundled=ROOT/"validator"/"jre"/"bin"/("java.exe" if os.name=="nt" else "java")
    if bundled.is_file():return str(bundled)
    system=shutil.which("java")
    if system:return system
    raise RuntimeError("Java non disponibile. Installa gratuitamente Java 17+ oppure usa il pacchetto completo.")

def validate_pdfa(path,cancel=lambda:False,progress=lambda *a:None):
    """Independent PDF/A-2b report. No claim is made from metadata alone."""
    path=Path(path).resolve(strict=True)
    if not VALIDATOR.is_file():raise RuntimeError("Validatore veraPDF mancante; ripristina il pacchetto completo.")
    _cancel(cancel)
    java=_java_command()
    with tempfile.TemporaryDirectory(prefix="pdfpulito-valid-") as tmp:
        report=Path(tmp)/"report.xml";logs=Path(tmp)/"logs.txt"
        # Run in a private working directory and avoid shell/quoting ambiguity.
        flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
        with report.open("wb") as out,logs.open("wb") as err:
            command=[java,"-Xmx1024m","-Djava.awt.headless=true","-jar",str(VALIDATOR),
                     "--format","xml","--flavour","2b","--maxfailuresdisplayed","5",str(path)]
            proc=subprocess.Popen(command,stdout=out,stderr=err,cwd=tmp,creationflags=flags)
            try:
                while proc.poll() is None:
                    _cancel(cancel)
                    if report.stat().st_size>64*1024*1024 or logs.stat().st_size>64*1024*1024:raise RuntimeError("Rapporto del validatore troppo grande.")
                    time.sleep(.15)
            except BaseException:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                raise
        if not report.is_file() or report.stat().st_size>64*1024*1024:raise RuntimeError("Rapporto veraPDF non valido.")
        try:root=ET.parse(report).getroot()
        except (ET.ParseError,OSError) as exc:raise RuntimeError("Impossibile eseguire veraPDF; nessuna conformità attestata.") from exc
        vr=[e for e in root.iter() if e.tag.rsplit("}",1)[-1]=="validationReport"]
        if len(vr)!=1 or vr[0].get("isCompliant") not in ("true","false"):raise RuntimeError("Esito veraPDF assente o ambiguo.")
        v=vr[0];compliant=v.get("isCompliant")=="true"
        # If tool reported validation failure, still return the report; reject
        # unexpected nonzero exit on a purported successful validation.
        if compliant and proc.returncode!=0:raise RuntimeError("Validazione veraPDF incompleta.")
        failures=[]
        for e in v.iter():
            if e.tag.rsplit("}",1)[-1]=="rule" and e.get("status")=="failed":
                desc=next((x.text for x in e if x.tag.rsplit("}",1)[-1]=="description"),"") or ""
                failures.append(f"{e.get('clause','?')} / {e.get('testNumber','?')}: {desc[:350]}")
                if len(failures)>=30:break
        return {"compliant":compliant,"profile":"PDF/A-2b","validator":"veraPDF 1.30.4","failures":failures}

def _add_pdfa_metadata(doc):
    # PDF/A-2 uses PDF 1.7, XMP identification and an embedded RGB ICC
    # output intent. Pillow/LittleCMS creates the sRGB profile locally.
    now=datetime.now(timezone.utc);iso=now.strftime("%Y-%m-%dT%H:%M:%SZ")
    dt=now.strftime("D:%Y%m%d%H%M%S+00'00'")
    producer="PDFPulito 1.0.0"
    doc.set_metadata({"producer":producer,"creator":producer,"creationDate":dt,"modDate":dt})
    xmp=f'''<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/" pdfaid:part="2" pdfaid:conformance="B"/>
<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" dc:format="application/pdf"/>
<rdf:Description rdf:about="" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" pdf:Producer="{producer}"/>
<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:CreatorTool="{producer}" xmp:CreateDate="{iso}" xmp:ModifyDate="{iso}" xmp:MetadataDate="{iso}"/>
</rdf:RDF></x:xmpmeta>
<?xpacket end="w"?>'''
    doc.set_xml_metadata(xmp)
    profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    icc=doc.get_new_xref();doc.update_object(icc,"<< /N 3 /Alternate /DeviceRGB >>")
    doc.update_stream(icc,profile)
    intent=doc.get_new_xref();doc.update_object(intent,f"<< /Type /OutputIntent /S /GTS_PDFA1 /OutputConditionIdentifier (sRGB) /Info (sRGB) /DestOutputProfile {icc} 0 R >>")
    doc.xref_set_key(doc.pdf_catalog(),"OutputIntents",f"[{intent} 0 R]")
    doc.xref_set_key(doc.pdf_catalog(),"Version","/1.7")

def archive_pdf(source,target,*,dpi=300,ocr=False,language="ita+eng",password=None,pages="tutte",progress=lambda *a:None,cancel=lambda:False):
    src=inspect_input(source,password);target=destination(target,(src,))
    if type(dpi) is not int or not 72<=dpi<=600:raise ValueError("Risoluzione: 72–600 dpi.")
    if ocr and language not in ("ita","eng","ita+eng"):raise ValueError("Lingua OCR non valida.")
    # Fail early if validation runtime is unavailable.
    _java_command()
    if not VALIDATOR.is_file():raise RuntimeError("Validatore veraPDF mancante.")
    selected=parse_ranges(pages,src.pages,all_allowed=True);indices=sorted(selected) if selected is not None else list(range(src.pages))
    if not indices:raise ValueError("Nessuna pagina selezionata.")
    before=digest(src,cancel);total=len(indices);reduced=0
    tessdata=check_ocr(Settings(ocr=True,language=language)) if ocr else None
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-archive-",dir=target.parent) as temp:
        stage=Path(temp)/"pages.pdf";final=Path(temp)/"final.pdf"
        with opened(src.path,password,owner=True) as original:
            for start in range(0,total,4):
                _cancel(cancel)
                with pdf.open() as chunk:
                    for idx in indices[start:start+4]:
                        _cancel(cancel);p=original[idx];im,actual=image_for_page(p,dpi)
                        reduced+=int(actual<dpi-.1)
                        add_image_page(chunk,im,p.rect.width,p.rect.height,ocr=ocr,dpi=actual,language=language,tessdata=tessdata)
                        progress(min(total,start+len(chunk)),total,"Ricostruzione archiviabile")
                        del im
                    _append(chunk,stage,start)
                pdf.TOOLS.store_shrink(100)
        with pdf.open(stage) as d:
            _add_pdfa_metadata(d);d.save(final,garbage=2,deflate=True,use_objstms=1,encryption=pdf.PDF_ENCRYPT_NONE)
        _ensure_pages(final,total);_cancel(cancel);progress(total,total,"Validazione indipendente PDF/A-2b")
        result=validate_pdfa(final,cancel)
        if not result["compliant"]:
            raise RuntimeError("Il risultato non supera veraPDF. Nessun PDF/A pubblicato. "+"; ".join(result["failures"][:3]))
        _verify_source(src,before,cancel);_publish(final,target,cancel)
    return dict(result,pages=total,reduced_dpi_pages=reduced,ocr=ocr,bytes=target.stat().st_size)

def _verify_preserved(src,src_password,out,out_password,cancel,progress):
    """Check all pages' geometry, visible content, text and embedded files."""
    import hashlib
    with opened(src.path,src_password,owner=True) as a,opened(out,out_password,owner=True) as b:
        if len(a)!=len(b) or a.embfile_names()!=b.embfile_names():raise RuntimeError("Struttura PDF risultante non verificata.")
        for i in range(len(a)):
            _cancel(cancel);pa,pb=a[i],b[i]
            if pa.rect!=pb.rect or pa.get_text()!=pb.get_text():raise RuntimeError("Testo o geometria del PDF risultante non corrispondenti.")
            # Compare a low-resolution render for every page, including scans.
            ima,_=image_for_page(pa,72,200_000);imb,_=image_for_page(pb,72,200_000)
            if ima.size!=imb.size or ima.tobytes()!=imb.tobytes():raise RuntimeError("Aspetto del PDF risultante non corrispondente.")
            del ima,imb;pdf.TOOLS.store_shrink(100)
            progress(i+1,len(a),"Verifica contenuti e geometria")
        for name in a.embfile_names():
            _cancel(cancel)
            if hashlib.sha256(a.embfile_get(name)).digest()!=hashlib.sha256(b.embfile_get(name)).digest():raise RuntimeError("Allegato risultante non corrispondente.")

def _password(s,label):
    if not isinstance(s,str) or not 8<=len(s)<=40 or "\0" in s or len(s.encode("utf-8"))>127:
        raise ValueError(f"{label}: da 8 a 40 caratteri, senza caratteri nulli.")

def protect_pdf(source,target,user_password,owner_password,permissions=("stampa","copia","modifica","annotazioni"),*,source_password=None,progress=lambda *a:None,cancel=lambda:False):
    _password(user_password,"Password apertura");_password(owner_password,"Password proprietario")
    if user_password==owner_password:raise ValueError("Usa due password diverse.")
    if any(x not in PERMISSIONS for x in permissions):raise ValueError("Permesso non valido.")
    src=inspect_input(source,source_password);target=destination(target,(src,))
    before=digest(src,cancel);perm=pdf.PDF_PERM_ACCESSIBILITY
    for p in permissions:perm|=PERMISSIONS[p]
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-protect-",dir=target.parent) as tmp:
        out=Path(tmp)/"encrypted.pdf";_cancel(cancel);progress(0,1,"Cifratura AES-256")
        with opened(src.path,source_password,owner=True) as d:
            if d.get_sigflags()>0:raise ValueError("Documento firmato: usa una copia non firmata.")
            d.save(out,garbage=2,encryption=pdf.PDF_ENCRYPT_AES_256,user_pw=user_password,owner_pw=owner_password,permissions=perm)
        _cancel(cancel)
        wrong=next("PDFPulito_invalid_"+str(i) for i in range(3) if "PDFPulito_invalid_"+str(i) not in (user_password,owner_password))
        with pdf.open(out) as d:
            if not d.needs_pass or d.authenticate(wrong):raise RuntimeError("Verifica cifratura fallita.")
        with pdf.open(out) as d:
            if not d.authenticate(user_password)&2 or len(d)!=src.pages:raise RuntimeError("Verifica password apertura fallita.")
            # MuPDF writes either a direct dictionary or an indirect reference.
            if d.metadata.get("encryption")!="Standard V5 R6 256-bit AES":raise RuntimeError("Cifratura AES-256 revisione 6 non verificata.")
            mask=0
            for v in PERMISSIONS.values():mask|=v
            if (d.permissions&mask)!=(perm&mask):raise RuntimeError("Permessi risultanti non verificati.")
        with pdf.open(out) as d:
            if not d.authenticate(owner_password)&4:raise RuntimeError("Verifica password proprietario fallita.")
        _verify_preserved(src,source_password,out,owner_password,cancel,progress)
        _verify_source(src,before,cancel);_publish(out,target,cancel);progress(1,1,"Cifrato e verificato")
    return {"pages":src.pages,"encryption":"AES-256 (R6)","bytes":target.stat().st_size}

def decrypt_pdf(source,target,owner_password,*,progress=lambda *a:None,cancel=lambda:False):
    if not owner_password:raise ValueError("Inserisci la password proprietario.")
    src=inspect_input(source,owner_password);target=destination(target,(src,))
    if not src.encrypted:raise ValueError("Il documento non è protetto da password.")
    before=digest(src,cancel)
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-decrypt-",dir=target.parent) as tmp:
        out=Path(tmp)/"decoded.pdf";_cancel(cancel)
        with opened(src.path,owner_password,owner=True) as d:
            if d.get_sigflags()>0:raise ValueError("Documento firmato: usa una copia non firmata.")
            d.save(out,garbage=2,encryption=pdf.PDF_ENCRYPT_NONE)
        _ensure_pages(out,src.pages);_verify_preserved(src,owner_password,out,None,cancel,progress)
        _verify_source(src,before,cancel);_publish(out,target,cancel)
    progress(1,1,"PDF non cifrato verificato")
    return {"pages":src.pages,"bytes":target.stat().st_size}

@dataclass(frozen=True)
class Redaction:
    page:int
    x0:float
    y0:float
    x1:float
    y1:float
    def validate(self,total):
        if type(self.page) is not int or not 0<=self.page<total or not all(math.isfinite(x) for x in (self.x0,self.y0,self.x1,self.y1)) or not (0<=self.x0<self.x1<=1 and 0<=self.y0<self.y1<=1):
            raise ValueError("Rettangolo di oscuramento non valido.")

def from_pixels(page,box,display_size):
    w,h=display_size
    if w<=0 or h<=0:raise ValueError("Anteprima non disponibile.")
    x0,x1=sorted(max(0,min(1,float(x)/w)) for x in (box[0],box[2]))
    y0,y1=sorted(max(0,min(1,float(y)/h)) for y in (box[1],box[3]))
    r=Redaction(page,x0,y0,x1,y1);r.validate(page+1);return r

def _redact_image(im,regions):
    draw=ImageDraw.Draw(im);w,h=im.size
    for r in regions:
        # Expand by two pixels to cover anti-aliasing at rectangle boundaries.
        box=(max(0,math.floor(r.x0*w)-2),max(0,math.floor(r.y0*h)-2),
             min(w-1,math.ceil(r.x1*w)+2),min(h-1,math.ceil(r.y1*h)+2))
        draw.rectangle(box,fill=(0,0,0))
    return im

def search_redactions(src,text,password=None,cancel=lambda:False,progress=lambda *a:None):
    if not isinstance(text,str) or not text.strip() or len(text)>500 or "\n" in text:raise ValueError("Inserisci una parola o frase su una riga.")
    check_input(src);regions=[]
    with opened(src.path,password,owner=True) as d:
        for p in d:
            _cancel(cancel);rect=p.rect
            for hit in p.search_for(text):
                a=(hit*p.rotation_matrix)&rect
                a=pdf.Rect(a.x0-2,a.y0-2,a.x1+2,a.y1+2)&rect
                if a.is_empty:continue
                regions.append(Redaction(p.number,a.x0/rect.width,a.y0/rect.height,a.x1/rect.width,a.y1/rect.height))
                if len(regions)>100000:raise ValueError("Troppi risultati; usa una ricerca più specifica.")
            progress(p.number+1,len(d),"Ricerca nel testo estraibile")
    check_input(src);return tuple(regions)

def redaction_preview(src,index,regions,password=None):
    check_input(src)
    if not 0<=index<src.pages:raise ValueError("Pagina fuori intervallo.")
    with opened(src.path,password,owner=True) as d:im,dpi=image_for_page(d[index],144,2_000_000)
    selected=[r for r in regions if r.page==index]
    for r in selected:r.validate(src.pages)
    return _redact_image(im,selected)

def redact_pdf(src,target,regions,*,dpi=300,password=None,progress=lambda *a:None,cancel=lambda:False):
    check_input(src);target=destination(target,(src,))
    if not regions:raise ValueError("Seleziona almeno un'area da oscurare.")
    bypage={}
    for r in regions:r.validate(src.pages);bypage.setdefault(r.page,[]).append(r)
    before=digest(src,cancel);reduced=0
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-redact-",dir=target.parent) as temp:
        path=Path(temp)/"sanitized.pdf"
        with opened(src.path,password,owner=True) as original:
            for start in range(0,src.pages,4):
                _cancel(cancel)
                with pdf.open() as chunk:
                    for idx in range(start,min(start+4,src.pages)):
                        _cancel(cancel);p=original[idx]
                        im,actual=image_for_page(p,dpi);reduced+=int(actual<dpi-.1)
                        _redact_image(im,bypage.get(idx,()))
                        add_image_page(chunk,im,p.rect.width,p.rect.height)
                        del im;progress(idx+1,src.pages,"Ricostruzione dai soli pixel bonificati")
                    _append(chunk,path,start)
                pdf.TOOLS.store_shrink(100)
        # Verification: no text, annotations, links, forms, attachments, source
        # metadata, or multiple image objects per page. This is intentionally
        # NOT a vector redaction that could accidentally retain hidden objects.
        with pdf.open(path) as d:
            if len(d)!=src.pages or d.embfile_count()!=0:raise RuntimeError("Verifica bonifica fallita.")
            for p in d:
                if p.get_text().strip() or p.get_links() or p.first_annot or p.first_widget or len(p.get_images(full=True))!=1:
                    raise RuntimeError("Oggetti non attesi nella copia oscurata.")
        _verify_source(src,before,cancel);_publish(path,target,cancel)
    return {"pages":src.pages,"regions":len(regions),"reduced_dpi_pages":reduced,"bytes":target.stat().st_size}
