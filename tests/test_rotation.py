"""Automatic/manual rotation regression tests using locally generated documents."""
import dataclasses, hashlib, io, tempfile, unittest
from pathlib import Path
import pymupdf as pdf
from PIL import Image,ImageDraw
from engine import (PagePlan,Settings,Cancelled,process,preview,digital_orientation,
                    rotated_image,is_digital,orientation_score)
def words_image():
    image=Image.new("RGB",(1240,1754),"white")
    draw=ImageDraw.Draw(image)
    for i,line in enumerate(["QUESTO DOCUMENTO CONTIENE TESTO",
        "Il documento di prova è in italiano.",
        "Questa pagina contiene informazioni.",
        "The text in this document is English.",
        "The page can be read in both languages.",
        "Questo è un esempio di testo per la lettura."]):
        draw.text((70,100+i*100),line,fill="black",font_size=38)
    return image

def insert_scan(doc,im,angle=0):
    im=rotated_image(im,angle)
    w,h=(595,842) if im.width<im.height else (842,595)
    p=doc.new_page(width=w,height=h)
    stream=io.BytesIO(); im.save(stream,"PNG")
    p.insert_image(p.rect,stream=stream.getvalue())
    return p

def vector_page(doc,angle):
    p=doc.new_page(width=400,height=560)
    p.insert_text((55,75),"Questo documento è un esempio di testo.")
    p.insert_text((55,105),"The text in this document is English.")
    p.set_rotation(angle)
    return p

class RotationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.src=self.root/"source.pdf"; self.out=self.root/"output.pdf"
    def tearDown(self): self.temp.cleanup()
    def test_validate_rotations(self):
        self.assertEqual(PagePlan(rotations="1:0, 3:270").rotation_map(3),{0:0,2:270})
        for v in ("0:90","4:90","1:45","1:90,1:180","2","2:-90","x:90"):
            with self.subTest(v=v),self.assertRaises(ValueError):
                PagePlan(rotations=v).resolve(3)
    def test_manual_copy_no_raster_and_source_unchanged(self):
        with pdf.open() as d:
            vector_page(d,90); vector_page(d,0);d.save(self.src)
        initial=hashlib.sha256(self.src.read_bytes()).digest()
        r=process(self.src,self.out,Settings(),plan=PagePlan("nessuna","","1:90,2:270"))
        self.assertEqual(r["manual_rotated"],2);self.assertEqual(r["auto_rotated"],0)
        with pdf.open(self.out) as d:
            self.assertEqual((d[0].rotation,d[1].rotation),(180,270))
            self.assertIn("documento",d[0].get_text())
            self.assertFalse(d[1].get_images())
        self.assertEqual(initial,hashlib.sha256(self.src.read_bytes()).digest())
    def test_digital_auto_and_manual_override(self):
        with pdf.open() as d:
            for a in (0,90,180,270): vector_page(d,a)
            vector_page(d,90);d.save(self.src)
        s=Settings(auto_rotate=True)
        with pdf.open(self.src) as d:
            self.assertEqual([digital_orientation(p) for p in d],[0,270,180,90,270])
        r=process(self.src,self.out,s,plan=PagePlan("tutte","","5:0"))
        self.assertEqual(r["auto_rotated"],3); self.assertEqual(r["manual_rotated"],0)
        with pdf.open(self.out) as d:
            self.assertEqual([p.rotation for p in d],[0,0,0,0,90])
            self.assertTrue(all("documento" in p.get_text() for p in d))
    def test_digital_mixed_directions_uncertain(self):
        with pdf.open() as d:
            p=d.new_page(width=400,height=560)
            p.insert_text((40,60),"Questo documento contiene informazioni.")
            p.insert_text((40,90),"The text in this document is English.")
            p.insert_text((100,450),"Questo documento contiene informazioni.",rotate=90)
            p.insert_text((140,450),"The text in this document is English.",rotate=90)
            d.save(self.src)
        r=process(self.src,self.out,Settings(auto_rotate=True))
        self.assertEqual(r["orientation_uncertain"],1);self.assertEqual(r["auto_rotated"],0)
    def test_manual_raster_ocr_and_preview(self):
        with pdf.open() as d: insert_scan(d,words_image(),90);d.save(self.src)
        s=Settings(dpi=150,ocr=True,language="ita+eng")
        plan=PagePlan("tutte","","1:270")
        before,after,note=preview(self.src,0,s,plan)
        self.assertEqual(before.size,after.size[::-1]);self.assertIn("manuale: 270°",note)
        r=process(self.src,self.out,s,plan=plan)
        self.assertEqual(r["manual_rotated"],1)
        with pdf.open(self.out) as d:
            p=d[0];self.assertAlmostEqual(p.rect.width,595);self.assertAlmostEqual(p.rect.height,842)
            self.assertTrue(p.search_for("documento"))
    def test_auto_four_orientations_blank_and_graphic(self):
        im=words_image()
        with pdf.open() as d:
            for a in (0,90,180,270): insert_scan(d,im,a)
            insert_scan(d,Image.new("RGB",im.size,"white"),90)
            graphic=Image.new("RGB",im.size,"white")
            gr=ImageDraw.Draw(graphic);gr.ellipse((300,400,850,900),fill="#8a6f52")
            gr.rectangle((100,1100,1000,1300),fill="#375a7c")
            insert_scan(d,graphic,90)
            d.save(self.src)
        initial=hashlib.sha256(self.src.read_bytes()).digest()
        # Alternate rasterized OCR pages and copies to verify both output paths.
        s=Settings(dpi=150,auto_rotate=True,ocr=True,language="ita+eng",clean=0,contrast=0,sharpen=0)
        r=process(self.src,self.out,s,plan=PagePlan("2,4"))
        self.assertEqual(r["auto_rotated"],3)
        self.assertEqual(r["orientation_uncertain"],2)
        with pdf.open(self.out) as d:
            for p in (d[i] for i in range(4)):
                self.assertAlmostEqual(p.rect.width,595); self.assertAlmostEqual(p.rect.height,842)
            for i in (1,3): self.assertTrue(d[i].search_for("documento"))
            # Copied upside-down scan gets rotation metadata; ambiguous graphics stay unchanged.
            self.assertEqual(d[2].rotation,180)
            self.assertEqual(d[4].rotation,0); self.assertEqual(d[5].rotation,0)
            self.assertGreater(d[5].rect.width,d[5].rect.height)
        self.assertEqual(initial,hashlib.sha256(self.src.read_bytes()).digest())
    def test_resume_manual_selection(self):
        with pdf.open() as d:
            for _ in range(3): vector_page(d,0)
            d.save(self.src)
        s=Settings(); plan=PagePlan("nessuna","","1:90,3:180")
        stop=False
        def cb(n,t,m):
            nonlocal stop
            if n==1: stop=True
        with self.assertRaises(Cancelled):
            process(self.src,self.out,s,cb,lambda:stop,batch=2,plan=plan)
        with self.assertRaises(RuntimeError):
            process(self.src,self.out,s,plan=PagePlan("nessuna","","1:270"))
        r=process(self.src,self.out,s,batch=2,plan=plan)
        self.assertEqual(r["manual_rotated"],2)
        with pdf.open(self.out) as d: self.assertEqual([p.rotation for p in d],[90,0,180])
    def test_deleted_page_not_counted(self):
        with pdf.open() as d:
            for _ in range(2): vector_page(d,0)
            d.save(self.src)
        r=process(self.src,self.out,Settings(),plan=PagePlan("nessuna","1","1:90,2:180"))
        self.assertEqual((r["output_pages"],r["manual_rotated"]),(1,1))
if __name__=="__main__": unittest.main()
