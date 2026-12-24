"""One-gigabyte real batch geometry + JPEG compression stress."""
import tempfile,time,resource,json
from pathlib import Path
import pymupdf as pdf
from STRESS_GIGABYTE import make_source,sha
from optimize import Options,run_batch,plan_batch
from restoration import MM_TO_PT
def main():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);src=root/"grande.pdf";dest=root/"dest";dest.mkdir()
        make_source(src);size=src.stat().st_size
        assert size>1024**3 and src.stat().st_blocks*512>=size*.99
        digest=sha(src);print(f"Input reale: {size:,} byte non sparse, 112 pagine",flush=True)
        other=root/"digitale.pdf"
        with pdf.open() as d:
            d.new_page(width=400,height=600).insert_text((60,60),"Testo digitale preservato");d.save(other)
        dig2=sha(other)
        o=Options(crop="Manuale",left_mm=5,top_mm=5,right_mm=5,bottom_mm=5,paper="A4",orientation="Verticale",compression="Immagini JPEG",dpi=150,quality=80)
        jobs=plan_batch([src,other],dest);start=time.monotonic();last=None
        def progress(n,total,msg):
            nonlocal last
            step=int(20*n)
            if step!=last:print(f"{n:.3f}/{total}: {msg}",flush=True);last=step
        r=run_batch(jobs,o,progress)
        assert not r["errors"] and len(r["results"])==2 and not r["cancelled"]
        assert sha(src)==digest and sha(other)==dig2
        assert r["results"][0]["cropped"]==r["results"][0]["formatted"]==112
        with pdf.open(jobs[0][1]) as d:
            assert len(d)==112
            for i in (0,15,28,40,55,70,95,111):
                p=d[i];assert abs(p.rect.width-210*MM_TO_PT)<.01 and abs(p.rect.height-297*MM_TO_PT)<.01
                assert len(p.get_images()) and p.get_pixmap(matrix=pdf.Matrix(.2,.2)).width>0
        with pdf.open(jobs[1][1]) as d:assert "Testo digitale preservato" in d[0].get_text()
        print(json.dumps({"input_bytes":size,"elapsed_seconds":round(time.monotonic()-start,2),"peak_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),"sha256_verified":True,"sample_pages":8,"reports":[{k:v for k,v in x.items() if k not in ("source","output")} for x in r["results"]]},indent=2),flush=True)
if __name__=="__main__":main()
