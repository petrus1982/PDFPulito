import hashlib,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import pymupdf as pdf
from PIL import Image
from archive_security import *
from compare_convert import *
from engine import Cancelled

class Security080(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.p=Path(self.temp.name)
        self.src=self.p/"source.pdf"
        with pdf.open() as d:
            for i in range(2):
                pg=d.new_page(width=240,height=180);pg.insert_text((25,45),"SECRET ALPHA "+str(i),fontsize=14)
                pg.draw_rect(pdf.Rect(35,90,90,130),color=(0,0,1),fill=(0,0,1))
            d.set_metadata({"title":"SECRET METADATA"});d.embfile_add("secret.txt",b"SECRET ATTACHMENT")
            d.save(self.src)
        self.h=hashlib.sha256(self.src.read_bytes()).digest()
    def unchanged(self):self.assertEqual(hashlib.sha256(self.src.read_bytes()).digest(),self.h)
    def test_pdfa_real(self):
        out=self.p/"archive.pdf";r=archive_pdf(self.src,out,dpi=100)
        self.assertTrue(r["compliant"]);self.assertTrue(validate_pdfa(out)["compliant"])
        with pdf.open(out) as d:self.assertEqual(len(d),2);self.assertEqual(d.embfile_count(),0);self.assertFalse(d[0].get_text())
        self.unchanged()
    def test_pdfa_ocr(self):
        out=self.p/"ocr.pdf";r=archive_pdf(self.src,out,dpi=200,ocr=True,language="eng",pages="1")
        self.assertTrue(r["compliant"])
        with pdf.open(out) as d:self.assertEqual(len(d),1);self.assertIn("ALPHA",d[0].get_text().upper())
    def test_pdfa_original_noncompliant(self):
        self.assertFalse(validate_pdfa(self.src)["compliant"])
    def test_pdfa_failed_validation_no_publication(self):
        out=self.p/"bad.pdf"
        with patch("archive_security.validate_pdfa",return_value={"compliant":False,"failures":["test"]}):
            with self.assertRaises(RuntimeError):archive_pdf(self.src,out,dpi=72)
        self.assertFalse(out.exists());self.unchanged()
    def test_pdfa_existing(self):
        with self.assertRaises(FileExistsError):archive_pdf(self.src,self.src,dpi=72)
    def test_pdfa_cancel(self):
        out=self.p/"cancel.pdf"
        with self.assertRaises(Cancelled):archive_pdf(self.src,out,cancel=lambda:True)
        self.assertFalse(out.exists())
    def test_protect_decrypt(self):
        out=self.p/"protected.pdf";clear=self.p/"clear.pdf"
        r=protect_pdf(self.src,out,"testuser1","testowner1",("stampa",))
        self.assertEqual(r["encryption"],"AES-256 (R6)")
        with pdf.open(out) as d:
            self.assertTrue(d.needs_pass);self.assertFalse(d.authenticate("wrong"))
            self.assertTrue(d.authenticate("testuser1")&2)
            self.assertFalse(d.permissions&pdf.PDF_PERM_COPY);self.assertTrue(d.permissions&pdf.PDF_PERM_PRINT)
        decrypt_pdf(out,clear,"testowner1")
        with pdf.open(clear) as d:
            self.assertFalse(d.needs_pass);self.assertEqual(d.embfile_count(),1);self.assertIn("SECRET",d[0].get_text())
        self.unchanged()
    def test_owner_required(self):
        out=self.p/"locked.pdf";protect_pdf(self.src,out,"testuser1","testowner1")
        with self.assertRaises(ValueError):inspect_input(out,"testuser1")
        with self.assertRaises(ValueError):decrypt_pdf(out,self.p/"clear.pdf","testuser1")
        self.assertFalse((self.p/"clear.pdf").exists())
    def test_empty_user_password_still_requires_owner(self):
        out=self.p/"locked.pdf"
        with pdf.open(self.src) as d:d.save(out,encryption=pdf.PDF_ENCRYPT_AES_256,user_pw="",owner_pw="testowner1",permissions=0)
        with self.assertRaises(ValueError):inspect_input(out)
        self.assertTrue(inspect_input(out,"testowner1").encrypted)
    def test_invalid_password_pair(self):
        for u,o in (("too","testowner1"),("testuser1","testuser1"),("testuser1","short")):
            with self.assertRaises(ValueError):protect_pdf(self.src,self.p/"x.pdf",u,o)
        self.assertFalse((self.p/"x.pdf").exists())
    def test_redact_search_and_sanitize(self):
        s=inspect_input(self.src);rects=search_redactions(s,"SECRET")
        self.assertEqual(len(rects),2);out=self.p/"red.pdf"
        r=redact_pdf(s,out,rects,dpi=144)
        self.assertEqual(r["regions"],2)
        with pdf.open(out) as d:
            self.assertEqual(d.embfile_count(),0);self.assertNotIn("SECRET",str(d.metadata))
            for p,region in zip(d,rects):
                pix=p.get_pixmap(matrix=pdf.Matrix(2,2))
                self.assertEqual(pix.pixel(int((region.x0+region.x1)/2*pix.width),int((region.y0+region.y1)/2*pix.height)),(0,0,0))
                self.assertEqual(p.get_text(),"")
        self.assertNotIn(b"SECRET",out.read_bytes());self.unchanged()
    def test_rotated_redaction(self):
        src=self.p/"rotated.pdf";out=self.p/"rotated_redacted.pdf"
        with pdf.open() as d:
            p=d.new_page(width=200,height=100);p.insert_text((10,20),"SECRET");p.set_rotation(90);d.save(src)
        s=inspect_input(src);r=search_redactions(s,"SECRET")[0]
        self.assertTrue(r.x0>.65);redact_pdf(s,out,[r],dpi=144)
        with pdf.open(out) as d:
            pix=d[0].get_pixmap(matrix=pdf.Matrix(2,2))
            self.assertEqual(pix.pixel(int((r.x0+r.x1)/2*pix.width),int((r.y0+r.y1)/2*pix.height)),(0,0,0))
    def test_drag_normalize(self):
        r=from_pixels(1,(300,90,-20,20),(200,100));self.assertEqual((r.x0,r.y0,r.x1,r.y1),(0,.2,1,.9))
    def test_redaction_requires_regions(self):
        with self.assertRaises(ValueError):redact_pdf(inspect_input(self.src),self.p/"no.pdf",[])
    def test_redaction_cancel(self):
        out=self.p/"cancel.pdf"
        with self.assertRaises(Cancelled):redact_pdf(inspect_input(self.src),out,[Redaction(0,.1,.1,.2,.2)],cancel=lambda:True)
        self.assertFalse(out.exists())
    def test_changed_source(self):
        s=inspect_input(self.src);self.src.write_bytes(self.src.read_bytes()+b" ")
        with self.assertRaises(RuntimeError):redact_pdf(s,self.p/"changed.pdf",[Redaction(0,.1,.1,.2,.2)])
    def test_same_compare(self):
        r=compare_pdfs(self.src,self.src);self.assertEqual(r["different_pages"],0)
        self.assertEqual(r["rows"][0]["different_pixels_pct"],0)
    def test_compare_changed_and_extra(self):
        other=self.p/"other.pdf"
        with pdf.open() as d:
            p=d.new_page(width=200,height=180);p.insert_text((25,45),"Different");d.save(other)
        r=compare_pdfs(self.src,other);self.assertEqual(r["different_pages"],2)
        self.assertTrue(r["rows"][0]["text_changed"]);self.assertTrue(r["rows"][0]["size_changed"])
        self.assertGreater(r["rows"][0]["different_pixels_pct"],0);self.assertEqual(r["rows"][1]["status"],"Solo A")
        ims=comparison_preview(self.src,other,0);self.assertEqual(len(ims),3);self.assertEqual(ims[0].size,ims[1].size)
        save_comparison(r,self.p/"report.json");self.assertEqual(json.loads((self.p/"report.json").read_text()),r)
        self.assertNotIn("SECRET",(self.p/"report.json").read_text())
    def test_compare_cancel(self):
        with self.assertRaises(Cancelled):compare_pdfs(self.src,self.src,cancel=lambda:True)
    def test_formats(self):
        for fmt,ext in (("PNG","png"),("JPEG","jpg"),("TIFF","tif")):
            folder=self.p/fmt;folder.mkdir()
            r=pdf_to_images(self.src,folder,format=fmt,dpi=144,pages="2")
            self.assertEqual(r["images"],1)
            with Image.open(folder/f"source-p0002.{ext}") as im:
                self.assertEqual(im.size,(480,360));self.assertEqual(im.format,fmt)
        self.unchanged()
    def test_images_no_overwrite(self):
        folder=self.p/"images";folder.mkdir();existing=folder/"source-p0001.png";existing.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):pdf_to_images(self.src,folder,dpi=72)
        self.assertEqual(existing.read_bytes(),b"keep");self.assertEqual(len(list(folder.iterdir())),1)
    def test_images_cancel(self):
        folder=self.p/"images";folder.mkdir()
        with self.assertRaises(Cancelled):pdf_to_images(self.src,folder,cancel=lambda:True)
        self.assertFalse(list(folder.iterdir()))
    def test_import_multipage_tiff_and_alpha(self):
        tif=self.p/"multi.tif";png=self.p/"alpha.png";out=self.p/"images.pdf"
        Image.new("RGB",(120,80),"red").save(tif,save_all=True,append_images=[Image.new("RGB",(80,120),"blue")])
        Image.new("RGBA",(100,100),(255,0,0,0)).save(png)
        r=images_to_pdf([tif,png],out,dpi=100);self.assertEqual(r["pages"],3)
        with pdf.open(out) as d:
            self.assertAlmostEqual(d[0].rect.width,86.4,places=3);self.assertEqual(d[2].get_pixmap().pixel(1,1),(255,255,255))
    def test_import_exif(self):
        jpg=self.p/"rot.jpg";out=self.p/"images.pdf";im=Image.new("RGB",(100,60),"red");exif=im.getexif();exif[274]=6;im.save(jpg,exif=exif)
        images_to_pdf([jpg],out,dpi=72)
        with pdf.open(out) as d:self.assertEqual((d[0].rect.width,d[0].rect.height),(60,100))
    def test_import_cancel(self):
        im=self.p/"a.png";Image.new("RGB",(100,60),"white").save(im);out=self.p/"out.pdf"
        with self.assertRaises(Cancelled):images_to_pdf([im],out,cancel=lambda:True)
        self.assertFalse(out.exists())
    def test_roundtrip(self):
        folder=self.p/"export";folder.mkdir()
        r=pdf_to_images(self.src,folder,dpi=72);sources=sorted(folder.glob("*.png"));out=self.p/"back.pdf";images_to_pdf(sources,out,dpi=72)
        with pdf.open(out) as d:
            self.assertEqual(len(d),2);self.assertEqual(d[0].rect.width,240)
    def test_cli(self):
        import subprocess,sys
        r=subprocess.run([sys.executable,"security_cli.py","compare",str(self.src),str(self.src)],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(r.stdout)["different_pages"],0)

if __name__=="__main__":unittest.main()
