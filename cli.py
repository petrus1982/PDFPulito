import argparse
from engine import Settings, PagePlan, process
p=argparse.ArgumentParser(description="PDFPulito – pulizia offline dei PDF")
p.add_argument("input"); p.add_argument("output")
p.add_argument("--dpi",type=int,default=300)
p.add_argument("--mode",choices=["color","gray","bw"],default="color")
p.add_argument("--clean",type=int,default=45); p.add_argument("--contrast",type=int,default=10)
p.add_argument("--sharpen",type=int,default=25); p.add_argument("--quality",type=int,default=92)
for flag in ("deskew","despeckle","crop","blank","ocr","rasterize-all","auto-rotate","border-crop","spot-remove"):
    p.add_argument("--"+flag,action="store_true")
p.add_argument("--no-ocr-enhance",action="store_true",help="Disattiva l’ottimizzazione del riconoscimento OCR")
p.add_argument("--shadow",type=int,default=0,help="Correzione avanzata di ombre (0–100)")
p.add_argument("--paper-size",choices=["Originale","A3","A4","A5"],default="Originale",help="Uniforma tutte le pagine conservate")
p.add_argument("--format-orientation",choices=["Verticale","Orizzontale","Auto"],default="Verticale")
p.add_argument("--margin-mm",type=int,default=5,help="Margine minimo (mm), solo con formato scelto")
p.add_argument("--language",default="ita",help="Lingue OCR: ita, eng o ita+eng incluse")
p.add_argument("--whiten",type=int,default=0,help="Sbianca toni chiari quasi neutri (0–100)")
p.add_argument("--pages",default="tutte",help="Pagine da pulire, per es. 1,3-5 oppure nessuna")
p.add_argument("--delete-pages",default="",help="Pagine da eliminare, per es. 2,7-9 (prevale sulla pulizia)")
p.add_argument("--rotate-pages",default="",help="Rotazioni manuali in senso orario, es. 2:90,3:180,5:0 (0 blocca auto)")
if __name__=="__main__":
    a=p.parse_args()
    s=Settings(dpi=a.dpi,mode=a.mode,clean=a.clean,contrast=a.contrast,sharpen=a.sharpen,quality=a.quality,whiten=a.whiten,
        deskew=a.deskew,auto_rotate=a.auto_rotate,despeckle=a.despeckle,crop=a.crop,blank=a.blank,ocr=a.ocr,ocr_enhance=not a.no_ocr_enhance,
        preserve_text=not a.rasterize_all,language=a.language,border_crop=a.border_crop,shadow=a.shadow,spot_remove=a.spot_remove,
        paper_size=a.paper_size,format_orientation=a.format_orientation,margin_mm=a.margin_mm)
    try: print(process(a.input,a.output,s,lambda n,t,m:print(f"{n}/{t} {m}",flush=True),plan=PagePlan(a.pages,a.delete_pages,a.rotate_pages)))
    except KeyboardInterrupt: print("Interrotto. Ripetere il comando per riprendere dall’ultimo checkpoint completato."); raise SystemExit(130)
