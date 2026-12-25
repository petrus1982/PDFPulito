"""Verifica locale su dati sintetici. Nessun input dell'utente o accesso di rete."""
from __future__ import annotations
import argparse, hashlib, json, os, platform, shutil, tempfile, time
from pathlib import Path
import pymupdf as pdf
import PIL
from PIL import Image, ImageDraw, ImageFont
import numpy
from engine import Settings, PagePlan, Cancelled, check_ocr, searchable_ocr_pdf, process
from archive_security import archive_pdf
from version import VERSION

ROOT = Path(__file__).resolve().parent

def run_diagnostics(*, full=True, cancel=lambda: False, progress=lambda *a: None):
    """Report only synthetic test results and versions; no file paths or usernames."""
    results = []
    steps = 6 if full else 5
    def stopped():
        if cancel():
            raise Cancelled("Diagnostica interrotta.")
    def check(label, action):
        stopped()
        progress(len(results), steps, label)
        start = time.monotonic()
        try:
            detail = action()
            stopped()
            row = {"test": label, "status": "ok", "detail": detail}
        except Cancelled:
            raise
        except Exception as exc:
            # Paths and environmental data may appear in exception strings.
            # Report only the error class and a practical next step.
            row = {"test": label, "status": "errore",
                   "detail": f"{type(exc).__name__}: verifica il pacchetto completo e lo spazio temporaneo."}
        row["seconds"] = round(time.monotonic() - start, 2)
        results.append(row)
        progress(len(results), steps, label)
    try:
        with tempfile.TemporaryDirectory(prefix="pdfpulito-test-") as directory:
            tmp = Path(directory)
            def runtime():
                sample = tmp / "test.bin"
                data = b"PDFPulito test temporaneo"
                sample.write_bytes(data)
                if sample.read_bytes() != data: raise RuntimeError("Verifica I/O")
                return f"Python {platform.python_version()}, PyMuPDF {pdf.VersionBind}, Pillow {PIL.__version__}, NumPy {numpy.__version__}; spazio temporaneo libero: {shutil.disk_usage(tmp).free//(1024**2)} MiB."
            check("Runtime e scrittura temporanea", runtime)
            source = tmp / "test.pdf"
            def pdf_test():
                with pdf.open() as doc:
                    pg = doc.new_page(width=400, height=280)
                    pg.insert_text((28, 55), "PDFPULITO TEST", fontsize=24)
                    doc.save(source)
                with pdf.open(source) as d:
                    if len(d) != 1 or "PDFPULITO TEST" not in d[0].get_text(): raise RuntimeError("Testo non verificato")
                    pix = d[0].get_pixmap()
                    if pix.width < 1 or pix.height < 1: raise RuntimeError("Rendering")
                before = hashlib.sha256(source.read_bytes()).digest()
                out = tmp / "pulito.pdf"
                r = process(source, out, Settings(dpi=150), plan=PagePlan(clean="nessuna",rotations="1:90"), cancel=cancel)
                with pdf.open(out) as d:
                    if r["output_pages"] != 1 or d[0].rotation != 90 or "PDFPULITO TEST" not in d[0].get_text(): raise RuntimeError("Esportazione")
                if before != hashlib.sha256(source.read_bytes()).digest(): raise RuntimeError("Sorgente alterato")
                return "Creazione, rendering, testo, rotazione, salvataggio e sorgente invariato."
            check("Motore PDF e pulizia", pdf_test)
            def models():
                directory = Path(check_ocr(Settings(ocr=True,language="ita+eng")))
                if directory.resolve() != (ROOT/"tessdata").resolve(): raise RuntimeError("Modelli integrati mancanti")
                return "SHA-256 dei modelli integrati ita ed eng verificato."
            check("Integrità dei modelli OCR", models)
            def language_test(language,text,word):
                settings = Settings(ocr=True,language=language)
                modeldir = check_ocr(settings)
                im = Image.new("RGB",(1200,500),"white")
                draw = ImageDraw.Draw(im)
                font = ImageFont.truetype(str(ROOT/"assets"/"fonts"/"DejaVuSans.ttf"),52)
                for i in range(4): draw.text((40,35+i*100),text,font=font,fill="black")
                with pdf.open("pdf",searchable_ocr_pdf(im,200,settings,modeldir)) as doc:
                    if word not in doc[0].get_text().upper(): raise RuntimeError("Testo OCR non riconosciuto")
                return "Riconoscimento effettivo di testo su immagine sintetica."
            check("OCR italiano",lambda:language_test("ita","DOCUMENTO DI PROVA","DOCUMENTO"))
            check("OCR inglese",lambda:language_test("eng","DOCUMENT TEST SAMPLE","DOCUMENT"))
            if full:
                def archive_test():
                    end = time.monotonic() + 90
                    out = tmp/"archive.pdf"
                    result = archive_pdf(source,out,dpi=100,cancel=lambda:cancel() or time.monotonic()>end)
                    if not result.get("compliant"):raise RuntimeError("PDF/A non conforme")
                    return "PDF/A-2b generato e convalidato realmente da veraPDF."
                def archive_with_timeout():
                    try: return archive_test()
                    except Cancelled:
                        if cancel():raise
                        raise TimeoutError("Validazione oltre 90 secondi")
                check("PDF/A-2b e veraPDF",archive_with_timeout)
    except Cancelled:
        return {"version":VERSION,"system":platform.system(),"mode":"completa" if full else "rapida","status":"interrotta","tests":results}
    return {"version":VERSION,"system":platform.system(),"mode":"completa" if full else "rapida",
            "status":"ok" if all(r["status"]=="ok" for r in results) and len(results)==steps else "errore","tests":results}

def save_diagnostic_report(report,path):
    target=Path(path)
    if target.suffix.lower()!=".json": raise ValueError("Scegli un nuovo file JSON.")
    created=False
    try:
        with target.open("x",encoding="utf-8",newline="\n") as f:
            created=True
            json.dump(report,f,ensure_ascii=False,indent=2);f.write("\n")
    except BaseException:
        if created:target.unlink(missing_ok=True)
        raise

def main():
    from i18n import initialize_language, tr, diagnostic_report
    initialize_language()
    parser=argparse.ArgumentParser(description=tr(f"PDFPulito {VERSION}: autodiagnosi offline su dati sintetici"))
    parser.add_argument("--rapida","--quick",action="store_true",help=tr("Non eseguire il test Java/veraPDF."))
    parser.add_argument("--report",help=tr("Salva in un nuovo JSON."))
    args=parser.parse_args()
    result=run_diagnostics(full=not args.rapida)
    localized=diagnostic_report(result)
    if args.report:save_diagnostic_report(localized,args.report)
    print(json.dumps(localized,ensure_ascii=False,indent=2))
    return 0 if result["status"]=="ok" else 1

if __name__=="__main__": raise SystemExit(main())
