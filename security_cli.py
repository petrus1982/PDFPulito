"""CLI for 1.0.0. Passwords are prompted, never command-line arguments."""
import argparse,getpass,json
from archive_security import archive_pdf,validate_pdfa,protect_pdf,decrypt_pdf,PERMISSIONS
from compare_convert import compare_pdfs,pdf_to_images,images_to_pdf,save_comparison

def main():
    parser=argparse.ArgumentParser(description="PDFPulito 1.0.0 — Archivio e sicurezza")
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("pdfa","protect","decrypt","compare","pdf-to-images","images-to-pdf","validate"):
        p=sub.add_parser(name);p.add_argument("source",nargs="+" if name=="images-to-pdf" else None)
        if name!="validate":p.add_argument("target")
        if name not in ("images-to-pdf","validate","decrypt"):p.add_argument("--source-password",action="store_true",help="Chiedi password proprietario")
        if name in ("pdfa","pdf-to-images","images-to-pdf","compare"):p.add_argument("--dpi",type=int,default=100 if name=="compare" else 300)
        if name in ("pdfa","pdf-to-images"):p.add_argument("--pages",default="tutte")
        if name=="pdfa":p.add_argument("--ocr",action="store_true");p.add_argument("--language",choices=("ita","eng","ita+eng"),default="ita+eng")
        if name=="protect":p.add_argument("--allow",nargs="*",choices=tuple(PERMISSIONS),default=list(PERMISSIONS))
        if name=="compare":p.add_argument("--password-b",action="store_true");p.add_argument("--threshold",type=int,default=15);p.add_argument("--report")
        if name=="pdf-to-images":p.add_argument("--format",choices=("PNG","JPEG","TIFF"),default="PNG");p.add_argument("--quality",type=int,default=95)
    a=parser.parse_args();pw=getpass.getpass("Password proprietario sorgente: ") if getattr(a,"source_password",False) else None
    def new_password(label):
        p=getpass.getpass(label+": ")
        if p!=getpass.getpass("Conferma: "):parser.error("Password non coincidenti.")
        return p
    if a.command=="pdfa":r=archive_pdf(a.source,a.target,dpi=a.dpi,ocr=a.ocr,language=a.language,password=pw,pages=a.pages)
    elif a.command=="validate":r=validate_pdfa(a.source)
    elif a.command=="protect":r=protect_pdf(a.source,a.target,new_password("Nuova password apertura"),new_password("Nuova password proprietario"),a.allow,source_password=pw)
    elif a.command=="decrypt":r=decrypt_pdf(a.source,a.target,getpass.getpass("Password proprietario: "))
    elif a.command=="compare":
        pwb=getpass.getpass("Password proprietario B: ") if a.password_b else None
        r=compare_pdfs(a.source,a.target,dpi=a.dpi,threshold=a.threshold,password_a=pw,password_b=pwb)
        if a.report:save_comparison(r,a.report)
    elif a.command=="pdf-to-images":r=pdf_to_images(a.source,a.target,format=a.format,dpi=a.dpi,quality=a.quality,password=pw,pages=a.pages)
    else:r=images_to_pdf(a.source,a.target,dpi=a.dpi)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    if a.command=="validate" and not r["compliant"]:raise SystemExit(2)
if __name__=="__main__":main()
