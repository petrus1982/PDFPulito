"""Non-sparse >1 GiB image compression and format stress test."""
import tempfile,time,resource,json,sys
from pathlib import Path
import pymupdf as pdf
from STRESS_GIGABYTE import make_source,sha
from optimize import optimize,Options
def main():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);src=root/"test_oltre_1GiB.pdf";out=root/"ottimizzato.pdf"
        make_source(src);size=src.stat().st_size
        assert size>1024**3 and src.stat().st_blocks*512>=size*.99
        digest=sha(src); print(f"Input reale: {size:,} byte non sparse, 112 pagine",flush=True)
        lossless="--lossless" in sys.argv
        opts=Options(compression="Senza perdita" if lossless else "Immagini JPEG",dpi=150,quality=80)
        start=time.monotonic()
        def progress(n,total,msg):print(f"{n}/{total}: {msg}",flush=True)
        report=optimize(src,out,opts,progress)
        assert sha(src)==digest and out.stat().st_size<size
        with pdf.open(src) as a,pdf.open(out) as b:
            assert len(a)==len(b)==112
            for i in (0,15,28,40,55,70,95,111):
                pa,pb=a[i],b[i]
                assert pa.rect==pb.rect
                pix_a=pa.get_pixmap(matrix=pdf.Matrix(.2,.2));pix_b=pb.get_pixmap(matrix=pdf.Matrix(.2,.2))
                assert (pix_a.width,pix_a.height)==(pix_b.width,pix_b.height)
                if lossless:assert pix_a.samples==pix_b.samples
                else:
                    import numpy as np
                    diff=np.abs(np.frombuffer(pix_a.samples,dtype=np.uint8).astype(np.int16)-np.frombuffer(pix_b.samples,dtype=np.uint8).astype(np.int16))
                    assert diff.mean()<15
        print(json.dumps({"input_bytes":size,"output_bytes":out.stat().st_size,"reduction_percent":round(100*(1-out.stat().st_size/size),2),"elapsed_seconds":round(time.monotonic()-start,2),"peak_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),"mode":opts.compression,"source_sha256_verified":True,"sample_pages":8,"report":{k:v for k,v in report.items() if k not in ("source","output")}},indent=2),flush=True)
if __name__=="__main__":main()
