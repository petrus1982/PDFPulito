"""Noninteractive organizer interface; all input/output paths explicit."""
import argparse,json,sys
from pathlib import Path
from organizer import catalog,export,split_every,split_targets,find_duplicates
from engine import parse_ranges,Cancelled

def main(argv=None):
    p=argparse.ArgumentParser(description="PDFPulito 1.1.0 — organizza PDF senza rasterizzazione.")
    sub=p.add_subparsers(dest="command",required=True)
    merge=sub.add_parser("unisci",help="Unisci documenti nell'ordine indicato")
    merge.add_argument("output");merge.add_argument("input",nargs="+")
    extract=sub.add_parser("estrai",help="Estrai pagine selezionate in ordine originale")
    extract.add_argument("input");extract.add_argument("output");extract.add_argument("pages",help="Es. 1,3-5")
    split=sub.add_parser("dividi",help="Dividi in parti da N pagine")
    split.add_argument("input");split.add_argument("directory");split.add_argument("--pages-per-file",type=int,required=True);split.add_argument("--prefix",default="PDFPulito")
    duplicates=sub.add_parser("duplicati",help="Mostra gruppi candidati, senza cancellare pagine")
    duplicates.add_argument("input",nargs="+")
    a=p.parse_args(argv)
    progress=lambda n,t,msg:print(f"{n}/{t} {msg}",file=sys.stderr,flush=True)
    try:
        if a.command=="unisci":pages=catalog(a.input);report=export([pages],[a.output],progress)
        elif a.command=="estrai":
            pages=catalog([a.input]);indices=parse_ranges(a.pages,len(pages))
            report=export([tuple(pages[i] for i in sorted(indices))],[a.output],progress)
        elif a.command=="dividi":
            pages=catalog([a.input]);groups=split_every(pages,a.pages_per_file)
            report=export(groups,split_targets(a.directory,a.prefix,len(groups)),progress)
        else:
            pages=catalog(a.input);groups,skipped=find_duplicates(pages,progress)
            report={"gruppi":[[i+1 for i in g] for g in groups],"pagine_interattive_escluse":skipped,"rimosse":0}
        print(json.dumps(report,ensure_ascii=False))
        return 0
    except (Exception,KeyboardInterrupt) as e:
        print(f"Errore o interruzione: {e}",file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
