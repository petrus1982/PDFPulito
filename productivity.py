"""Offline batch research, catalogue, document organization and workflows.

No source PDF is modified. New artifacts are staged before exclusive
publication. Protected PDFs are skipped rather than bypassing restrictions;
search results exist in memory only until an explicit export.
"""
from __future__ import annotations
from dataclasses import dataclass,asdict
from pathlib import Path
import csv,hashlib,json,math,os,re,tempfile,unicodedata
import pymupdf as pdf
from engine import Settings,Cancelled,check_ocr,ocr_pdf,process
from archive_security import (inspect_input,opened,check_input,digest,destination,image_for_page,
    _verify_preserved,_ensure_pages,archive_pdf)
from organizer import _cancel,_publish,_stamp,load_source,PageRef,export,split_targets
from optimize import discover,optimize,Options,PAPER

MAX_RESULTS=10000
META_KEYS=("title","author","subject","keywords","creator","producer","creationDate","modDate","trapped")
LANGUAGES=("ita","eng","ita+eng")

def input_paths(items,recursive=False,cancel=lambda:False):
    """Deduplicate resolved paths, snapshot directory traversal."""
    paths=[]
    for item in items:
        _cancel(cancel);p=Path(item).expanduser().resolve(strict=True)
        if p.is_dir():paths.extend(discover(p,recursive,cancel))
        elif p.is_file() and p.suffix.casefold()==".pdf":paths.append(p)
        else:raise ValueError(f"Seleziona un PDF o una cartella: {p.name}")
    paths=tuple(dict.fromkeys(paths))
    if not paths:raise ValueError("Aggiungi almeno un PDF.")
    return paths

def _readable(path):
    # Require owner authorization on *any* PDF encryption, even an empty
    # user password. This studio never asks for or stores passwords.
    return inspect_input(path)

def _signed(doc,cancel=lambda:False):
    if doc.get_sigflags()>0:return True
    # If there is no AcroForm, there cannot be any ordinary signature field.
    if doc.xref_get_key(doc.pdf_catalog(),"AcroForm")[0] in ("none","null"):return False
    for page in doc:
        _cancel(cancel)
        if any(w.field_type==pdf.PDF_WIDGET_TYPE_SIGNATURE for w in (page.widgets() or ())):return True
    return False

def _editable(path,cancel=lambda:False):
    src=_readable(path)
    with opened(src.path,owner=True) as doc:
        if _signed(doc,cancel):raise ValueError("PDF con campi firma digitale: usa una copia non firmata.")
    return src

def _norm(s):
    return " ".join(unicodedata.normalize("NFC",s).split())

def _ocr_config(ocr,dpi,language):
    if type(ocr)is not bool or type(dpi)is not int or not 72<=dpi<=600 or language not in LANGUAGES:raise ValueError("Impostazioni OCR non valide.")
    settings=Settings(ocr=ocr,dpi=dpi,language=language)
    return settings,check_ocr(settings) if ocr else None

def _page_text(page,settings,tessdata,cancel):
    _cancel(cancel);text=page.get_text("text",sort=True)
    if not text.strip() and settings.ocr:
        im,actual=image_for_page(page,settings.dpi)
        _cancel(cancel)
        with pdf.open("pdf",ocr_pdf(im,actual,settings,tessdata)) as tmp:
            text=tmp[0].get_text("text",sort=True)
        return text,"OCR",bool(actual<settings.dpi-.5)
    return text,"Testo" if text.strip() else "Assente",False

