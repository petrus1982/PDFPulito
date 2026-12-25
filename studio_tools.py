"""Local, read-only Studio analysis and explicit session persistence."""
from __future__ import annotations
import dataclasses, json, os, tempfile, math
from datetime import datetime
from pathlib import Path
import numpy as np
import pymupdf as pdf
from engine import (Settings, PagePlan, is_encrypted_pdf, is_digital, page_image,
                    add_cleaned, copy_page, rotation_decision, check_ocr, Cancelled)

MAX_SESSION_BYTES=2*1024*1024
MAX_FILES=1000

class PlanHistory:
    """Undo/redo only proposed page changes, never an already saved PDF."""
    def __init__(self, limit=40):self.limit=limit;self.past=[];self.future=[]
    def record(self,path,old,new):
        if old==new:return
        self.past.append((path,old,new));self.past=self.past[-self.limit:];self.future.clear()
    def forget(self,path):
        self.past=[r for r in self.past if r[0]!=path];self.future=[r for r in self.future if r[0]!=path]
    def undo(self):
        if not self.past:return None
        item=self.past.pop();self.future.append(item);return item[0],item[1]
    def redo(self):
        if not self.future:return None
        item=self.future.pop();self.past.append(item);return item[0],item[2]

def atomic_write(path,data,*,replace=False):
    path=Path(path);raw=json.dumps(data,ensure_ascii=False,indent=2).encode('utf-8')
    if len(raw)>MAX_SESSION_BYTES:raise ValueError('Sessione troppo grande.')
    if path.is_symlink():raise ValueError('Destinazione non valida.')
    fd,tmp=tempfile.mkstemp(prefix='.pdfpulito-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        if replace:os.replace(tmp,path)
        else:
            # Never overwrite existing files, including on an intervening race.
            try:os.link(tmp,path)
            except OSError:
                created=False
                try:
                    with path.open('xb') as f:created=True;f.write(raw);f.flush();os.fsync(f.fileno())
                except BaseException:
                    if created:path.unlink(missing_ok=True)
                    raise
    finally:
        Path(tmp).unlink(missing_ok=True)

def source_stamp(path):
    st=Path(path).stat();return {'size':st.st_size,'mtime_ns':st.st_mtime_ns}

def save_session(target,files,plans,settings,directory,page=1):
    settings.validate()
    if len(files)>MAX_FILES:raise ValueError('Troppi documenti nella sessione.')
    entries=[]
    for src in files:
        src=Path(src).resolve(strict=True)
        with pdf.open(src) as d:
            if not d.is_pdf or is_encrypted_pdf(d) or not len(d):raise ValueError(str(src))
            plan=plans.get(src,PagePlan());plan.resolve(len(d))
        entries.append({'path':str(src),'stamp':source_stamp(src),'plan':dataclasses.asdict(plan)})
    atomic_write(target,{'schema':1,'files':entries,'settings':dataclasses.asdict(settings),'directory':str(directory),'page':page})

def load_session(path):
    p=Path(path)
    if p.stat().st_size>MAX_SESSION_BYTES:raise ValueError('Sessione troppo grande.')
    data=json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('schema')!=1:raise ValueError('Sessione non valida.')
    raw=data.get('settings');defaults=dataclasses.asdict(Settings())
    if isinstance(raw,dict) and set(raw)==set(defaults)-{'ocr_enhance'}:raw={**raw,'ocr_enhance':False}
    if not isinstance(raw,dict) or set(raw)!=set(defaults) or any(type(raw[k]) is not type(v) for k,v in defaults.items()):raise ValueError('Impostazioni sessione non valide.')
    settings=Settings(**raw);settings.validate()
    directory=data.get('directory','');page=data.get('page',1);entries=data.get('files')
    if not isinstance(directory,str) or type(page) is not int or page<1 or not isinstance(entries,list) or len(entries)>MAX_FILES:raise ValueError('Sessione non valida.')
    # Validate everything before changing the current queue. No file is written.
    files=[];plans={}
    for e in entries:
        src=Path(e['path'])
        if not src.is_absolute() or src.suffix.casefold()!='.pdf':raise ValueError('Sessione non valida.')
        src=src.resolve(strict=True)
        if src in plans or source_stamp(src)!=e['stamp']:raise ValueError('Documento modificato o duplicato: '+str(src))
        raw=e['plan']
        if not isinstance(raw,dict) or set(raw)!={'clean','delete','rotations'} or any(not isinstance(v,str) or len(v)>100000 for v in raw.values()):raise ValueError('Selezione non valida.')
        plan=PagePlan(**raw)
        with pdf.open(src) as d:
            if not d.is_pdf or is_encrypted_pdf(d) or not len(d):raise ValueError(str(src))
            plan.resolve(len(d))
        files.append(src);plans[src]=plan
    return files,plans,settings,directory,page

def inspect_page(source,index,settings):
    """Assess a bounded raster. Heuristic advice is never applied automatically."""
    with pdf.open(source) as d:
        if not d.is_pdf or is_encrypted_pdf(d):raise ValueError('PDF non valido o cifrato.')
        p=d[index]; digital=is_digital(p);im,_=page_image(p,settings,True)
    im.thumbnail((512,512)); a=np.asarray(im.convert('L'),dtype=np.float32)
    lo,hi=np.percentile(a,[5,95]); border=np.concatenate([a[0],a[-1],a[:,0],a[:,-1]])
    background=float(np.percentile(a,85)); contrast=float(hi-lo); uneven=float(np.percentile(border,90)-np.percentile(border,10))
    if digital: label='Pagina digitale: testo conservato'; suggested={}
    elif uneven>55 and background<240:label='Fondo irregolare';suggested={'shadow':55,'clean':35}
    elif background<210:label='Fondo scuro';suggested={'clean':55,'whiten':25}
    elif contrast<45:label='Contrasto ridotto';suggested={'contrast':20,'sharpen':20}
    else:label='Scansione leggibile';suggested={'clean':25,'sharpen':15}
    return {'label':label,'background':round(background),'contrast':round(contrast),'uneven':round(uneven),'suggested':suggested}

def sample_indices(total,maximum=5):
    if total<=0:return ()
    n=min(total,maximum);return tuple(round(i*(total-1)/max(1,n-1)) for i in range(n))

def estimate_size(source,settings,plan,cancel=lambda:False):
    """Measure compressed output for up to 5 pages using existing processing.
    Extrapolation is not an output-size guarantee (shared resources, OCR, images vary).
    """
    settings.validate();sizes=[];stamp=source_stamp(source)
    with pdf.open(source) as doc:
        if not doc.is_pdf or is_encrypted_pdf(doc) or not len(doc):raise ValueError('PDF non valido o cifrato.')
        selected,deleted=plan.resolve(len(doc));manual=plan.rotation_map(len(doc));total=len(doc)-len(deleted)
        # Select evenly-spaced retained indexes without a huge expanded list.
        targets=set(sample_indices(total));chosen=[];n=0
        for i in range(len(doc)):
            if i%1024==0 and cancel():raise Cancelled()
            if i in deleted:continue
            if n in targets:chosen.append(i)
            n+=1
            if len(chosen)==len(targets):break
        tess=check_ocr(settings) if settings.ocr else None
        orient=check_ocr(dataclasses.replace(settings,language='ita+eng')) if settings.auto_rotate and any(i not in manual for i in chosen) else None
        for i in chosen:
            if cancel():raise Cancelled()
            p=doc[i];angle,_=rotation_decision(p,settings,manual.get(i),orient,cancel)
            with pdf.open() as out:
                if (selected is not None and i not in selected) or settings.preserve_text and is_digital(p):copy_page(out,doc,i,settings,angle)
                else:add_cleaned(out,p,settings,tess,angle)
                sizes.append(len(out.tobytes(garbage=3,deflate=True)) if len(out) else 0)
        if source_stamp(source)!=stamp:raise ValueError('Documento modificato durante la stima.')
    return {'samples':len(sizes),'total':total,'estimated_bytes':round(sum(sizes)*total/max(1,len(sizes))),'sample_sizes':sizes}

def update_history(path,successes,errors,stopped):
    path=Path(path);entries=read_history(path)
    entries.append({'at':datetime.now().astimezone().isoformat(timespec='seconds'),'successes':successes[:30],'errors':errors[:30],'stopped':bool(stopped)})
    path.parent.mkdir(parents=True,exist_ok=True)
    atomic_write(path,entries[-100:],replace=True)

def read_history(path):
    p=Path(path)
    try:
        if p.stat().st_size>MAX_SESSION_BYTES:return []
        d=json.loads(p.read_text(encoding='utf-8'));return [r for r in d if isinstance(r,dict) and isinstance(r.get('at'),str) and isinstance(r.get('successes'),list) and isinstance(r.get('errors'),list)][-100:] if isinstance(d,list) else []
    except (OSError,ValueError):return []
