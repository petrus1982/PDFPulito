"""Non-sparse >1 GiB, 112-page, 2-up booklet imposition stress."""
import tempfile,time,resource,json
from pathlib import Path
import pymupdf as pdf
from STRESS_GIGABYTE import make_source,sha
from print_layout import PrintOptions,build_plan,export
from restoration import MM_TO_PT
def main():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);src=root/"grande.pdf";out=root/"libretto.pdf"
        make_source(src);size=src.stat().st_size
        assert size>1024**3 and src.stat().st_blocks*512>=size*.99
        digest=sha(src);print(f"Input reale: {size:,} byte non sparse, 112 pagine",flush=True)
        o=PrintOptions(mode="Libretto",rows=1,cols=2,orientation="Orizzontale",duplex="Lato corto",margin_mm=8,gap_mm=8,binding_mm=2,marks=True,auto_rotate=False)
        plan=build_plan([src],o);start=time.monotonic();last=-1
        def progress(n,total,msg):
            nonlocal last
            step=int(20*n/max(total,1))
            if step!=last:print(f"{n}/{total}: {msg}",flush=True);last=step
        r=export(plan,out,progress=progress)
        assert r["sheets"]==28 and r["faces"]==56 and r["blank_slots"]==0 and sha(src)==digest
        with pdf.open(src) as original,pdf.open(out) as d:
            assert len(d)==56
            for i in (0,7,14,21,28,35,42,55):
                p=d[i];assert abs(p.rect.width-297*MM_TO_PT)<.01 and abs(p.rect.height-210*MM_TO_PT)<.01
                assert len(p.get_images())==2
                assert p.get_pixmap(matrix=pdf.Matrix(.2,.2)).width>0
                # Actual source stream data is preserved without re-encoding.
                want={original[j].get_images()[0][0] for j in plan.faces[i].slots}
                actual=[d.xref_stream_raw(x[0]) for x in p.get_images()]
                expected=[original.xref_stream_raw(j) for j in want]
                import hashlib
                assert {hashlib.sha256(x).digest() for x in actual}=={hashlib.sha256(x).digest() for x in expected}
        print(json.dumps({"input_bytes":size,"output_bytes":out.stat().st_size,"elapsed_seconds":round(time.monotonic()-start,2),"peak_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),"source_sha256_verified":True,"sample_faces":8,"sample_image_streams_verified":16,"report":{k:v for k,v in r.items() if k!="destination"}},indent=2),flush=True)
if __name__=="__main__":main()
