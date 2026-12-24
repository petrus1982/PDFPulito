"""Reproducible, offline end-to-end OCR test using synthetic image-only pages."""
import hashlib,io,os,tempfile,time,json
from pathlib import Path
import pymupdf as pdf
from PIL import Image,ImageDraw
from engine import Settings,process
def main():
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/"test_scansioni.pdf"; out=Path(td)/"test_ocr.pdf"
        with pdf.open() as doc:
            for i in range(12):
                im=Image.new("RGB",(1240,1754),(245,244,240))
                draw=ImageDraw.Draw(im)
                draw.text((100,160),f"DOCUMENTO ITALIANO {i+1:02d}",fill="black",font_size=52)
                draw.text((100,280),"Questo documento contiene testo.",fill="black",font_size=38)
                draw.text((100,380),"ENGLISH DOCUMENT",fill="black",font_size=52)
                draw.text((100,480),"Searchable text for PDFPulito.",fill="black",font_size=38)
                data=io.BytesIO(); im.save(data,"PNG")
                p=doc.new_page(width=595,height=842); p.insert_image(p.rect,stream=data.getvalue())
            doc.save(src)
        with pdf.open(src) as doc:
            assert all(not p.get_text().strip() for p in doc)
        before=hashlib.sha256(src.read_bytes()).hexdigest()
        os.environ["PATH"]=""
        started=time.monotonic()
        result=process(src,out,Settings(dpi=150,ocr=True,language="ita+eng",clean=45,mode="gray"),batch=3)
        elapsed=time.monotonic()-started
        with pdf.open(out) as doc:
            assert len(doc)==12
            for i,p in enumerate(doc):
                assert p.search_for("DOCUMENTO"),f"Italiano non trovato: pagina {i+1}"
                assert p.search_for("ENGLISH"),f"Inglese non trovato: pagina {i+1}"
                assert p.rect.width==595 and p.rect.height==842
        assert hashlib.sha256(src.read_bytes()).hexdigest()==before
        print(json.dumps({"pages":12,"searchable_pages":12,"language":"ita+eng","path_empty":True,"dpi":150,"elapsed_seconds":round(elapsed,2),"original_sha256_verified":True,"report":result},indent=2))
if __name__=="__main__": main()