def search_documents(paths,query,*,case_sensitive=False,ocr=False,dpi=200,language="ita+eng",
                     progress=lambda *a:None,cancel=lambda:False,max_results=MAX_RESULTS):
    """Literal, normalized whitespace search; one row per matching page."""
    paths=input_paths(paths,cancel=cancel)
    if not isinstance(query,str) or not 1<=len(_norm(query))<=500:raise ValueError("Inserisci da 1 a 500 caratteri per la ricerca.")
    if type(case_sensitive)is not bool or type(max_results)is not int or not 1<=max_results<=MAX_RESULTS:raise ValueError("Opzioni ricerca non valide.")
    needle=_norm(query);pattern=re.compile(re.escape(needle),0 if case_sensitive else re.IGNORECASE)
    settings,tessdata=_ocr_config(ocr,dpi,language)
    result={"files":len(paths),"scanned_files":0,"pages_scanned":0,"matching_pages":0,"matches":0,"ocr_pages":0,
            "reduced_dpi":0,"truncated":False,"rows":[],"errors":[],"cancelled":False}
    for idx,path in enumerate(paths):
        if cancel():result["cancelled"]=True;break
        rows=[];stats={"pages_scanned":0,"matching_pages":0,"matches":0,"ocr_pages":0,"reduced_dpi":0}
        try:
            src=_readable(path);before=digest(src,cancel)
            with opened(src.path,owner=True) as d:
                for n,p in enumerate(d,1):
                    text,mode,reduced=_page_text(p,settings,tessdata,cancel)
                    value=_norm(text);first=None;count=0
                    for m in pattern.finditer(value):
                        count+=1
                        if first is None:first=m
                        if count%2048==0:_cancel(cancel)
                    stats["pages_scanned"]+=1;stats["ocr_pages"]+=int(mode=="OCR");stats["reduced_dpi"]+=int(reduced)
                    if count:
                        stats["matching_pages"]+=1;stats["matches"]+=count
                        if len(result["rows"])+len(rows)<max_results:
                            left=max(0,first.start()-70);right=min(len(value),first.end()+95)
                            snippet=("…" if left else "")+value[left:right]+("…" if right<len(value) else "")
                            rows.append({"file":str(src.path),"page":n,"matches":count,"source":mode,"snippet":snippet})
                    progress(idx+n/max(1,len(d)),len(paths),f"{path.name} · pagina {n}/{len(d)}")
                    pdf.TOOLS.store_shrink(100)
            if digest(src,cancel)!=before:raise RuntimeError("Il sorgente è cambiato durante la ricerca.")
            result["rows"].extend(rows);result["scanned_files"]+=1
            for key,v in stats.items():result[key]+=v
        except Cancelled:result["cancelled"]=True;break
        except Exception as exc:result["errors"].append({"file":str(path),"error":str(exc)})
        progress(idx+1,len(paths),f"{idx+1}/{len(paths)} PDF")
    result["truncated"]=result["matching_pages"]>len(result["rows"])
    return result

def plan_outputs(paths,directory,suffix,extension):
    directory=Path(directory).resolve(strict=True)
    if not directory.is_dir():raise ValueError("Cartella di destinazione non valida.")
    if suffix not in ("_testo","_elaborato"):raise ValueError("Suffisso non valido.")
    if extension not in (".pdf",".txt"):raise ValueError("Estensione non valida.")
    existing={p.name.casefold() for p in directory.iterdir()}
    jobs=[]
    for p in input_paths(paths):
        # Safe portable basename even for sources created outside Windows.
        stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]',"_",p.stem).strip(" .")[:140] or "documento"
        k=1
        while True:
            name=f"{stem}{suffix}{'_'+str(k) if k>1 else ''}{extension}"
            if name.casefold() not in existing:break
            k+=1
        existing.add(name.casefold());jobs.append((p,directory/name))
    return tuple(jobs)

