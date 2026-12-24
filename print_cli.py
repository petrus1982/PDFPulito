"""Print-ready PDF imposition via the same engine and profiles as the desktop."""
import argparse,json,sys
from dataclasses import replace
from print_layout import PrintOptions,PRESETS,build_plan,export
from profiles import load_profile

def main(argv=None):
    p=argparse.ArgumentParser(description="PDFPulito 1.1.0 · Stampa professionale offline")
    p.add_argument("input",nargs="+",help="PDF in ordine di composizione")
    p.add_argument("-o","--output",required=True,help="Nuovo PDF destinazione")
    g=p.add_mutually_exclusive_group()
    g.add_argument("--profile",help="Profilo JSON creato in Stampa professionale")
    g.add_argument("--preset",choices=list(PRESETS),help="Profilo predefinito")
    p.add_argument("--pages",help="Intervalli sull'ordine globale")
    p.add_argument("--logo",help="Logo PNG o JPG")
    args=p.parse_args(argv)
    try:
        o=load_profile(args.profile,PrintOptions,"stampa") if args.profile else PRESETS[args.preset] if args.preset else PrintOptions()
        if args.pages:o=replace(o,pages=args.pages)
        plan=build_plan(args.input,o)
        report=export(plan,args.output,args.logo,lambda n,total,msg:print(msg,file=sys.stderr))
        print(json.dumps(report,ensure_ascii=False,indent=2));return 0
    except Exception as e:print(str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
