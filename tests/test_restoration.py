"""Restoration, page geometry, searchable output and recovery tests."""
import dataclasses, hashlib, io, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import pymupdf as pdf
from engine import Settings, PagePlan, Cancelled, process, preview, restore_scan
from restoration import dark_border_box, suppress_shadows, remove_isolated_spots, fit_geometry, PAPER_MM, MM_TO_PT

def scan_image():
    w,h=1000,1400
    background=np.broadcast_to(np.linspace(155,242,w,dtype=np.uint8),(h,w))
    im=Image.fromarray(background).convert("RGB")
    draw=ImageDraw.Draw(im)
    draw.rectangle((0,0,29,h-1),fill=(15,15,15))
    draw.rectangle((0,0,w-1,39),fill=(10,10,10))
    draw.rectangle((w-20,0,w-1,h-1),fill=(15,15,15))
    draw.rectangle((0,h-25,w-1,h-1),fill=(10,10,10))
    for j,line in enumerate(["QUESTO DOCUMENTO CONTIENE TESTO",
                             "DOCUMENTO ITALIANO DI PROVA",
                             "Il testo rimane ricercabile dopo il restauro."]):
        draw.text((120,180+100*j),line,fill=(10,10,10),font_size=34)
    draw.rectangle((160,660,450,730),fill=(190,40,30))
    draw.point((805,1000),fill=(15,15,15))
    return im

def add_scan(doc,im,w=360,h=504):
    p=doc.new_page(width=w,height=h)
    b=io.BytesIO();im.save(b,"PNG");p.insert_image(p.rect,stream=b.getvalue());return p

def vector_page(doc,angle=0):
    p=doc.new_page(width=400,height=560)
    p.insert_text((55,75),"Digital text - preserved")
    p.insert_text((55,105),"A second line of text.")
    p.draw_rect(pdf.Rect(55,140,110,205),color=(0,0,1),fill=(0,0,1))
    p.set_rotation(angle);return p

def base(**kw):
    return dataclasses.replace(Settings(dpi=200,clean=0,contrast=0,sharpen=0,quality=100),**kw)

class RestorationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name);self.src=self.root/"source.pdf";self.out=self.root/"output.pdf"
    def tearDown(self): self.temp.cleanup()
    def test_dark_borders_all_sides(self):
        im=scan_image()
        box=dark_border_box(im)
        self.assertEqual(box,(30,40,980,1375))
        self.assertGreater(im.crop(box).getpixel((0,0))[0],100)
        self.assertEqual(im.crop(box).getpixel((130,620)),(190,40,30))
    def test_border_no_crop_white_photo_and_edge_text(self):
        im=Image.new("RGB",(800,1000),"white")
        d=ImageDraw.Draw(im);d.text((0,80),"Testo al margine",fill="black",font_size=42)
        self.assertEqual(dark_border_box(im),(0,0,800,1000))
        d.rectangle((0,0,190,999),fill="black")
        self.assertEqual(dark_border_box(im),(0,0,800,1000))
        self.assertEqual(dark_border_box(Image.new("RGB",(500,700),"black")),(0,0,500,700))
    def test_shadow_strength_and_ink_preservation(self):
        im=scan_image().crop((30,40,980,1375))
        self.assertEqual(suppress_shadows(im,0).tobytes(),im.tobytes())
        after=suppress_shadows(im,100)
        before_bg=np.asarray(im)[850:920,70:180,0].mean()
        after_bg=np.asarray(after)[850:920,70:180,0].mean()
        self.assertGreater(after_bg,before_bg+45)
        # Main dark marks and colored swatch remain strongly distinguishable.
        self.assertLess(np.asarray(after)[150:265,100:700].min(),30)
        r,g,b=after.getpixel((160,650));self.assertGreater(r-g,110);self.assertGreater(r-b,110)
    def test_spots_only_neutral_isolated_not_near_text(self):
        im=Image.new("RGB",(400,400),(235,235,235))
        d=ImageDraw.Draw(im);d.point((50,50),fill="black");d.point((100,159),fill="black")
        d.rectangle((103,150,106,210),fill="black")
        d.point((250,200),fill=(155,0,0));d.point((0,0),fill="black")
        d.point((310,160),fill="black");d.point((333,255),fill="black")
        after,n=remove_isolated_spots(im,300)
        self.assertEqual(n,3)
        self.assertEqual(after.getpixel((50,50)),(235,235,235))
        self.assertEqual(after.getpixel((310,160)),(235,235,235))
        self.assertEqual(after.getpixel((100,159)),(0,0,0))
        self.assertEqual(after.getpixel((104,175)),(0,0,0))
        self.assertEqual(after.getpixel((250,200)),(155,0,0))
        self.assertEqual(after.getpixel((0,0)),(0,0,0))
    def test_formats_exact_margin_and_no_distortion(self):
        for size,(a,b) in PAPER_MM.items():
            for orientation in ("Verticale","Orizzontale","Auto"):
                with self.subTest(size=size,orientation=orientation):
                    s=base(paper_size=size,format_orientation=orientation,margin_mm=10)
                    tw,th,(x0,y0,x1,y1)=fit_geometry(600,400,s)
                    expected=(a,b) if orientation=="Verticale" else (b,a)
                    self.assertAlmostEqual(tw/MM_TO_PT,expected[0],places=5)
                    self.assertAlmostEqual(th/MM_TO_PT,expected[1],places=5)
                    self.assertAlmostEqual((x1-x0)/(y1-y0),1.5)
                    self.assertGreaterEqual(x0,10*MM_TO_PT-1e-7)
                    self.assertGreaterEqual(y0,10*MM_TO_PT-1e-7)
                    self.assertAlmostEqual(x0,tw-x1)
                    self.assertAlmostEqual(y0,th-y1)
    def test_validate_formats(self):
        for changes in ({"paper_size":"Letter"},{"format_orientation":"x"},{"margin_mm":31},{"margin_mm":-1},{"shadow":101}):
            with self.subTest(changes=changes),self.assertRaises(ValueError): base(**changes).validate()
    def test_scan_restoration_and_ocr_preview_same_geometry(self):
        with pdf.open() as doc: add_scan(doc,scan_image());doc.save(self.src)
        sha=hashlib.sha256(self.src.read_bytes()).digest()
        s=base(border_crop=True,shadow=80,spot_remove=True,paper_size="A4",margin_mm=8,ocr=True,language="ita")
        before,after,note=preview(self.src,0,s)
        self.assertIn("Bordi scuri ritagliati",note)
        self.assertIn("210.0×297.0 mm",note)
        self.assertAlmostEqual(after.width/after.height,210/297,delta=.003)
        self.assertEqual(after.getpixel((0,0)),(255,255,255))
        r=process(self.src,self.out,s)
        self.assertEqual((r["border_cropped"],r["shadow_corrected"],r["formatted"]),(1,1,1))
        with pdf.open(self.out) as d:
            p=d[0];self.assertAlmostEqual(p.rect.width/MM_TO_PT,210,places=3)
            self.assertAlmostEqual(p.rect.height/MM_TO_PT,297,places=3)
            self.assertIn("DOCUMENTO",p.get_text().upper())
            self.assertTrue(p.search_for("ITALIANO"))
            pix=p.get_pixmap(matrix=pdf.Matrix(.2,.2));self.assertEqual(pix.pixel(0,0),(255,255,255))
        self.assertEqual(sha,hashlib.sha256(self.src.read_bytes()).digest())
    def test_crop_only_no_format_reduces_actual_size(self):
        with pdf.open() as doc: add_scan(doc,scan_image());doc.save(self.src)
        s=base(border_crop=True)
        b,a,note=preview(self.src,0,s);self.assertLess(a.width,b.width);self.assertLess(a.height,b.height)
        report=process(self.src,self.out,s);self.assertEqual(report["border_cropped"],1)
        with pdf.open(self.out) as d:
            self.assertAlmostEqual(d[0].rect.width,360*.95,delta=1)
            self.assertAlmostEqual(d[0].rect.height,504*(1335/1400),delta=1)
    def test_normalize_digital_unselected_rotated_and_blank(self):
        with pdf.open() as doc:
            p=vector_page(doc,90)
            p.add_rect_annot(pdf.Rect(60,220,110,250)).update()
            vector_page(doc,0)
            doc.new_page(width=200,height=300)
            doc.save(self.src)
        s=base(paper_size="A5",format_orientation="Orizzontale",margin_mm=5,border_crop=True)
        plan=PagePlan("2","","1:270")
        r=process(self.src,self.out,s,plan=plan)
        self.assertEqual((r["formatted"],r["unchanged"],r["preserved"],r["manual_rotated"]),(3,2,1,1))
        with pdf.open(self.out) as d:
            for p in d:
                self.assertAlmostEqual(p.rect.width/MM_TO_PT,210,places=3)
                self.assertAlmostEqual(p.rect.height/MM_TO_PT,148,places=3)
                self.assertFalse(p.get_images())
            for p in (d[0],d[1]): self.assertIn("Digital text",p.get_text())
            self.assertFalse(d[2].get_text())
            for p in (d[0],d[1]):
                lines=[line for block in p.get_text("dict")["blocks"] if "lines" in block for line in block["lines"]]
                self.assertAlmostEqual(lines[0]["dir"][0],1,places=3)
        self.assertIn("non selezionata",preview(self.src,0,s,plan)[2])
    def test_rotated_copy_keeps_visual_orientation(self):
        with pdf.open() as doc: vector_page(doc,90);doc.save(self.src)
        s=base(paper_size="A4",format_orientation="Auto",margin_mm=0)
        process(self.src,self.out,s,plan=PagePlan("nessuna"))
        with pdf.open(self.out) as d:
            p=d[0]
            self.assertGreater(p.rect.width,p.rect.height)
            lines=[line for block in p.get_text("dict")["blocks"] if "lines" in block for line in block["lines"]]
            self.assertAlmostEqual(lines[0]["dir"][1],1,places=3)
    def test_cancel_resume_new_settings_and_stats(self):
        with pdf.open() as doc:
            for _ in range(3): add_scan(doc,scan_image())
            doc.save(self.src)
        s=base(border_crop=True,shadow=70,paper_size="A3")
        stop=False
        def cb(n,t,m):
            nonlocal stop
            if n==1: stop=True
        with self.assertRaises(Cancelled): process(self.src,self.out,s,cb,lambda:stop,batch=2)
        with self.assertRaises(RuntimeError): process(self.src,self.out,dataclasses.replace(s,paper_size="A4"))
        r=process(self.src,self.out,s,batch=2)
        self.assertEqual((r["border_cropped"],r["shadow_corrected"],r["formatted"]),(3,3,3))
    def test_blank_with_borders_removed_before_format(self):
        im=Image.new("RGB",(800,1000),"white")
        ImageDraw.Draw(im).rectangle((0,0,799,25),fill="black")
        with pdf.open() as doc: add_scan(doc,im,w=400,h=500);vector_page(doc);doc.save(self.src)
        s=base(border_crop=True,blank=True,paper_size="A4",margin_mm=30)
        r=process(self.src,self.out,s)
        self.assertEqual((r["blank_removed"],r["formatted"],r["output_pages"]),(1,1,1))
    def test_default_off_unchanged(self):
        im=scan_image();s=base()
        after,w,h,blank,stats=restore_scan(im,360,504,s,200)
        self.assertEqual(im.tobytes(),after.tobytes())
        self.assertEqual((w,h,blank),(360,504,False))
        self.assertEqual(sum(stats.values()),0)

if __name__=="__main__": unittest.main()