def extract_text(source,target,*,ocr=False,dpi=200,language="ita+eng",progress=lambda *a:None,cancel=lambda:False):
    src=_readable(source);target=destination(target,(src,),suffix=".txt")
    settings,tessdata=_ocr_config(ocr,dpi,language);before=digest(src,cancel)
    ocr_pages=empty_pages=reduced_dpi=0
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-text-",dir=target.parent) as tmp:
        stage=Path(tmp)/"text.txt"
        with stage.open("x",encoding="utf-8-sig",newline="\n") as writer,opened(src.path,owner=True) as d:
            for n,p in enumerate(d,1):
                text,mode,reduced=_page_text(p,settings,tessdata,cancel)
                writer.write(f"\n--- Pagina {n} / {len(d)} · {mode} ---\n")
                writer.write(text.rstrip("\n")+"\n")
                ocr_pages+=int(mode=="OCR");empty_pages+=int(not text.strip());reduced_dpi+=int(reduced)
                progress(n,len(d),f"Estrazione pagina {n}/{len(d)}")
                pdf.TOOLS.store_shrink(100)
        if digest(src,cancel)!=before:raise RuntimeError("Sorgente modificato durante l'estrazione.")
        _publish(stage,target,cancel)
    return {"source":str(src.path),"output":str(target),"pages":src.pages,"ocr_pages":ocr_pages,
            "empty_pages":empty_pages,"reduced_dpi":reduced_dpi,"bytes":target.stat().st_size}

def _batch(jobs,worker,progress,cancel):
    jobs=tuple(jobs);results=[];errors=[];cancelled=False
    for i,(src,out) in enumerate(jobs):
        if cancel():cancelled=True;break
        try:
            def update(n,t,msg):progress(i+min(n/max(t,1),.98),len(jobs),f"{i+1}/{len(jobs)} · {Path(src).name} · {msg}")
            results.append(worker(src,out,update,cancel))
        except Cancelled:cancelled=True;break
        except Exception as exc:errors.append({"source":str(src),"output":str(out),"error":str(exc)})
        progress(i+1,len(jobs),f"{i+1}/{len(jobs)} documenti completati o verificati")
    return {"results":results,"errors":errors,"cancelled":cancelled or bool(cancel()),"total":len(jobs)}

def extract_batch(paths,directory,*,ocr=False,dpi=200,language="ita+eng",progress=lambda *a:None,cancel=lambda:False):
    _ocr_config(ocr,dpi,language)
    jobs=plan_outputs(paths,directory,"_testo",".txt")
    return _batch(jobs,lambda s,t,p,c:extract_text(s,t,ocr=ocr,dpi=dpi,language=language,progress=p,cancel=c),progress,cancel)

def paper_name(w,h):
    mm=sorted((w*25.4/72,h*25.4/72))
    for label,dims in PAPER.items():
        if max(abs(x-y) for x,y in zip(mm,sorted(dims)))<=2:return label
    return f"{mm[0]:.1f}×{mm[1]:.1f} mm"

def inventory(paths,*,sha256=False,include_metadata=False,progress=lambda *a:None,cancel=lambda:False):
    """Read-only document audit; no inferred OCR quality, signature validity or PDF/A compliance."""
    paths=input_paths(paths,cancel=cancel);rows=[];cancelled=False
    for idx,path in enumerate(paths):
        if cancel():cancelled=True;break
        row={"file":str(path),"status":"ok"}
        try:
            stamp=_stamp(path);row["bytes"]=stamp[0]
            if sha256:
                h=hashlib.sha256()
                with path.open("rb") as f:
                    for b in iter(lambda:f.read(1024*1024),b""):_cancel(cancel);h.update(b)
                row["sha256"]=h.hexdigest()
            with pdf.open(path) as d:
                if not d.is_pdf:raise ValueError("Non è un PDF.")
                encrypted=d.needs_pass or d.xref_get_key(-1,"Encrypt")[0] not in ("null","none")
                row["encrypted"]=bool(encrypted)
                if encrypted:
                    row["status"]="protetto"
                elif not len(d):raise ValueError("PDF senza pagine.")
                else:
                    row.update(pages=len(d),repaired=bool(d.is_repaired),signature_fields=bool(d.get_sigflags()>0),
                               bookmarks=len(d.get_toc()),attachments=d.embfile_count(),xmp=bool(d.get_xml_metadata()),
                               text_pages=0,image_only_pages=0,no_text_other_pages=0,portrait=0,landscape=0,square=0,formats={})
                    if include_metadata:
                        row["metadata"]={k:(d.metadata or {}).get(k,"") for k in META_KEYS}
                    for n,p in enumerate(d,1):
                        _cancel(cancel);w,h=p.rect.width,p.rect.height
                        if not (math.isfinite(w*h) and w>0 and h>0):raise ValueError("Geometria pagina non valida.")
                        if p.get_text("text").strip():row["text_pages"]+=1
                        elif p.get_image_info():row["image_only_pages"]+=1
                        else:row["no_text_other_pages"]+=1
                        if abs(w-h)<.1:row["square"]+=1
                        else:row["portrait" if h>w else "landscape"]+=1
                        if not row["signature_fields"]:
                            row["signature_fields"]=any(w.field_type==pdf.PDF_WIDGET_TYPE_SIGNATURE for w in (p.widgets() or ()))
                        fmt=paper_name(w,h);row["formats"][fmt]=row["formats"].get(fmt,0)+1
                        progress(idx+n/len(d),len(paths),f"{path.name} · pagina {n}/{len(d)}")
                        pdf.TOOLS.store_shrink(100)
            if _stamp(path)!=stamp:raise RuntimeError("File modificato durante l'inventario.")
        except Cancelled:cancelled=True;break
        except Exception as exc:
            row={"file":str(path),"status":"errore","error":str(exc)}
        rows.append(row);progress(idx+1,len(paths),f"{idx+1}/{len(paths)} PDF")
    groups={}
    if sha256:
        for r in rows:
            if "sha256" in r:groups.setdefault(r["sha256"],[]).append(r["file"])
    return {"total":len(paths),"rows":rows,"duplicate_groups":[v for v in groups.values() if len(v)>1],"cancelled":cancelled}

