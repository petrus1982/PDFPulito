import dataclasses, hashlib, io, json, os, tempfile, unittest
from pathlib import Path
import pymupdf as pdf
from PIL import Image,ImageDraw
from engine import Cancelled
from restoration import MM_TO_PT
from print_layout import (PrintOptions,PRESETS,build_plan,make_plan,preflight,grid_cells,reflect_slots,placement,marks_for,preview,export,sheet_size,read_logo,mirror_x)
from profiles import load_profile,save_profile
def sha(p):return hashlib.sha256(p.read_bytes()).digest()

class PrintTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.src=self.root/"pagine.pdf";self.out=self.root/"stampa.pdf"
        with pdf.open() as d:
            for i in range(1,10):
                p=d.new_page(width=200,height=300)
                p.insert_text((25,35),f"Logical page {i}")
                p.draw_rect(pdf.Rect(25,70,100,130),fill=(i/10,.3,.5),color=(0,0,0))
            d.set_toc([[1,"Page 1",1]])
            d.save(self.src)
        self.digest=sha(self.src)
    def tearDown(self):
        self.assertEqual(sha(self.src),self.digest);self.temp.cleanup()
    def plan(self,**kwargs):return build_plan([self.src],PrintOptions(**kwargs))
    def test_seq_nup(self):
        p=self.plan(rows=2,cols=2)
        self.assertEqual([x.slots for x in p.faces],[(0,1,2,3),(4,5,6,7),(8,None,None,None)])
        self.assertEqual(p.sheets,3)
    def test_selection_order_and_multi_source(self):
        second=self.root/"secondo.pdf"
        with pdf.open() as d:d.new_page().insert_text((20,30),"Second document");d.save(second)
        p=build_plan([self.src,second],PrintOptions(pages="2,10",rows=1,cols=2))
        self.assertEqual(len(p.refs),2);self.assertEqual(p.refs[0].index,1);self.assertEqual(p.refs[1].source.path,second)
        export(p,self.out)
        with pdf.open(self.out) as d:self.assertIn("Logical page 2",d[0].get_text());self.assertIn("Second document",d[0].get_text())
    def test_seq_duplex_even_pad(self):
        p=self.plan(rows=2,cols=2,duplex="Lato lungo")
        self.assertEqual(len(p.faces),4);self.assertEqual(p.faces[-1].slots,(None,)*4)
        self.assertEqual(p.sheets,2)
    def test_repeat(self):
        p=self.plan(mode="Ripetizione",copies=3,rows=2,cols=2,pages="1-2")
        self.assertEqual([f.slots for f in p.faces],[(0,0,0,1),(1,1,None,None)])
    def test_paired_portrait_long(self):
        p=self.plan(mode="Fronte-retro abbinato",duplex="Lato lungo",rows=2,cols=2,pages="1-8")
        self.assertEqual(p.faces[0].slots,(0,2,4,6));self.assertEqual(p.faces[1].slots,(3,1,7,5))
    def test_paired_portrait_short(self):
        p=self.plan(mode="Fronte-retro abbinato",duplex="Lato corto",rows=2,cols=2,pages="1-8")
        self.assertEqual(p.faces[1].slots,(5,7,1,3))
    def test_paired_landscape_axis(self):
        for duplex,expected in (("Lato lungo",(5,7,1,3)),("Lato corto",(3,1,7,5))):
            p=self.plan(mode="Fronte-retro abbinato",duplex=duplex,orientation="Orizzontale",rows=2,cols=2,pages="1-8")
            self.assertEqual(p.faces[1].slots,expected)
    def test_paired_odd_back_and_repeat(self):
        p=self.plan(mode="Fronte-retro abbinato",duplex="Lato lungo",copies=2,rows=1,cols=2,pages="1-3")
        self.assertEqual([f.slots for f in p.faces],[(0,0),(1,1),(2,2),(None,None)])
    def test_cut_stack(self):
        p=self.plan(mode="Taglio in pile",rows=2,cols=2)
        self.assertEqual([f.slots for f in p.faces],[(0,3,6,None),(1,4,7,None),(2,5,8,None)])
        piles=[f.slots[j] for j in range(4) for f in p.faces if f.slots[j] is not None]
        self.assertEqual(piles,list(range(9)))
    def test_cut_stack_duplex(self):
        p=self.plan(mode="Taglio in pile",duplex="Lato lungo",rows=1,cols=2)
        self.assertEqual([f.slots for f in p.faces],[(0,6),(7,1),(2,8),(None,3),(4,None),(None,5)])
    def test_booklet(self):
        p=self.plan(mode="Libretto",rows=1,cols=2,duplex="Lato corto",orientation="Orizzontale",pages="1-8")
        self.assertEqual([f.slots for f in p.faces],[(7,0),(1,6),(5,2),(3,4)])
        self.assertEqual(p.sheets,2)
    def test_booklet_padding_and_signature(self):
        p=self.plan(mode="Libretto",rows=1,cols=2,duplex="Lato corto",orientation="Orizzontale",signature_sheets=1)
        self.assertEqual(len(p.faces),6);self.assertEqual(p.faces[-2].slots,(None,8));self.assertEqual(p.faces[-1].slots,(None,None))
        self.assertEqual(p.faces[0].slots,(3,0));self.assertEqual(p.faces[2].slots,(7,4))
    def test_separate_sides(self):
        p=self.plan(mode="Fronte-retro abbinato",duplex="Lato lungo",rows=1,cols=2,sides="Solo retri")
        self.assertEqual([i for i,f in p.output_faces],[1,3,5])
        export(p,self.out)
        with pdf.open(self.out) as d:
            self.assertEqual(len(d),3);self.assertIn("Logical page 2",d[0].get_text());self.assertNotIn("Logical page 1",d[0].get_text())
    def test_mirrored_binding_and_physical_cell(self):
        for orientation in ("Verticale","Orizzontale"):
            for duplex in ("Lato lungo","Lato corto"):
                o=PrintOptions(orientation=orientation,duplex=duplex,binding_mm=12,rows=2,cols=3)
                w,h=sheet_size(o);a=grid_cells(o,w,h,False);b=grid_cells(o,w,h,True)
                mirrored=reflect_slots(tuple(range(6)),o,w,h)
                for j,i in enumerate(mirrored):
                    ca=a[i];cb=b[j]
                    target=pdf.Rect(w-ca.x1,ca.y0,w-ca.x0,ca.y1) if mirror_x(o,w,h) else pdf.Rect(ca.x0,h-ca.y1,ca.x1,h-ca.y0)
                    self.assertTrue(all(abs(x-y)<1e-4 for x,y in zip(target,cb)))
    def test_binding_booklet_inner(self):
        o=dataclasses.replace(PRESETS["Libretto A4 → A5"],margin_mm=10,binding_mm=5,gap_mm=4)
        w,h=sheet_size(o);a,b=grid_cells(o,w,h,False)
        self.assertAlmostEqual((b.x0-a.x1)/MM_TO_PT,14,places=4)
    def test_custom_85x55_trim_and_marks_inside_sheet(self):
        o=PRESETS["8 biglietti 85×55 su A4"];w,h=sheet_size(o)
        for c in grid_cells(o,w,h,False):
            f,d,r=placement(c,100,140,o)
            self.assertAlmostEqual(f.width/MM_TO_PT,85,places=4);self.assertAlmostEqual(f.height/MM_TO_PT,55,places=4)
            self.assertTrue(f.contains(d));self.assertAlmostEqual(d.width/d.height,140/100 if r else 100/140,places=4)
            for a,b in marks_for(f,o.mark_mm*MM_TO_PT):
                for pt in (a,b):self.assertTrue(0<=pt[0]<=w and 0<=pt[1]<=h)
    def test_actual_size_rotate(self):
        o=PrintOptions(rows=1,cols=1,sizing="Dimensione reale",paper="A5",auto_rotate=True)
        w,h=sheet_size(o);cell=grid_cells(o,w,h,False)[0]
        frame,content,r=placement(cell,150*MM_TO_PT,100*MM_TO_PT,o)
        self.assertEqual(r,90);self.assertAlmostEqual(frame.height,150*MM_TO_PT,places=4)
        with self.assertRaises(ValueError):placement(cell,500*MM_TO_PT,500*MM_TO_PT,o)
    def test_paired_real_size_mismatch(self):
        path=self.root/"diversi.pdf"
        with pdf.open() as d:d.new_page(width=200,height=300);d.new_page(width=210,height=300);d.save(path)
        p=build_plan([path],PrintOptions(mode="Fronte-retro abbinato",duplex="Lato lungo",rows=1,cols=1,sizing="Dimensione reale"))
        with self.assertRaises(ValueError):preflight(p)
        with self.assertRaises(ValueError):export(p,self.out)
        self.assertFalse(self.out.exists())
    def test_digital_vector_text_and_dimensions(self):
        p=self.plan(rows=2,cols=2,marks=True,margin_mm=8,gap_mm=8)
        r=export(p,self.out);self.assertEqual(r["output_faces"],3)
        with pdf.open(self.out) as d:
            self.assertAlmostEqual(d[0].rect.width,210*MM_TO_PT,places=3);self.assertAlmostEqual(d[0].rect.height,297*MM_TO_PT,places=3)
            for i in range(1,5):self.assertIn(f"Logical page {i}",d[0].get_text())
            self.assertEqual(len(d[0].get_images()),0)
            self.assertGreaterEqual(len(d[0].get_drawings()),4)
    def test_physical_pair_positions(self):
        o=dataclasses.replace(PRESETS["8 biglietti fronte-retro"],copies=1,rows=2,cols=2,pages="1-8",auto_rotate=False)
        p=build_plan([self.src],o);export(p,self.out)
        with pdf.open(self.out) as d:
            for i in range(4):
                front=d[0].search_for(f"Logical page {i*2+1}")[0];back=d[1].search_for(f"Logical page {i*2+2}")[0]
                # In a physical flip, x cells reflect; text stays upright on back.
                center=front.tl+front.br;bc=back.tl+back.br
                self.assertEqual(front.x0<d[0].rect.width/2,back.x0>d[1].rect.width/2)
                self.assertAlmostEqual(front.y0,back.y0,places=3)
    def test_overlay_numbers_watermark_stamp_unicode_logo(self):
        logo=self.root/"logo.png";img=Image.new("RGBA",(120,80),(0,0,0,0));ImageDraw.Draw(img).rectangle((15,15,100,65),fill=(0,150,60,220));img.save(logo)
        p=self.plan(rows=1,cols=1,pages="1-2",number="Pagina logica",number_start=7,number_prefix="N° ",watermark="BOZZA – qualità",watermark_angle=35,stamp="APPROVATO €")
        export(p,self.out,logo)
        with pdf.open(self.out) as d:
            txt=d[0].get_text()
            print("Overlay glyph extraction:",repr(txt))
            self.assertIn("BOZZA – qualità",txt);self.assertIn("APPROVATO €",txt);self.assertIn("N° 7",txt)
            self.assertTrue(d[0].get_images());self.assertIn("N° 8",d[1].get_text())
    def test_number_face_index_when_exporting_backs(self):
        o=PrintOptions(rows=1,cols=1,duplex="Lato corto",sides="Solo retri",pages="1-2",number="Facciata",number_prefix="Facciata ")
        export(build_plan([self.src],o),self.out)
        with pdf.open(self.out) as d:self.assertIn("Facciata 2",d[0].get_text())
    def test_preview_matches_rendered_export(self):
        o=PrintOptions(rows=2,cols=2,stamp="TEST",number="Pagina logica",marks=True)
        im,info=preview([self.src],o,0)
        self.assertEqual(info["slots"],(1,2,3,4))
        export(build_plan([self.src],o),self.out)
        with pdf.open(self.out) as d:
            import math
            w,h=sheet_size(o);scale=min(144/72,math.sqrt(2_000_000/(w*h))*.99)
            pix=d[0].get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False)
            self.assertEqual(im.size,(pix.width,pix.height));self.assertEqual(im.tobytes(),pix.samples)
    def test_rotated_crop_and_annotation(self):
        path=self.root/"ruotato.pdf"
        with pdf.open() as d:
            p=d.new_page(width=400,height=500);p.insert_text((50,75),"Visible rotation")
            a=p.add_freetext_annot(pdf.Rect(60,200,220,230),"Visible annotation");a.update()
            p.set_cropbox(pdf.Rect(10,20,390,480));p.set_rotation(90);d.save(path)
        o=PrintOptions(rows=1,cols=1,orientation="Orizzontale",auto_rotate=False)
        export(build_plan([path],o),self.out)
        with pdf.open(self.out) as d:
            txt=d[0].get_text();self.assertIn("Visible rotation",txt);self.assertIn("Visible annotation",txt);self.assertIsNone(d[0].first_annot)
    def test_source_with_cropbox_no_rotation(self):
        path=self.root/"crop.pdf"
        with pdf.open() as d:
            p=d.new_page(width=400,height=400);p.insert_text((80,100),"Inside");p.insert_text((10,20),"Outside")
            p.set_cropbox(pdf.Rect(50,50,350,350));d.save(path)
        export(build_plan([path],PrintOptions(rows=1,cols=1)),self.out)
        with pdf.open(self.out) as d:
            self.assertIn("Inside",d[0].get_text());self.assertNotIn("Outside",d[0].get_text())
    def test_blank_source(self):
        path=self.root/"blank.pdf"
        with pdf.open() as d:d.new_page(width=200,height=300);d.save(path)
        export(build_plan([path],PrintOptions(rows=1,cols=1)),self.out)
        with pdf.open(self.out) as d:self.assertEqual(len(d),1);self.assertEqual(d[0].get_text(),"")
    def test_cancel_no_output(self):
        flag=False
        def progress(n,total,msg):
            nonlocal flag
            if msg.startswith("Foglio"):flag=True
        with self.assertRaises(Cancelled):export(self.plan(),self.out,progress=progress,cancel=lambda:flag)
        self.assertFalse(self.out.exists());self.assertEqual(list(self.root.glob(".pdfpulito-print-*")),[])
    def test_existing_destination_and_symlink(self):
        self.out.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):export(self.plan(),self.out)
        self.assertEqual(self.out.read_bytes(),b"existing")
        self.out.unlink();self.out.symlink_to(self.src)
        with self.assertRaises(FileExistsError):export(self.plan(),self.out)
    def test_source_changed_during_export(self):
        path=self.root/"copied.pdf";path.write_bytes(self.src.read_bytes())
        plan=build_plan([path],PrintOptions())
        def progress(n,total,msg):
            if msg.startswith("Verifica finale"):
                with path.open("ab") as f:f.write(b"\n%changed\n")
        with self.assertRaises(RuntimeError):export(plan,self.out,progress=progress)
        self.assertFalse(self.out.exists())
    def test_large_page_repeated_preserve_pdf_objects(self):
        p=self.plan(mode="Ripetizione",rows=2,cols=3,copies=15,pages="1")
        r=export(p,self.out);self.assertEqual(r["output_faces"],3)
        with pdf.open(self.out) as d:
            self.assertEqual(sum(p.get_text().count("Logical page 1") for p in d),15)
    def test_profiles_and_validation(self):
        for o in PRESETS.values():o.validate()
        o=dataclasses.replace(PRESETS["8 biglietti fronte-retro"],stamp="TEST",watermark_opacity=.3)
        f=self.root/"profile.json";save_profile(f,o,"stampa");self.assertEqual(load_profile(f,PrintOptions,"stampa"),o)
        with self.assertRaises(FileExistsError):save_profile(f,o,"stampa")
        for invalid in (PrintOptions(rows=0),PrintOptions(copies=2),PrintOptions(mode="Fronte-retro abbinato"),PrintOptions(mode="Libretto"),PrintOptions(margin_mm=2,marks=True),PrintOptions(gap_mm=2,marks=True),PrintOptions(sizing="Formato personalizzato",item_width_mm=500),PrintOptions(watermark_opacity=float("nan")),PrintOptions(sides="Solo retri")):
            with self.assertRaises(ValueError):invalid.validate()
    def test_invalid_range(self):
        with self.assertRaises(ValueError):self.plan(pages="99")
    def test_cli(self):
        import subprocess,sys
        r=subprocess.run([sys.executable,"print_cli.py",str(self.src),"-o",str(self.out),"--preset","Libretto A4 → A5"],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)["output_faces"],6)
    def test_logo_invalid_type(self):
        f=self.root/"icon.gif";Image.new("RGB",(20,20)).save(f)
        with self.assertRaises(ValueError):read_logo(f)
