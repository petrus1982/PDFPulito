"""Non-destructive, offline PDF imposition and printable overlays.
Coordinates are in displayed paper space (top-left, points); no full-page
rasterization takes place. Front/back pairing mirrors cell positions, never the
content itself. Preview and output use the very same sheet renderer.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from pathlib import Path
from contextlib import ExitStack
from collections import defaultdict
import io, math, os, tempfile, hashlib
import pymupdf as pdf
from PIL import Image,ImageOps
from engine import parse_ranges
from optimize import PAPER
from restoration import MM_TO_PT
from organizer import (catalog, _sources, open_source, _fingerprint, _publish, _cancel)

MODES=("Sequenziale","Ripetizione","Fronte-retro abbinato","Taglio in pile","Libretto")
DUPLEX=("Solo fronte","Lato lungo","Lato corto")
POSITION=("Alto sinistra","Alto centro","Alto destra","Centro","Basso sinistra","Basso centro","Basso destra")
FONT=Path(__file__).resolve().parent/"assets"/"fonts"/"DejaVuSans.ttf"
COLORS={"Nero":(0,0,0),"Grigio":(.35,.35,.35),"Rosso":(.73,.09,.13),"Blu":(.10,.24,.55),"Bianco":(1,1,1)}

@dataclass(frozen=True)
class PrintOptions:
    mode:str="Sequenziale"
    paper:str="A4"
    width_mm:float=210.0
    height_mm:float=297.0
    orientation:str="Verticale"
    rows:int=2
    cols:int=2
    margin_mm:float=8.0
    gap_mm:float=8.0
    binding_mm:float=0.0
    duplex:str="Solo fronte"
    copies:int=1
    pages:str="tutte"
    sizing:str="Adatta al riquadro"
    item_width_mm:float=85.0
    item_height_mm:float=55.0
    auto_rotate:bool=True
    signature_sheets:int=0
    marks:bool=False
    mark_mm:float=3.0
    number:str="Nessuna"
    number_start:int=1
    number_prefix:str=""
    number_position:str="Basso centro"
    number_size:float=9.0
    watermark:str=""
    watermark_size:float=40.0
    watermark_angle:int=45
    watermark_opacity:float=.20
    watermark_color:str="Grigio"
    stamp:str=""
    stamp_position:str="Alto destra"
    stamp_size:float=12.0
    stamp_color:str="Rosso"
    logo_percent:float=20.0
    logo_position:str="Alto sinistra"
    sides:str="Tutte"
    def validate(self):
        if self.mode not in MODES or self.duplex not in DUPLEX:raise ValueError("Modalità di stampa non valida.")
        if self.paper not in (*PAPER,"Personalizzato") or self.orientation not in ("Verticale","Orizzontale"):raise ValueError("Formato foglio non valido.")
        if self.sizing not in ("Adatta al riquadro","Dimensione reale","Formato personalizzato"):raise ValueError("Dimensione elemento non valida.")
        if self.number not in ("Nessuna","Pagina logica","Facciata") or self.sides not in ("Tutte","Solo fronti","Solo retri"):raise ValueError("Numerazione o facciate non valide.")
        for n,lo,hi,label in ((self.rows,1,8,"Righe"),(self.cols,1,8,"Colonne"),(self.copies,1,10000,"Copie"),(self.signature_sheets,0,64,"Fogli fascicolo"),(self.number_start,0,999999,"Numero iniziale"),(self.watermark_angle,-90,90,"Angolo")):
            if type(n) is not int or not lo<=n<=hi:raise ValueError(f"{label}: da {lo} a {hi}.")
        if self.rows*self.cols>64:raise ValueError("Massimo 64 elementi per facciata.")
        if self.mode=="Libretto" and (self.rows,self.cols,self.orientation,self.duplex)!=(1,2,"Orizzontale","Lato corto"):raise ValueError("Libretto: 1 riga, 2 colonne, foglio orizzontale, ribaltamento lato corto.")
        if self.mode=="Libretto" and self.sizing!="Adatta al riquadro":raise ValueError("Libretto: usa Adatta al riquadro.")
        if self.mode=="Fronte-retro abbinato" and self.duplex=="Solo fronte":raise ValueError("Scegli il lato di ribaltamento per le coppie fronte-retro.")
        if self.mode not in ("Ripetizione","Fronte-retro abbinato","Taglio in pile") and self.copies!=1:raise ValueError("Copie multiple: usa Ripetizione, Fronte-retro abbinato o Taglio in pile.")
        if self.mode=="Ripetizione" and self.duplex!="Solo fronte":raise ValueError("Per ripetere una coppia fronte-retro usa Fronte-retro abbinato.")
        if self.duplex=="Solo fronte" and self.sides!="Tutte":raise ValueError("La selezione delle facciate richiede il fronte-retro.")
        if self.sides not in ("Tutte","Solo fronti","Solo retri"):raise ValueError("Facciate non valide.")
        for n,lo,hi,label in ((self.width_mm,10,2000,"Larghezza foglio"),(self.height_mm,10,2000,"Altezza foglio"),(self.item_width_mm,5,2000,"Larghezza elemento"),(self.item_height_mm,5,2000,"Altezza elemento"),(self.margin_mm,0,500,"Margine"),(self.gap_mm,0,500,"Distanza"),(self.binding_mm,0,500,"Rilegatura"),(self.mark_mm,.5,20,"Riferimenti di taglio"),(self.number_size,4,100,"Dimensione numeri"),(self.stamp_size,4,200,"Dimensione timbro"),(self.watermark_size,4,500,"Dimensione filigrana"),(self.watermark_opacity,.05,1,"Opacità filigrana"),(self.logo_percent,5,90,"Dimensione logo")):
            if type(n) not in (int,float) or not math.isfinite(n) or not lo<=n<=hi:raise ValueError(f"{label}: da {lo} a {hi}.")
        if type(self.auto_rotate) is not bool or type(self.marks) is not bool:raise ValueError("Opzione booleana non valida.")
        for value in (self.number_position,self.stamp_position,self.logo_position):
            if value not in POSITION:raise ValueError("Posizione di testo/logo non valida.")
        if self.watermark_color not in COLORS or self.stamp_color not in COLORS:raise ValueError("Colore non valido.")
        for text,limit in ((self.watermark,200),(self.stamp,200),(self.number_prefix,50),(self.pages,10000)):
            if not isinstance(text,str) or len(text)>limit or any(ord(c)<32 for c in text):raise ValueError("Testo/intervallo non valido: una sola riga.")
        if self.number=="Facciata" and self.margin_mm<3:raise ValueError("Numerazione facciata: usa almeno 3 mm di margine esterno.")
        w,h=sheet_size(self)
        grid_cells(self,w,h,False)
        if self.duplex!="Solo fronte":grid_cells(self,w,h,True)
        if self.marks:
            clearance=self.mark_mm+.5
            if self.margin_mm+1e-8<clearance:raise ValueError(f"Per i riferimenti di taglio serve un margine di almeno {clearance:g} mm.")
            if (self.rows>1 or self.cols>1) and self.gap_mm+1e-8<2*clearance:raise ValueError(f"Per i riferimenti di taglio usa una distanza di almeno {2*clearance:g} mm.")
            if self.number=="Facciata" and self.margin_mm-clearance<3:raise ValueError("Per numero facciata e taglio lascia almeno 3 mm oltre i riferimenti.")
        if self.sizing=="Formato personalizzato":
            cell=grid_cells(self,w,h,False)[0];cw,ch=cell.width/MM_TO_PT,cell.height/MM_TO_PT
            if self.item_width_mm>cw+1e-6 or self.item_height_mm>ch+1e-6:raise ValueError(f"Formato elemento non entra nella griglia (riquadro {cw:.1f}×{ch:.1f} mm).")

PRESETS={
    "4 pagine su A4":PrintOptions(),
    "2 pagine A5 su A4":PrintOptions(rows=2,cols=1,orientation="Verticale",margin_mm=0,gap_mm=0),
    "8 biglietti 85×55 su A4":PrintOptions(mode="Ripetizione",rows=4,cols=2,copies=8,sizing="Formato personalizzato",marks=True),
    "8 biglietti fronte-retro":PrintOptions(mode="Fronte-retro abbinato",rows=4,cols=2,copies=8,sizing="Formato personalizzato",duplex="Lato lungo",marks=True),
    "4 pile fronte-retro":PrintOptions(mode="Taglio in pile",rows=2,cols=2,duplex="Lato lungo",marks=True),
    "Libretto A4 → A5":PrintOptions(mode="Libretto",rows=1,cols=2,orientation="Orizzontale",duplex="Lato corto",margin_mm=0,gap_mm=0,auto_rotate=False),
    "Numerazione A4":PrintOptions(rows=1,cols=1,number="Pagina logica",margin_mm=6),
}

def sheet_size(o):
    a,b=(o.width_mm,o.height_mm) if o.paper=="Personalizzato" else PAPER[o.paper]
    lo,hi=sorted((a,b));w,h=(hi,lo) if o.orientation=="Orizzontale" else (lo,hi)
    return w*MM_TO_PT,h*MM_TO_PT

def mirror_x(o,w,h):
    return (w<=h) == (o.duplex=="Lato lungo")

def grid_cells(o,w,h,back):
    m=o.margin_mm*MM_TO_PT;gap=o.gap_mm*MM_TO_PT;bind=o.binding_mm*MM_TO_PT
    x0,y0,x1,y1=m,m,w-m,h-m
    gx,gy=gap,gap
    if o.mode=="Libretto":gx+=2*bind
    elif o.duplex=="Solo fronte" or mirror_x(o,w,h):
        if back:x1-=bind
        else:x0+=bind
    else:
        if back:y1-=bind
        else:y0+=bind
    cw=(x1-x0-(o.cols-1)*gx)/o.cols;ch=(y1-y0-(o.rows-1)*gy)/o.rows
    if cw<5*MM_TO_PT or ch<5*MM_TO_PT:raise ValueError("Margini, rilegatura o griglia lasciano meno di 5 mm per elemento.")
    return tuple(pdf.Rect(x0+c*(cw+gx),y0+r*(ch+gy),x0+c*(cw+gx)+cw,y0+r*(ch+gy)+ch) for r in range(o.rows) for c in range(o.cols))

def reflect_slots(items,o,w,h):
    new=[None]*len(items);horizontal=mirror_x(o,w,h)
    for i,ref in enumerate(items):
        r,c=divmod(i,o.cols)
        j=r*o.cols+(o.cols-1-c) if horizontal else (o.rows-1-r)*o.cols+c
        new[j]=ref
    return tuple(new)

@dataclass(frozen=True)
class Face:
    sheet:int
    back:bool
    slots:tuple  # logical indexes or None, position is the visible side

@dataclass(frozen=True)
class Plan:
    refs:tuple
    faces:tuple
    options:PrintOptions
    w:float
    h:float
    @property
    def output_faces(self):
        return tuple((i,f) for i,f in enumerate(self.faces) if self.options.sides=="Tutte" or (f.back==(self.options.sides=="Solo retri")))
    @property
    def sheets(self):return max(f.sheet for f in self.faces)

def make_plan(refs,o):
    o.validate()
    if not refs:raise ValueError("Aggiungi almeno un PDF.")
    selected=parse_ranges(o.pages,len(refs),all_allowed=True)
    refs=tuple(refs[i] for i in range(len(refs)) if selected is None or i in selected)
    if not refs:raise ValueError("Nessuna pagina selezionata.")
    n=len(refs);cap=o.rows*o.cols;w,h=sheet_size(o)
    paired=o.mode=="Fronte-retro abbinato" or (o.mode=="Taglio in pile" and o.duplex!="Solo fronte")
    units=(n+1)//2 if paired else n
    # Guard accidental enormous jobs before allocating repeated refs.
    if units*o.copies>1_000_000:raise ValueError("Massimo un milione di elementi per composizione; dividi il lavoro.")
    faces=[]
    def add(sheet,back,slots):faces.append(Face(sheet,back,tuple(slots)))
    def pad(items):return tuple(items)+(None,)*(cap-len(items))
    if o.mode=="Libretto":
        sig=4*o.signature_sheets or n
        sheet=0
        for start in range(0,n,sig):
            pages=list(range(start,min(n,start+sig)));pages.extend([None]*((-len(pages))%4))
            k=len(pages)
            for i in range(k//4):
                sheet+=1
                add(sheet,False,(pages[k-1-2*i],pages[2*i]))
                add(sheet,True,(pages[2*i+1],pages[k-2-2*i]))
    elif paired:
        sequence=tuple(i for i in range(units) for _ in range(o.copies))
        sheets=(len(sequence)+cap-1)//cap
        for s in range(sheets):
            if o.mode=="Taglio in pile":
                items=[sequence[s+j*sheets] if s+j*sheets<len(sequence) else None for j in range(cap)]
            else:items=pad(sequence[s*cap:(s+1)*cap])
            front=tuple(None if i is None else i*2 for i in items)
            back=tuple(None if i is None or i*2+1>=n else i*2+1 for i in items)
            add(s+1,False,front);add(s+1,True,reflect_slots(back,o,w,h))
    elif o.mode=="Taglio in pile":
        sequence=tuple(i for i in range(n) for _ in range(o.copies));sheets=(len(sequence)+cap-1)//cap
        for s in range(sheets):add(s+1,False,tuple(sequence[s+j*sheets] if s+j*sheets<len(sequence) else None for j in range(cap)))
    else:
        sequence=tuple(i for i in range(n) for _ in range(o.copies))
        count=(len(sequence)+cap-1)//cap;duplex=o.duplex!="Solo fronte"
        for i in range(count):add(i//2+1 if duplex else i+1,duplex and i%2==1,pad(sequence[i*cap:(i+1)*cap]))
        if duplex and count%2:add(count//2+1,True,(None,)*cap)
    # Bound total slot data too; large grids may have few items.
    if len(faces)*cap>2_000_000:raise ValueError("Composizione troppo grande: dividi il lavoro.")
    return Plan(refs,tuple(faces),o,w,h)

def _center(cell,w,h):
    return pdf.Rect((cell.x0+cell.x1-w)/2,(cell.y0+cell.y1-h)/2,(cell.x0+cell.x1+w)/2,(cell.y0+cell.y1+h)/2)

def placement(cell,w,h,o):
    """Return exact trim frame, centered content rectangle, rotation (clockwise 90)."""
    if w<=0 or h<=0:raise ValueError("Pagina con geometria non valida.")
    if o.sizing=="Formato personalizzato":frame=_center(cell,o.item_width_mm*MM_TO_PT,o.item_height_mm*MM_TO_PT)
    elif o.sizing=="Adatta al riquadro":frame=pdf.Rect(cell)
    else:
        fit=w<=cell.width+1e-4 and h<=cell.height+1e-4
        if fit:return _center(cell,w,h),_center(cell,w,h),0
        if o.auto_rotate and h<=cell.width+1e-4 and w<=cell.height+1e-4:return _center(cell,h,w),_center(cell,h,w),90
        raise ValueError(f"Pagina {w/MM_TO_PT:.1f}×{h/MM_TO_PT:.1f} mm non entra al 100% nel riquadro {cell.width/MM_TO_PT:.1f}×{cell.height/MM_TO_PT:.1f} mm.")
    scale=min(frame.width/w,frame.height/h)
    rot=0
    if o.auto_rotate and min(frame.width/h,frame.height/w)>scale+1e-6:
        w,h=h,w;rot=90;scale=min(frame.width/w,frame.height/h)
    return frame,_center(frame,w*scale,h*scale),rot

def _paired(o):return o.mode=="Fronte-retro abbinato" or (o.mode=="Taglio in pile" and o.duplex!="Solo fronte")

def preflight(plan,progress=lambda *a:None,cancel=lambda:False):
    """Validate all physical sizes and actual paired trim alignment before export."""
    sizes={};signed=0
    # Only open each source once for its page geometries; inspect flags once.
    grouped=defaultdict(list)
    for i,ref in enumerate(plan.refs):grouped[ref.source].append((i,ref.index))
    for src,refs in grouped.items():
        _cancel(cancel)
        with open_source(src) as doc:
            if doc.get_sigflags()>0:signed+=1
            for i,j in refs:
                _cancel(cancel);p=doc[j];sizes[i]=(p.rect.width,p.rect.height)
    frames={};o=plan.options
    for i,face in enumerate(plan.faces):
        _cancel(cancel);cells=grid_cells(o,plan.w,plan.h,face.back)
        for j,logical in enumerate(face.slots):
            if logical is None:continue
            frame,_,_=placement(cells[j],*sizes[logical],o)
            if _paired(o) and o.sizing=="Dimensione reale":
                key=logical//2
                dims=(frame.width,frame.height)
                if key in frames and any(abs(a-b)>.1*MM_TO_PT for a,b in zip(frames[key],dims)):
                    raise ValueError("In una coppia fronte-retro le misure reali non coincidono. Usa Formato personalizzato o Adatta al riquadro.")
                frames[key]=dims
        if i%50==0:progress(i,len(plan.faces),"Verifica geometrie")
    return {"signed_sources":signed,"source_pages":len(plan.refs),"sheets":plan.sheets,"faces":len(plan.faces),"output_faces":len(plan.output_faces),"blank_slots":sum(x is None for f in plan.faces for x in f.slots)}

def _validate_text(font,text):
    if any(not font.has_glyph(ord(c)) for c in text if not c.isspace()):
        raise ValueError("Il testo contiene caratteri non disponibili nel font incluso. Usa caratteri latini, greci, cirillici o altri caratteri supportati.")

def _anchor(rect,width,height,position,pad=2*MM_TO_PT):
    x=rect.x0+pad if position.endswith("sinistra") else rect.x1-pad-width if position.endswith("destra") else (rect.x0+rect.x1-width)/2
    y=rect.y0+pad if position.startswith("Alto") else rect.y1-pad-height if position.startswith("Basso") else (rect.y0+rect.y1-height)/2
    return x,y

def _text(page,frame,text,size,position,font,color=(0,0,0),opacity=1,angle=0):
    if not text:return
    _validate_text(font,text)
    a=math.radians(angle);c,s=abs(math.cos(a)),abs(math.sin(a))
    width=font.text_length(text,fontsize=1);height=font.ascender-font.descender
    pad=min(2*MM_TO_PT,frame.width*.04,frame.height*.04)
    maxw=max(1,frame.width-2*pad);maxh=max(1,frame.height-2*pad)
    size=min(size,maxw/max(.01,width*c+height*s),maxh/max(.01,width*s+height*c))
    if size<1:raise ValueError("Testo troppo lungo per il riquadro.")
    tw=width*size;th=height*size
    if angle:
        x=(frame.x0+frame.x1-tw)/2;y=(frame.y0+frame.y1-th)/2
        origin=pdf.Point((frame.x0+frame.x1)/2,(frame.y0+frame.y1)/2)
        morph=(origin,pdf.Matrix(angle))
    else:
        x,y=_anchor(frame,tw,th,position,pad);morph=None
    page.insert_text(pdf.Point(x,y+font.ascender*size),text,fontname="PDFPulitoSans",fontfile=str(FONT),fontsize=size,color=color,fill_opacity=opacity,morph=morph)

def read_logo(path):
    if not path:return None
    p=Path(path).resolve(strict=True)
    if p.stat().st_size>40*1024*1024:raise ValueError("Logo troppo grande: massimo 40 MB.")
    # Read a snapshot, never change the user's image. Constrain decoder work.
    with Image.open(p) as original:
        if original.format not in ("PNG","JPEG"):raise ValueError("Logo: scegli un PNG o JPEG.")
        w,h=original.size
        if w*h>20_000_000:raise ValueError("Logo troppo grande: massimo 20 megapixel.")
        im=ImageOps.exif_transpose(original).convert("RGBA")
        im.thumbnail((1800,1800),Image.Resampling.LANCZOS)
        b=io.BytesIO();im.save(b,"PNG");return (b.getvalue(),im.width,im.height)

def marks_for(frame,length,offset=.5*MM_TO_PT):
    x0,y0,x1,y1=frame
    return (((x0-length-offset,y0),(x0-offset,y0)),((x1+offset,y0),(x1+length+offset,y0)),
            ((x0-length-offset,y1),(x0-offset,y1)),((x1+offset,y1),(x1+length+offset,y1)),
            ((x0,y0-length-offset),(x0,y0-offset)),((x1,y0-length-offset),(x1,y0-offset)),
            ((x0,y1+offset),(x0,y1+length+offset)),((x1,y1+offset),(x1,y1+length+offset)))

def _place_source(out,slot,doc,idx,rotation):
    # Annotated or rotated pages are normalized in a short-lived source PDF;
    # vector graphics and text remain PDF objects, and visible annotations bake.
    p=doc[idx]
    if p.rotation or p.first_annot is not None or p.first_widget is not None:
        with pdf.open() as tmp:
            tmp.insert_pdf(doc,from_page=idx,to_page=idx,links=False,annots=True,widgets=True)
            tmp.bake(annots=True,widgets=True)
            p=tmp[0]
            if p.rotation:p.remove_rotation()
            if p.get_contents():out.show_pdf_page(slot,tmp,0,keep_proportion=True,rotate=-rotation)
    elif p.get_contents():out.show_pdf_page(slot,doc,idx,keep_proportion=True,rotate=-rotation)

def render_face(target,plan,index,docs,logo=None,font=None,cancel=lambda:False):
    o=plan.options;face=plan.faces[index]
    out=target.new_page(width=plan.w,height=plan.h)
    cells=grid_cells(o,plan.w,plan.h,face.back);mark_paths=set()
    for j,logical in enumerate(face.slots):
        _cancel(cancel)
        if logical is None:continue
        ref=plan.refs[logical];doc=docs[ref.source];p=doc[ref.index]
        frame,content,rotation=placement(cells[j],p.rect.width,p.rect.height,o)
        _place_source(out,content,doc,ref.index,rotation)
        if o.watermark:_text(out,frame,o.watermark,o.watermark_size,"Centro",font,COLORS[o.watermark_color],o.watermark_opacity,o.watermark_angle)
        if o.stamp:_text(out,frame,o.stamp,o.stamp_size,o.stamp_position,font,COLORS[o.stamp_color])
        if logo:
            data,w,h=logo
            scale=min(frame.width*o.logo_percent/100/w,frame.height*o.logo_percent/100/h)
            lw,lh=w*scale,h*scale
            pad=min(2*MM_TO_PT,frame.width*.02,frame.height*.02)
            x,y=_anchor(frame,lw,lh,o.logo_position,pad)
            out.insert_image(pdf.Rect(x,y,x+lw,y+lh),stream=data)
        if o.number=="Pagina logica":_text(out,frame,o.number_prefix+str(o.number_start+logical),o.number_size,o.number_position,font)
        if o.marks:
            for a,b in marks_for(frame,o.mark_mm*MM_TO_PT):
                # Deduplicate shared line endpoints and use true physical coordinates.
                key=tuple(round(v,5) for pt in (a,b) for v in pt)
                if key not in mark_paths:
                    mark_paths.add(key);out.draw_line(a,b,color=(0,0,0),width=.35)
    if o.number=="Facciata":
        m=(o.margin_mm-(o.mark_mm+.5 if o.marks else 0))*MM_TO_PT
        band=pdf.Rect(0,0,plan.w,m) if o.number_position.startswith("Alto") else pdf.Rect(0,plan.h-m,plan.w,plan.h)
        pos=o.number_position if o.number_position!="Centro" else "Basso centro"
        # Fit inside outer band; numbers share the same face identity when split.
        _text(out,band,o.number_prefix+str(o.number_start+index),o.number_size,pos,font)
    return out

def _font(o):
    font=pdf.Font(fontfile=str(FONT)) if o.number!="Nessuna" or o.stamp or o.watermark else None
    if font:
        for text in (o.number_prefix,o.stamp,o.watermark):_validate_text(font,text)
    return font

def build_plan(paths,o,cancel=lambda:False):return make_plan(catalog(paths,cancel),o)

def preview(paths,o,face_index=0,logo_path=None,cancel=lambda:False):
    plan=build_plan(paths,o,cancel);info=preflight(plan,cancel=cancel)
    selected=plan.output_faces
    if face_index<0 or face_index>=len(selected):raise ValueError(f"Facciata fuori intervallo (1–{len(selected)}).")
    index,face=selected[face_index];logo=read_logo(logo_path);font=_font(o)
    with ExitStack() as stack,pdf.open() as target:
        refs={plan.refs[j].source for j in face.slots if j is not None}
        docs={src:stack.enter_context(open_source(src)) for src in refs}
        p=render_face(target,plan,index,docs,logo,font,cancel)
        scale=min(144/72,math.sqrt(2_000_000/(plan.w*plan.h))*.99)
        pix=p.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False)
        image=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    return image,dict(info,index=face_index+1,sheet=face.sheet,back=face.back,slots=tuple(None if x is None else x+1 for x in face.slots),width_mm=plan.w/MM_TO_PT,height_mm=plan.h/MM_TO_PT)

def export(plan,target,logo_path=None,progress=lambda *a:None,cancel=lambda:False):
    target=Path(target)
    if target.is_symlink() or target.exists():raise FileExistsError(f"Destinazione esistente: {target.name}")
    target=target.resolve()
    if target.suffix.casefold()!=".pdf" or not target.parent.is_dir():raise ValueError("Scegli un nuovo PDF in una cartella esistente.")
    sources=_sources(plan.refs)
    if target in {s.path for s in sources}:raise ValueError("Non sovrascrivere i sorgenti.")
    info=preflight(plan,progress,cancel);logo=read_logo(logo_path);font=_font(plan.options)
    out_faces=plan.output_faces;total=len(out_faces)
    before={}
    for s in sources:
        progress(0,total,f"Verifica SHA-256: {s.path.name}");before[s]=_fingerprint(s,cancel)
    with tempfile.TemporaryDirectory(prefix=".pdfpulito-print-",dir=target.parent) as temp:
        path=Path(temp)/"imposizione.pdf"
        batch=max(1,min(6,12//(plan.options.rows*plan.options.cols)))
        for start in range(0,total,batch):
            _cancel(cancel);portion=out_faces[start:start+batch]
            with ExitStack() as stack,pdf.open() as chunk:
                refs={plan.refs[j].source for _,face in portion for j in face.slots if j is not None}
                docs={src:stack.enter_context(open_source(src)) for src in refs}
                for offset,(idx,face) in enumerate(portion):
                    render_face(chunk,plan,idx,docs,logo,font,cancel)
                    progress(start+offset+1,total,f"Foglio {face.sheet}, {'retro' if face.back else 'fronte'}")
                _cancel(cancel)
                if start==0:chunk.save(path,garbage=2,deflate=False)
                else:
                    with pdf.open(path) as final:
                        final.insert_pdf(chunk,links=False,annots=False,widgets=False);final.saveIncr()
            # Bound resource retention in the native cache after the closed batch.
            pdf.TOOLS.store_shrink(100)
        with pdf.open(path) as check:
            if len(check)!=total:raise RuntimeError("Numero facciate non valido.")
            for p in check:
                _cancel(cancel)
                if abs(p.rect.width-plan.w)>.01 or abs(p.rect.height-plan.h)>.01:raise RuntimeError("Formato di uscita inatteso.")
        for s in sources:
            progress(total,total,f"Verifica finale: {s.path.name}")
            if _fingerprint(s,cancel)!=before[s]:raise RuntimeError("Sorgente cambiato durante la preparazione.")
        _publish(path,target,cancel)
    return dict(info,bytes=target.stat().st_size,destination=str(target))