def _csv_cell(value):
    # Prevent spreadsheet formula injection from filenames, metadata or excerpts.
    if value is None:return ""
    if isinstance(value,(dict,list)):value=json.dumps(value,ensure_ascii=False)
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@","\t","\r")):return "'"+value
    if isinstance(value,str) and value.startswith(("\t","\r","\n")):return "'"+value
    return value

def save_report(report,target,*,include_snippets=False,cancel=lambda:False):
    """Export a new JSON or CSV artifact; excerpts are opt-in, not default."""
    target=Path(target);suffix=target.suffix.casefold()
    if suffix not in (".json",".csv"):raise ValueError("Seleziona JSON o CSV.")
    target=destination(target,suffix=suffix)
    safe=dict(report)
    if "rows" in safe:safe["rows"]=[{k:v for k,v in r.items() if k!="snippet" or include_snippets} for r in report["rows"]]
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-report-",dir=target.parent) as tmp:
        stage=Path(tmp)/("report"+suffix)
        if suffix==".json":
            with stage.open("x",encoding="utf-8") as f:json.dump(safe,f,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n")
        else:
            data=safe.get("rows",[])
            if "matching_pages" in safe:data=[dict(r,status="ok") for r in data]+[dict(r,status="errore") for r in safe.get("errors",[])]
            if "results" in safe:data=[dict(r,status="ok") for r in safe["results"]]+[dict(r,status="errore") for r in safe.get("errors",[])]
            keys=list(dict.fromkeys(k for row in data for k in row))
            if not keys:keys=["status"]
            with stage.open("x",encoding="utf-8-sig",newline="") as f:
                w=csv.writer(f,delimiter=";");w.writerow(keys)
                for row in data:
                    _cancel(cancel);w.writerow([_csv_cell(row.get(k)) for k in keys])
        _publish(stage,target,cancel)
    return target

def document_info(path):
    src=_readable(path)
    with opened(src.path,owner=True) as d:
        result={"source":src,"pages":src.pages,"metadata":{k:str((d.metadata or {}).get(k,"") or "") for k in META_KEYS},
                "toc":d.get_toc(),"has_xmp":bool(d.get_xml_metadata()),"signed":_signed(d)}
    check_input(src);return result

def validate_toc(toc,total):
    if not isinstance(toc,(list,tuple)) or len(toc)>100000:raise ValueError("Elenco segnalibri non valido o troppo lungo.")
    previous=0;rows=[]
    for row in toc:
        if not isinstance(row,(tuple,list)) or len(row)!=3:raise ValueError("Formato segnalibro: livello, titolo, pagina.")
        level,title,page=row
        if type(level)is not int or not 1<=level<=min(previous+1,20) or type(page)is not int or not 1<=page<=total:
            raise ValueError("Gerarchia o pagina non valida: il primo livello è 1, non saltare livelli. Solo destinazioni interne.")
        if not isinstance(title,str) or not title.strip() or len(title)>500 or any(ord(c)<32 for c in title):raise ValueError("Titolo segnalibro non valido.")
        rows.append([level,title,page]);previous=level
    return rows

def save_document(src,target,*,metadata=None,toc=None,remove_xmp=False,progress=lambda *a:None,cancel=lambda:False):
    """Document Info and optional replacement of internal bookmarks only.
    Copy all original PDF objects (not reconstruction of pages). Reject
    encrypted, signature-bearing or PDF/A-declared files rather than invalidate.
    """
    check_input(src);target=destination(target,(src,))
    if metadata is None and toc is None and not remove_xmp:raise ValueError("Nessuna modifica selezionata.")
    if metadata is not None:
        if not isinstance(metadata,dict) or set(metadata)-set(META_KEYS):raise ValueError("Campi metadati non validi.")
        if any(not isinstance(v,str) or len(v)>10000 or "\x00" in v for v in metadata.values()):raise ValueError("Valori metadati non validi.")
    expected_toc=validate_toc(toc,src.pages) if toc is not None else None
    before=digest(src,cancel)
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-doc-",dir=target.parent) as tmp:
        stage=Path(tmp)/"document.pdf"
        with opened(src.path,owner=True) as d:
            if _signed(d,cancel):raise ValueError("PDF con campi firma: non modificabile qui.")
            if "pdfa/ns/id" in (d.get_xml_metadata() or "").casefold():raise ValueError("PDF dichiarato PDF/A: modifica il sorgente non archivistico.")
            current={k:str((d.metadata or {}).get(k,"") or "") for k in META_KEYS}
            expected_metadata=dict(current)
            if metadata is not None:
                expected_metadata.update(metadata);d.set_metadata(expected_metadata)
            if remove_xmp:d.del_xml_metadata()
            original_toc=d.get_toc()
            if expected_toc is not None:d.set_toc(expected_toc)
            _cancel(cancel);progress(0,src.pages,"Salvataggio copia")
            d.save(stage,garbage=2,deflate=False)
        with pdf.open(stage) as check:
            if len(check)!=src.pages:raise RuntimeError("Numero pagine non corrispondente.")
            if expected_toc is not None and check.get_toc()!=expected_toc:raise RuntimeError("Segnalibri non corrispondenti.")
            if expected_toc is None and check.get_toc()!=original_toc:raise RuntimeError("Segnalibri originali modificati.")
            if metadata is not None:
                for k,v in expected_metadata.items():
                    if str((check.metadata or {}).get(k,"") or "")!=v:raise RuntimeError(f"Metadato non verificato: {k}")
            if remove_xmp and check.get_xml_metadata():raise RuntimeError("Metadati XMP ancora presenti.")
        _verify_preserved(src,None,stage,None,cancel,progress)
        if digest(src,cancel)!=before:raise RuntimeError("Sorgente cambiato durante il lavoro.")
        _publish(stage,target,cancel)
    return {"source":str(src.path),"output":str(target),"pages":src.pages,"bookmarks":len(expected_toc if expected_toc is not None else original_toc),"bytes":target.stat().st_size}

def split_bookmarks(src,directory,level=1,*,progress=lambda *a:None,cancel=lambda:False):
    check_input(src)
    if type(level)is not int or not 1<=level<=20:raise ValueError("Livello segnalibri non valido.")
    editable=_editable(src.path,cancel)
    if editable.stamp!=src.stamp:raise RuntimeError("Sorgente cambiato: ricaricalo.")
    with opened(src.path,owner=True) as d:
        boundaries=sorted({p-1 for l,title,p in d.get_toc() if l==level and 1<p<=src.pages})
    if not boundaries:raise ValueError("Nessun segnalibro interno utile a dividere a questo livello.")
    s=load_source(src.path)
    if s.stamp!=src.stamp:raise RuntimeError("Sorgente cambiato: ricaricalo.")
    starts=[0]+boundaries;ends=boundaries+[src.pages]
    groups=tuple(tuple(PageRef(s,i) for i in range(a,b)) for a,b in zip(starts,ends))
    directory=Path(directory).resolve(strict=True)
    prefix=src.path.stem+"_capitolo";targets=split_targets(directory,prefix,len(groups))
    result=export(groups,targets,progress,cancel)
    return dict(result,outputs=[str(p) for p in targets],boundaries=[i+1 for i in boundaries])

@dataclass(frozen=True)
class Workflow:
    clean:bool=False
    optimize:bool=True
    archive:bool=False
    archive_dpi:int=300
    archive_ocr:bool=False
    language:str="ita+eng"
    def validate(self):
        if any(type(x)is not bool for x in (self.clean,self.optimize,self.archive,self.archive_ocr)):raise ValueError("Opzioni workflow non valide.")
        if not (self.clean or self.optimize or self.archive):raise ValueError("Scegli almeno una fase.")
        if type(self.archive_dpi)is not int or not 72<=self.archive_dpi<=600 or self.language not in LANGUAGES:raise ValueError("DPI o lingua non validi.")

def workflow_document(source,target,workflow,settings=Settings(),*,progress=lambda *a:None,cancel=lambda:False):
    workflow.validate();settings.validate()
    src=_editable(source,cancel);target=destination(target,(src,));before=digest(src,cancel)
    phases=[n for n,enabled in (("Pulizia",workflow.clean),("Compressione senza perdita",workflow.optimize),("PDF/A-2b",workflow.archive)) if enabled]
    report={"source":str(src.path),"output":str(target),"input_bytes":src.stamp[0],"input_pages":src.pages,"phases":[]}
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-workflow-",dir=target.parent) as tmp:
        folder=Path(tmp);current=src.path
        for i,name in enumerate(phases):
            _cancel(cancel);stage=folder/f"step-{i:02d}.pdf"
            def update(n,t,msg):progress(i+min(n/max(t,1),.98),len(phases),f"{name} · {msg}")
            if name=="Pulizia":details=process(current,stage,settings,update,cancel)
            elif name=="Compressione senza perdita":details=optimize(current,stage,Options(),update,cancel)
            else:
                details=archive_pdf(current,stage,dpi=workflow.archive_dpi,ocr=workflow.archive_ocr,language=workflow.language,progress=update,cancel=cancel)
                if not details["compliant"]:raise RuntimeError("Verifica PDF/A non superata.")
            # Strip temporary file paths from public report.
            details={k:v for k,v in details.items() if k not in ("source","output")}
            report["phases"].append({"name":name,"result":details})
            if current!=src.path:current.unlink()
            current=stage
        _cancel(cancel)
        with pdf.open(current) as d:
            if not d.is_pdf or d.needs_pass or not len(d):raise RuntimeError("PDF finale non valido.")
            n=len(d)
        _ensure_pages(current,n)
        if digest(src,cancel)!=before:raise RuntimeError("Originale modificato durante la procedura.")
        _publish(current,target,cancel)
    progress(len(phases),len(phases),"Copia finale pubblicata")
    return dict(report,output_pages=n,output_bytes=target.stat().st_size)

def workflow_batch(paths,directory,workflow,settings=Settings(),*,progress=lambda *a:None,cancel=lambda:False):
    workflow.validate();settings.validate()
    jobs=plan_outputs(paths,directory,"_elaborato",".pdf")
    return _batch(jobs,lambda s,t,p,c:workflow_document(s,t,workflow,settings,progress=p,cancel=c),progress,cancel)
