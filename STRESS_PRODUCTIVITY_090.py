"""Non-sparse >1 GiB document center inventory, search and extraction."""
from pathlib import Path
import tempfile,time,json,resource
from STRESS_GIGABYTE import make_source,sha
from productivity import inventory,search_documents,extract_text
with tempfile.TemporaryDirectory() as td:
    root=Path(td);source=root/"test_1GiB.pdf";make_source(source)
    size=source.stat().st_size
    assert size>1024**3 and source.stat().st_blocks*512>=size*.99
    checksum=sha(source);start=time.monotonic()
    print(f"PDF sintetico reale: {size:,} byte; SHA-256 {checksum}",flush=True)
    r=inventory([source],sha256=True)
    assert r["rows"][0]["pages"]==112 and r["rows"][0]["image_only_pages"]==112
    assert r["rows"][0]["sha256"]==checksum
    print(json.dumps({"inventory":r},ensure_ascii=False),flush=True)
    # Without enabling OCR, scanned pages yield no text. This verifies traversal
    # of all 112 pages and avoids inventing recognition results.
    search=search_documents([source],"PDFPulito")
    assert search["scanned_files"]==1 and search["pages_scanned"]==112 and search["matches"]==0 and not search["errors"]
    print(json.dumps({"search":search},ensure_ascii=False),flush=True)
    out=root/"text.txt";extract=extract_text(source,out)
    assert extract["pages"]==112 and extract["empty_pages"]==112
    assert out.read_text(encoding="utf-8-sig").count("--- Pagina ")==112
    assert sha(source)==checksum
    print(json.dumps({"extraction":extract,"source_unchanged":True,"elapsed_seconds":round(time.monotonic()-start,2),"peak_python_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2)},ensure_ascii=False,indent=2),flush=True)
