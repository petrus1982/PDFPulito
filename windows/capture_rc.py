"""Capture only our own Windows Tk window using synthetic documents."""
import ctypes, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import ImageGrab
import pymupdf as pdf
from app import App, save_theme
from i18n import initialize_language

def capture(app, path):
    app.lift(); app.focus_force()
    for _ in range(10): app.update(); time.sleep(.08)
    get_ancestor=ctypes.windll.user32.GetAncestor
    get_ancestor.argtypes=[ctypes.c_void_p,ctypes.c_uint]
    get_ancestor.restype=ctypes.c_void_p
    hwnd=get_ancestor(app.winfo_id(),2)
    if not hwnd: raise RuntimeError("Missing window handle")
    image = ImageGrab.grab(window=hwnd).convert("RGB")
    if image.width < 600 or image.height < 450 or len(image.getcolors(maxcolors=512) or [0]*513) < 20:
        raise RuntimeError("Empty or undersized window capture")
    image.save(path)
    print(path.name, image.size, flush=True)

def main(out):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="PDFPulito-demo-") as directory:
        root=Path(directory); os.environ["PDFPULITO_CONFIG_DIR"]=str(root/"config")
        src=root/"Demo.pdf"
        with pdf.open() as doc:
            for i in range(3):
                page=doc.new_page(width=595,height=842)
                page.draw_rect(pdf.Rect(35,35,560,125), color=(.12,.35,.55), fill=(.12,.35,.55))
                page.insert_text((58,82),"PDFPulito | DEMO",fontsize=25,color=(1,1,1))
                page.insert_text((58,108),"Synthetic document - "+str(i+1),fontsize=12,color=(1,1,1))
                for j in range(6):
                    page.insert_text((58,170+j*28),f"Sample line {j+1} - Document studio",fontsize=13)
                page.draw_rect(pdf.Rect(58,365,530,570),color=(.3,.55,.65),fill=(.9,.95,.97))
                page.insert_text((76,410),"Preview / Anteprima",fontsize=17)
                page.insert_text((58,760),"Generated solely for interface screenshots",fontsize=10,color=(.2,.3,.4))
            doc.save(src)
        for lang in ("it","en"):
            initialize_language(lang);save_theme("light",100);app=App()
            try:
                app.update();app.add_paths([src]);app.start_preview()
                deadline=time.monotonic()+20
                while time.monotonic()<deadline and (not app._thumb_refs or app.preview_busy or app.preview_images is None):
                    app.update();time.sleep(.05)
                if app.preview_images is None or not app._thumb_refs: raise RuntimeError("PDF demo preview not ready")
                for theme in ("light","dark"):
                    app.apply_appearance(theme);capture(app,out/f"PDFPulito_{lang}_{theme}.png")
            finally: app.destroy()
if __name__=="__main__":main(Path(sys.argv[1]).resolve())
