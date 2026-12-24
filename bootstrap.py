"""Portable entry point: use only the bundled Python and dependencies."""
import os,sys,traceback
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
os.environ.pop("PYTHONPATH",None)
if sys.platform=="win32":
    tcl=root/"python"/"tcl"
    if tcl.is_dir():
        os.environ["TCL_LIBRARY"]=str(tcl/"tcl8.6")
        os.environ["TK_LIBRARY"]=str(tcl/"tk8.6")
try:
    from app import App
    App().mainloop()
except Exception:
    details=traceback.format_exc()
    try:
        log=Path(os.environ.get("TEMP",str(root)))/"PDFPulito-avvio.log"
        log.write_text(details,encoding="utf-8")
    except OSError: log=None
    if sys.platform=="win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,"Errore di avvio di PDFPulito.\n"+(f"Registro: {log}" if log else details[-800:]),"PDFPulito",0x10)
        raise SystemExit(1)
    else: raise
