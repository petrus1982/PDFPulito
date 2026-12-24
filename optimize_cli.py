"""Command line batch optimizer (same engine and profiles as the desktop UI)."""
import argparse,json,sys
from pathlib import Path
from dataclasses import replace
from optimize import Options,PRESETS,discover,plan_batch,run_batch
from profiles import load_profile

def main(argv=None):
    p=argparse.ArgumentParser(description="PDFPulito 1.0.0 · Ottimizzazione batch offline")
    p.add_argument("input",nargs="+",help="PDF o cartelle")
    p.add_argument("-o","--output",required=True,help="Cartella di destinazione esistente")
    p.add_argument("--recursive",action="store_true",help="Includi sottocartelle")
    p.add_argument("--profile",help="File JSON creato in Ottimizza PDF")
    p.add_argument("--preset",choices=list(PRESETS),help="Profilo predefinito")
    p.add_argument("--pages",help="Intervalli per ritaglio e formato (es. 1,3-5)")
    args=p.parse_args(argv)
    try:
        if args.profile and args.preset:p.error("Usa --profile oppure --preset.")
        o=load_profile(args.profile,Options,"ottimizzazione") if args.profile else PRESETS[args.preset] if args.preset else Options()
        if args.pages:o=replace(o,pages=args.pages)
        paths=[]
        for item in args.input:
            path=Path(item)
            paths.extend(discover(path,args.recursive) if path.is_dir() else [path])
        jobs=plan_batch(paths,args.output)
        result=run_batch(jobs,o,lambda n,total,msg:print(msg,file=sys.stderr))
        print(json.dumps(result,ensure_ascii=False,indent=2));return 1 if result["errors"] or result["cancelled"] else 0
    except (ValueError,OSError,RuntimeError) as e:
        print(str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
