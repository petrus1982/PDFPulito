"""Reproducible multi-page benchmark (no private documents)."""
from pathlib import Path
import tempfile,time,io
import pymupdf as pdf
from PIL import Image,ImageDraw
from engine import Settings,process
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/"large.pdf"; out=Path(td)/"clean.pdf"
    with pdf.open() as doc:
        for i in range(240):
            p=doc.new_page(width=425,height=600)
            if i%3==0:
                p.insert_text((40,60),f"Digitale {i+1}")
            else:
                im=Image.new("RGB",(425,600),(235,235,235))
                ImageDraw.Draw(im).text((40,60),f"Pagina di prova {i+1}",fill=(10,10,10))
                b=io.BytesIO(); im.save(b,"PNG"); p.insert_image(p.rect,stream=b.getvalue())
        doc.save(path,deflate=True)
    t=time.monotonic()
    report=process(path,out,Settings(dpi=72,clean=45,sharpen=0))
    with pdf.open(out) as d: assert len(d)==240 and "Digitale" in d[0].get_text()
    print("Sorgente:",path.stat().st_size,"byte")
    print("Risultato:",report, "secondi:",round(time.monotonic()-t,2))
