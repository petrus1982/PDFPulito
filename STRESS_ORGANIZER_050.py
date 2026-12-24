"""Real non-sparse >1 GiB PDF, bounded thumbnails/duplicate scan/reverse split."""
import tempfile,time,resource,json,hashlib
from pathlib import Path
import pymupdf as pdf
from STRESS_GIGABYTE import make_source,sha
from organizer import catalog,thumbnails,find_duplicates,split_every,split_targets,export

def main():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);source=root/"test_oltre_1GiB.pdf"
        make_source(source);size=source.stat().st_size
        assert size>1024**3 and source.stat().st_blocks*512>=size*.99
        digest=sha(source);pages=catalog([source]);assert len(pages)==112
        print(f"Input reale: {size:,} byte non sparse, {len(pages)} pagine",flush=True)
        started=time.monotonic()
        th=list(thumbnails(pages[:36]));assert len(th)==36
        thumbnail_seconds=time.monotonic()-started
        def progress(n,total,msg):
            if n==0 or n%28==0 or n==total:print(f"{n}/{total}: {msg}",flush=True)
        started=time.monotonic();groups,skipped=find_duplicates(pages,progress)
        duplicate_seconds=time.monotonic()-started
        assert groups==() and skipped==0
        parts=split_every(pages[::-1],56);targets=split_targets(root,"inverse",len(parts))
        started=time.monotonic();report=export(parts,targets,progress)
        export_seconds=time.monotonic()-started
        assert report["pages"]==112 and report["files"]==2
        # Compare actual rendered page samples from both outputs with sources
        # in reverse order, not merely page counts.
        compared=0
        with pdf.open(source) as src:
            for refs,target in zip(parts,targets):
                with pdf.open(target) as dst:
                    assert len(dst)==len(refs)
                    for i in (0,15,28,40,55):
                        scale=pdf.Matrix(.2,.2)
                        assert src[refs[i].index].get_pixmap(matrix=scale).samples==dst[i].get_pixmap(matrix=scale).samples
                        compared+=1
        assert sha(source)==digest
        print(json.dumps({"input_bytes":size,"pages":112,"thumbnails":36,
             "thumbnail_seconds":round(thumbnail_seconds,2),"duplicate_seconds":round(duplicate_seconds,2),
             "duplicate_groups":len(groups),"export_seconds":round(export_seconds,2),
             "peak_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),
             "rendered_sample_pages_verified":compared,"source_sha256_verified":True,"report":report},indent=2),flush=True)
if __name__=="__main__":main()
