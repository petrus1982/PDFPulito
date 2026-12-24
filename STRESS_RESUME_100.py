"""Non-sparse >1 GiB cleaning, intentional cancellation, verified resume."""
from STRESS_GIGABYTE import make_source,sha
from engine import Settings,process,Cancelled
from pathlib import Path
import tempfile,time,json,resource
import pymupdf as pdf
with tempfile.TemporaryDirectory() as td:
    root=Path(td);src=root/"test_1GiB.pdf";out=root/"risultato.pdf"
    make_source(src)
    size=src.stat().st_size
    assert size>1024**3 and src.stat().st_blocks*512>=size*.99
    checksum=sha(src);start=time.monotonic()
    print(f"PDF non sparse: {size:,} byte; SHA-256 {checksum}",flush=True)
    s=Settings(dpi=96,mode="gray",clean=20,contrast=0,sharpen=0)
    stop=False
    def progress(n,t,m):
        global stop
        if n==17:stop=True
        if n%8==0 or n==17:print(f"{n}/{t} {m}",flush=True)
    try:process(src,out,s,progress,lambda:stop,batch=8)
    except Cancelled:pass
    else:raise AssertionError("Mancato annullamento")
    assert not out.exists()
    work=root/".risultato.pdf.pdfpulito"
    state=json.loads((work/"state.json").read_text())
    assert state["next"]==17 and len(state["chunk_hashes"])==3
    assert all(sha(work/name)==state["chunk_hashes"][name] for name in state["chunks"])
    print("Checkpoint dopo 17 pagine: tutti e tre i chunk verificati, nessun risultato parziale",flush=True)
    resumed=[]
    def after(n,t,m):
        if m=="Ripresa":resumed.append(n)
        if n%16==0 or n==t or m=="Ripresa":print(f"{n}/{t} {m}",flush=True)
    report=process(src,out,s,after,batch=8)
    assert resumed==[17]
    assert report["output_pages"]==112 and report["removed"]==0 and not work.exists()
    with pdf.open(out) as d:
        assert len(d)==112 and all(p.rect.width==595 and len(p.get_images()) for p in d)
    assert sha(src)==checksum
    print(json.dumps({"input_bytes":size,"elapsed_seconds":round(time.monotonic()-start,2),"peak_python_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),"source_sha256_verified":True,"cancelled_after":17,"resumed_at":17,"dpi":96,"ocr":False,"report":report},indent=2),flush=True)
