"""Real, non-sparse >1 GiB archiving and redaction test."""
from pathlib import Path
import tempfile,time,json,resource
import pymupdf as pdf
from STRESS_GIGABYTE import make_source,sha
from archive_security import archive_pdf,inspect_input,redact_pdf,Redaction
with tempfile.TemporaryDirectory() as td:
    p=Path(td);src=p/'scan.pdf';make_source(src)
    size=src.stat().st_size
    assert size>1024**3 and src.stat().st_blocks*512>=size*.99
    h=sha(src);start=time.monotonic()
    print(f"PDF sintetico reale: {size:,} byte, 112 pagine; SHA-256 {h}",flush=True)
    def progress(n,total,msg):
        if n%20==0 or n==total:print(f"{n}/{total}: {msg}",flush=True)
    archive=archive_pdf(src,p/'archive.pdf',dpi=72,progress=progress)
    assert archive['compliant'] and archive['pages']==112
    print(json.dumps(archive,ensure_ascii=False),flush=True)
    redaction=redact_pdf(inspect_input(src),p/'redacted.pdf',[Redaction(0,.1,.1,.9,.3)],dpi=72,progress=progress)
    with pdf.open(p/'redacted.pdf') as doc:
        assert len(doc)==112 and doc[0].get_pixmap().pixel(300,100)==(0,0,0)
    assert sha(src)==h
    print(json.dumps(dict(redaction=redaction,source_unchanged=True,elapsed_seconds=round(time.monotonic()-start,2),peak_python_rss_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2)),indent=2),flush=True)
