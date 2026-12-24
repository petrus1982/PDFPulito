"""Non-sparse, >1 GiB, 112-page synthetic scan benchmark, without private data."""
import hashlib, json, os, resource, tempfile, time, sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import pymupdf as pdf
from engine import Settings,process

def make_source(path,pages=112,w=3200,h=3200,advanced=False):
    # Direct PDF writer, uncompressed unique grayscale image stream per page.
    # This avoids keeping a gigabyte of input images in memory while generating.
    offsets=[0]*(3+pages*3)
    def obj(f,n,body):
        offsets[n]=f.tell(); f.write(f"{n} 0 obj\n".encode()+body+b"\nendobj\n")
    with path.open("wb") as f:
        f.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        obj(f,1,b"<< /Type /Catalog /Pages 2 0 R >>")
        kids=" ".join(f"{3+3*i} 0 R" for i in range(pages))
        obj(f,2,f"<< /Type /Pages /Count {pages} /Kids [{kids}] >>".encode())
        rng=np.random.default_rng(20261221)
        for i in range(pages):
            p=3+3*i; content=p+1; image=p+2
            obj(f,p,f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 595] /Resources << /XObject << /S {image} 0 R >> >> /Contents {content} 0 R >>".encode())
            cmd=b"q 595 0 0 595 0 0 cm /S Do Q\n"
            obj(f,content,f"<< /Length {len(cmd)} >>\nstream\n".encode()+cmd+b"endstream")
            # Real grayscale scan-like texture, dark horizontal lines, unique counter.
            pixels=rng.integers(210,240,(h,w),dtype=np.uint8)
            if advanced:
                # Broad illumination gradient, dark scanner bands and texture.
                gradient=np.linspace(65,0,w,dtype=np.uint8)
                pixels-=gradient[None,:]
                pixels[:64,:]=12; pixels[-64:,:]=12
                pixels[:,:64]=12; pixels[:,-64:]=12
            im=Image.fromarray(pixels)
            d=ImageDraw.Draw(im)
            d.rectangle((180,180,3020,3020),outline=170,width=5)
            d.text((230,225),f"PDFPulito - pagina {i+1:03d}",fill=15,font_size=90)
            for y in range(400,2700,130):
                d.line((220,y,2800-(y%400),y),fill=45,width=8)
            data=im.tobytes()
            offsets[image]=f.tell()
            f.write(f"{image} 0 obj\n<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceGray /BitsPerComponent 8 /Length {len(data)} >>\nstream\n".encode())
            f.write(data); f.write(b"\nendstream\nendobj\n")
        x=f.tell(); f.write(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
        for pos in offsets[1:]: f.write(f"{pos:010d} 00000 n \n".encode())
        f.write(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode())

def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def main():
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/"test_oltre_1GiB.pdf"; out=Path(td)/"test_pulito.pdf"
        advanced="--advanced" in sys.argv
        make_source(src,advanced=advanced)
        size=src.stat().st_size
        assert size>1024**3
        assert src.stat().st_blocks*512>=size*.99
        with pdf.open(src) as d: assert len(d)==112
        before=sha(src); t=time.monotonic()
        print(f"Input reale: {size:,} byte (non sparse), 112 pagine",flush=True)
        s=Settings(dpi=150,mode="gray",clean=20 if advanced else 45,contrast=10,sharpen=25,
                   border_crop=advanced,shadow=80 if advanced else 0,spot_remove=advanced,
                   paper_size="A4" if advanced else "Originale")
        def progress(n,total,msg):
            if n%15==0 or n==total: print(f"{n}/{total}: {msg}",flush=True)
        report=process(src,out,s,progress)
        elapsed=time.monotonic()-t
        with pdf.open(out) as d:
            assert len(d)==112
            for p in (d[0],d[55],d[-1]):
                assert len(p.get_images())>0
                if advanced: assert abs(p.rect.width-210*72/25.4)<.01 and abs(p.rect.height-297*72/25.4)<.01
                else: assert p.rect.width==595
                assert p.get_pixmap(matrix=pdf.Matrix(.2,.2)).width>0
        assert sha(src)==before
        if advanced:
            assert report["border_cropped"]==report["shadow_corrected"]==report["formatted"]==112
        record={"input_bytes":size,"elapsed_seconds":round(elapsed,2),"peak_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),"source_sha256_verified":True,"settings":{"dpi":150,"mode":"gray","border_crop":advanced,"shadow":s.shadow,"spot_remove":s.spot_remove,"paper_size":s.paper_size,"ocr":s.ocr,"auto_rotate":s.auto_rotate},"report":report}
        print(json.dumps(record,indent=2),flush=True)
if __name__=="__main__": main()
