import os,sys,time,tempfile,hashlib
from pathlib import Path
import pymupdf as pdf
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
try:import resource
except ImportError:resource=None
def peak_rss():return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else 'n/a (Windows)'
from engine import process,Settings,PagePlan,Cancelled
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(dir=Path(__file__).parent,prefix='pdf-') as tmp:
    root=Path(tmp);source=root/'large.pdf';out=root/'cleaned.pdf';n=350
    t=time.monotonic()
    for start in range(0,n,10):
        with (pdf.open(source) if source.exists() else pdf.open()) as doc:
            for i in range(start,min(n,start+10)):
                p=doc.new_page(width=300,height=300)
                p.insert_image(p.rect,pixmap=pdf.Pixmap(pdf.csRGB,1024,1024,os.urandom(3*1024*1024),False))
            if start:doc.saveIncr()
            else:doc.save(source)
        pdf.TOOLS.store_shrink(100)
    size=source.stat().st_size;original=digest(source)
    assert size>1024**3
    print('INPUT',size,n,'creation seconds',round(time.monotonic()-t,2),flush=True)
    t=time.monotonic();state={'done':0}
    def progress(done,total,msg):
        state['done']=done
        if done%50==0:print('processing',done,total,msg,flush=True)
    s=Settings(dpi=72,quality=80,clean=10,preserve_text=False)
    plan=PagePlan(delete='2',rotations='1:90')
    try:
        process(source,out,s,progress,lambda:state['done']>=50,batch=10,plan=plan)
    except Cancelled:assert not out.exists();print('CANCELLED with checkpoint',flush=True)
    else:raise AssertionError('Expected cancellation')
    r=process(source,out,s,progress,batch=10,plan=plan)
    assert r['manual_rotated']==1 and r['manual_removed']==1
    with pdf.open(out) as d:assert len(d)==349
    assert digest(source)==original
    print('PASS',r,'output bytes',out.stat().st_size,'elapsed seconds',round(time.monotonic()-t,2),'peak process RSS KiB'.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
