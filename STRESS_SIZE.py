"""Generate a high-byte-size PDF to exercise the page-by-page pipeline."""
import tempfile,time,io
from pathlib import Path
import numpy as np
from PIL import Image
import pymupdf as pdf
from engine import Settings,process
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/"large_bytes.pdf"; out=Path(td)/"clean.pdf"
    rng=np.random.default_rng(42)
    with pdf.open() as doc:
        for i in range(12):
            p=doc.new_page(width=595,height=842)
            im=Image.fromarray(rng.integers(0,256,(2400,1600,3),dtype=np.uint8))
            buf=io.BytesIO(); im.save(buf,"PNG"); p.insert_image(p.rect,stream=buf.getvalue())
        doc.save(path,deflate=True)
    t=time.monotonic()
    report=process(path,out,Settings(dpi=150,clean=25,sharpen=0))
    with pdf.open(out) as d: assert len(d)==12
    print("Sorgente:",path.stat().st_size,"byte")
    print("Risultato:",report, "secondi:",round(time.monotonic()-t,2))
