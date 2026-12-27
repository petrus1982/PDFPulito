"""Capture actual PDFPulito 1.2.0 UI on Windows, synthetic files only."""
import ctypes, hashlib, io, json, os, sys, tempfile, time, threading
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageGrab
import pymupdf as pdf
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from windows.capture_rc import capture
out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def frame(app,name):capture(app,out/(name+".png"))
def pump(app,predicate,timeout=40):
    until=time.monotonic()+timeout
    while not predicate():
        app.update();time.sleep(.03)
        if time.monotonic()>until:raise RuntimeError("UI timeout")
    app.update()
def main():
    with tempfile.TemporaryDirectory(prefix="PDF-demo-",dir=os.environ.get("RUNNER_TEMP")) as tmp:
        base=Path(tmp);os.environ["PDFPULITO_CONFIG_DIR"]=str(base/"config")
        import app as product
        from version import VERSION
        from i18n import initialize_language
        import tkinter.messagebox as mb
        assert VERSION=="1.2.0"
        src=base/"Demo_scansione.pdf";dest=base/"Risultati";dest.mkdir()
        im=Image.new("RGB",(1190,1684),(232,220,192));d=ImageDraw.Draw(im)
        def font(size,bold=False):return ImageFont.truetype("C:/Windows/Fonts/"+("arialbd.ttf" if bold else "arial.ttf"),size)
        d.text((92,100),"PDFPulito | DEMO",font=font(64,True),fill=(34,55,72))
        d.text((92,195),"Documento di prova - scansione",font=font(33),fill=(50,49,43))
        d.line((92,260,1090,260),fill=(65,89,100),width=4)
        for i,line in enumerate(["Questo documento e' interamente sintetico.","Serve a dimostrare la pulizia del fondo.","Il testo e' parte della scansione.","Nessun dato personale e' presente.","Controllare sempre il risultato finale."]):
            d.text((92,350+i*85),line,font=font(36),fill=(48,44,40))
        d.rectangle((95,930,1090,1220),outline=(115,108,95),width=4)
        d.text((125,980),"Esempio di archivio",font=font(45,True),fill=(50,54,60))
        d.text((125,1080),"Documento dimostrativo",font=font(32),fill=(50,54,60))
        d.text((92,1540),"Pietro Morena Software  |  Esempio",font=font(28),fill=(50,54,60))
        buf=io.BytesIO();im.save(buf,format="PNG")
        with pdf.open() as doc:
            p=doc.new_page(width=595,height=842);p.insert_image(p.rect,stream=buf.getvalue())
            doc.new_page(width=595,height=842)
            p=doc.new_page(width=595,height=842);p.insert_text((48,90),"PDFPulito - pagina digitale",fontsize=24)
            p.insert_text((48,150),"Testo digitale preservato.",fontsize=16)
            doc.save(src)
        with pdf.open(src) as doc: doc[0].get_pixmap(matrix=pdf.Matrix(1,1)).save(out/"10_original_page.png")
        original=digest(src)
        initialize_language("it");product.save_theme("light",100);app=product.App();app.update()
        u=ctypes.windll.user32
        u.FindWindowW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p];u.FindWindowW.restype=ctypes.c_void_p
        u.PostMessageW.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_size_t,ctypes.c_ssize_t];u.PostMessageW.restype=ctypes.c_int
        u.GetDlgItem.argtypes=[ctypes.c_void_p,ctypes.c_int];u.GetDlgItem.restype=ctypes.c_void_p
        u.IsWindow.argtypes=[ctypes.c_void_p];u.IsWindow.restype=ctypes.c_int
        dialogs=[];errors=[]
        def wrapped(original_func,button,title=None,message=None,**kw):
            number=len(dialogs)+1;dialogs.append({"title":str(title),"message":str(message)})
            def snap():
                end=time.monotonic()+10;hwnd=None
                while time.monotonic()<end:
                    hwnd=u.FindWindowW("#32770",str(title))
                    if hwnd:break
                    time.sleep(.1)
                if not hwnd:print("Missing dialog",title,flush=True);os._exit(3)
                time.sleep(.35)
                try:
                    im=ImageGrab.grab(window=hwnd).convert("RGB")
                    if im.width<100 or im.height<60:raise RuntimeError("Small dialog")
                    im.save(out/f"dialog_{number:02d}.png")
                except Exception as e:errors.append(str(e))
                finally:
                    ctrl=u.GetDlgItem(hwnd,button)
                    if ctrl:u.PostMessageW(ctrl,0xF5,0,0)
                    time.sleep(.5)
                    if u.IsWindow(hwnd):u.PostMessageW(hwnd,0x111,button,ctrl or 0)
                    time.sleep(.5)
                    if button==1 and u.IsWindow(hwnd):u.PostMessageW(hwnd,0x10,0,0)
                time.sleep(1)
                if u.IsWindow(hwnd):print("Dialog failed to close",title,flush=True);os._exit(4)
            threading.Thread(target=snap,daemon=True).start()
            return original_func(title=title,message=message,**kw)
        ask=mb.askyesno;info=mb.showinfo;err=mb.showerror
        mb.askyesno=lambda title=None,message=None,**kw:wrapped(ask,6,title,message,**kw)
        mb.showinfo=lambda title=None,message=None,**kw:wrapped(info,1,title,message,**kw)
        mb.showerror=lambda title=None,message=None,**kw:wrapped(err,1,title,message,**kw)
        try:
            frame(app,"01_home")
            app.add_paths([src]);pump(app,lambda:bool(app._thumb_refs));frame(app,"02_loaded")
            app.preset.set("Stampa: fondo bianco");app.apply_preset()
            app.vars["blank"].set(True);app.vars["preserve_text"].set(True);app.vars["ocr"].set(False)
            app.compare_mode.set("Affiancate");app.set_compare_mode()
            app.preview_button.invoke();pump(app,lambda:not app.preview_busy)
            assert app.preview_images is not None
            before,after=app.preview_images
            assert digest(src)==original
            frame(app,"03_comparison")
            app.compare_mode.set("Alternata");app.set_compare_mode();app.swap_compare();app.update();frame(app,"04_original")
            app.swap_compare();app.update();frame(app,"05_clean")
            app.step_page(1);pump(app,lambda:not app.preview_busy)
            def walk(w):
                yield w
                for c in w.winfo_children():yield from walk(c)
            app.settings_canvas.yview_moveto(0);app.update()
            for w in walk(app):
                try:
                    if "Rimuovi pagine quasi bianche" in str(w.cget("text")):
                        offset=w.winfo_rooty()-app.settings_canvas.winfo_rooty()-60
                        app.settings_canvas.yview_moveto(max(0,offset/app.settings_canvas.bbox("all")[3]));break
                except Exception:pass
            app.update();frame(app,"06_blank")
            app.page.set(1);app.start_preview();pump(app,lambda:not app.preview_busy)
            app.settings_canvas.yview_moveto(1);app.directory.set(str(dest));app.update()
            frame(app,"07_destination")
            app.start_button.invoke();pump(app,lambda:not app.busy)
            result=dest/"Demo_scansione_pulito.pdf"
            assert result.is_file(),app.status.get()
            assert digest(src)==original
            with pdf.open(result) as doc:
                assert len(doc)==2,len(doc)
                assert "Testo digitale preservato." in doc[1].get_text(),doc[1].get_text()
                doc[0].get_pixmap(matrix=pdf.Matrix(1,1)).save(out/"08_result_page.png")
                doc[1].get_pixmap(matrix=pdf.Matrix(1,1)).save(out/"11_digital_page.png")
                pages=len(doc)
            frame(app,"09_done")
            assert not errors,errors
            assert len(dialogs)==2,dialogs
            (out/"verification.json").write_text(json.dumps({"version":VERSION,"sha256_before":original,"sha256_after":digest(src),"original_pages":3,"result_pages":pages,"digital_text_preserved":True,"blank_removed":1,"dialogs":dialogs},indent=2,ensure_ascii=False),encoding="utf-8")
        finally:app.destroy()
if __name__=="__main__":main()
