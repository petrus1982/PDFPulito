"""CLI for the offline Document Center."""
import argparse,json,sys
from pathlib import Path
from engine import Settings,Cancelled
from profiles import load_profile
from productivity import (input_paths,search_documents,extract_batch,inventory,save_report,
    document_info,save_document,split_bookmarks,workflow_batch,Workflow)

def main(argv=None):
    p=argparse.ArgumentParser(description="PDFPulito 1.1.0 · Centro documenti offline")
    sub=p.add_subparsers(dest="command",required=True)
    for name in ("search","extract","inventory","workflow"):
        q=sub.add_parser(name);q.add_argument("input",nargs="+",help="PDF o cartelle");q.add_argument("--recursive",action="store_true");q.add_argument("--report")
        if name in ("extract","workflow"):q.add_argument("-o","--output",required=True)
        if name in ("search","extract","workflow"):
            q.add_argument("--ocr",action="store_true");q.add_argument("--dpi",type=int,default=200 if name!="workflow" else 300);q.add_argument("--language",choices=("ita","eng","ita+eng"),default="ita+eng")
        if name=="search":q.add_argument("--query",required=True);q.add_argument("--case-sensitive",action="store_true");q.add_argument("--snippets",action="store_true")
        if name=="inventory":q.add_argument("--sha256",action="store_true");q.add_argument("--metadata",action="store_true")
        if name=="workflow":
            q.add_argument("--clean",action="store_true");q.add_argument("--optimize",action="store_true");q.add_argument("--archive",action="store_true");q.add_argument("--clean-profile")
    q=sub.add_parser("document-info");q.add_argument("input")
    q=sub.add_parser("document-edit");q.add_argument("input");q.add_argument("-o","--output",required=True);q.add_argument("--metadata-json");q.add_argument("--bookmarks-json");q.add_argument("--remove-xmp",action="store_true")
    q=sub.add_parser("split-bookmarks");q.add_argument("input");q.add_argument("-o","--output",required=True);q.add_argument("--level",type=int,default=1)
    args=p.parse_args(argv)
    def progress(n,t,m):print(m,file=sys.stderr)
    try:
        cmd=args.command
        if cmd in ("search","extract","inventory","workflow"):
            paths=input_paths(args.input,args.recursive)
            if cmd=="search":
                r=search_documents(paths,args.query,case_sensitive=args.case_sensitive,ocr=args.ocr,dpi=args.dpi,language=args.language,progress=progress)
            elif cmd=="extract":r=extract_batch(paths,args.output,ocr=args.ocr,dpi=args.dpi,language=args.language,progress=progress)
            elif cmd=="inventory":r=inventory(paths,sha256=args.sha256,include_metadata=args.metadata,progress=progress)
            else:
                w=Workflow(args.clean,args.optimize,args.archive,args.dpi,args.ocr,args.language)
                s=load_profile(args.clean_profile,Settings,"pulizia") if args.clean_profile else Settings()
                r=workflow_batch(paths,args.output,w,s,progress=progress)
            if args.report:save_report(r,args.report,include_snippets=getattr(args,"snippets",False))
            if cmd=="search" and not args.snippets:r=dict(r,rows=[{k:v for k,v in x.items() if k!="snippet"} for x in r["rows"]])
        else:
            info=document_info(args.input)
            if cmd=="document-info":
                r={k:v for k,v in info.items() if k!="source"};r["file"]=str(info["source"].path)
            elif cmd=="document-edit":
                def read(path):
                    if path is None:return None
                    path=Path(path)
                    if path.stat().st_size>8*1024*1024:raise ValueError("JSON troppo grande.")
                    return json.loads(path.read_text(encoding="utf-8-sig"))
                r=save_document(info["source"],args.output,metadata=read(args.metadata_json),toc=read(args.bookmarks_json),remove_xmp=args.remove_xmp,progress=progress)
            else:r=split_bookmarks(info["source"],args.output,args.level,progress=progress)
        print(json.dumps(r,ensure_ascii=False,indent=2))
        return 1 if r.get("cancelled") or r.get("errors") or any(x.get("status")=="errore" for x in r.get("rows",[])) else 0
    except (ValueError,OSError,RuntimeError,Cancelled) as e:
        print(str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
