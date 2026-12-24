import dataclasses, hashlib, io, json, os, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import pymupdf as pdf
from engine import Settings,Cancelled
from optimize import (Options,PRESETS,discover,plan_batch,preview,optimize,run_batch,dimensions,crop_rect,apply_crop)
from profiles import load_profile,save_profile
from optimize_ui import margins_from_selection
from restoration import MM_TO_PT

def sha(path):return hashlib.sha256(path.read_bytes()).digest()

class OptimizeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.src=self.root/"input.pdf";self.out=self.root/"output.pdf"
        with pdf.open() as d:
            for i,(w,h) in enumerate(((400,600),(600,400),(400,600))):
                p=d.new_page(width=w,height=h)
                p.insert_text((100,130),f"Searchable digital text page {i+1}",fontsize=12)
                p.draw_rect(pdf.Rect(100,160,250,230),color=(0,0,0),fill=(.8,.1,.2))
            d.set_toc([[1,"Page one",1],[1,"Page two",2]])
            d.set_metadata({"title":"Sample"})
            d.save(self.src)
        self.original=sha(self.src)
    def tearDown(self):
        self.assertEqual(sha(self.src),self.original)
        self.temp.cleanup()
    def test_lossless_text_vector_and_toc(self):
        report=optimize(self.src,self.out,Options())
        self.assertEqual(report["pages"],3)
        self.assertLessEqual(report["output_bytes"],report["input_bytes"])
        with pdf.open(self.src) as a,pdf.open(self.out) as b:
            self.assertEqual(a.get_toc(),b.get_toc())
            self.assertEqual(b.metadata["title"],"Sample")
            for x,y in zip(a,b):
                self.assertEqual(x.get_text(),y.get_text())
                self.assertEqual(x.get_pixmap().samples,y.get_pixmap().samples)
                self.assertEqual(len(x.get_drawings()),len(y.get_drawings()))
    def test_fallback_independent_file(self):
        # Mock compression to produce a bigger valid PDF, so fallback is deterministic.
        from unittest.mock import patch
        import optimize as mod
        real_save=mod._save
        def bigger(doc,target,compress):
            real_save(doc,target,compress)
            with target.open("ab") as f:f.write(b" "*(self.src.stat().st_size+1))
        with patch.object(mod,"_save",bigger):
            optimize(self.src,self.out,Options())
        self.assertEqual(self.out.read_bytes(),self.src.read_bytes())
        self.assertFalse(os.path.samefile(self.out,self.src))
        self.out.write_bytes(b"edited")
        self.assertEqual(sha(self.src),self.original)
    def test_auto_crop_preserves_content(self):
        o=Options(crop="Automatico",compression="Nessuna",padding_mm=5)
        report=optimize(self.src,self.out,o)
        self.assertEqual(report["cropped"],3)
        with pdf.open(self.out) as d:
            self.assertLess(d[0].rect.width,400)
            self.assertLess(d[0].rect.height,600)
            self.assertIn("Searchable digital text page 1",d[0].get_text())
            self.assertEqual(d.get_toc()[0][1],"Page one")
    def test_white_page_unchanged(self):
        with pdf.open() as doc:
            p=doc.new_page(width=250,height=350)
            self.assertEqual(crop_rect(p,Options(crop="Automatico")),p.rect)
    def test_pale_text_included(self):
        with pdf.open() as doc:
            p=doc.new_page(width=400,height=600)
            p.insert_text((20,30),"Pale text",color=(.99,.99,.99))
            p.draw_rect(pdf.Rect(150,160,220,230),fill=(0,0,0))
            r=crop_rect(p,Options(crop="Automatico",padding_mm=0))
            self.assertLessEqual(r.x0,20)
            self.assertLess(r.y0,30)
    def test_manual_margins_rotated_cropbox(self):
        for rotation in (0,90,180,270):
            with pdf.open() as doc:
                p=doc.new_page(width=400,height=600)
                p.set_cropbox(pdf.Rect(15,25,350,550));p.set_rotation(rotation)
                w,h=p.rect.width,p.rect.height
                o=Options(crop="Manuale",left_mm=10,top_mm=5,right_mm=3,bottom_mm=2)
                self.assertTrue(apply_crop(p,crop_rect(p,o)))
                self.assertAlmostEqual(p.rect.width,w-13*MM_TO_PT,places=3)
                self.assertAlmostEqual(p.rect.height,h-7*MM_TO_PT,places=3)
                self.assertEqual(p.rotation,rotation)
    def test_manual_selected_pages(self):
        o=Options(crop="Manuale",left_mm=10,right_mm=12,top_mm=10,bottom_mm=10,pages="2")
        report=optimize(self.src,self.out,o)
        self.assertEqual(report["cropped"],1)
        with pdf.open(self.out) as d:
            self.assertAlmostEqual(d[1].rect.width,600-22*MM_TO_PT,places=3)
            self.assertEqual(d[0].rect.width,400)
            self.assertEqual(d[2].rect.height,600)
    def test_invalid_manual_crop_preserves_source_and_no_output(self):
        with self.assertRaises(ValueError):optimize(self.src,self.out,Options(crop="Manuale",left_mm=150))
        self.assertFalse(self.out.exists());self.assertEqual(list(self.root.glob(".pdfpulito-opt-*")),[])
    def test_custom_format_proportional_text(self):
        o=Options(compression="Nessuna",paper="Personalizzato",width_mm=150,height_mm=220,orientation="Verticale",margin_mm=10)
        report=optimize(self.src,self.out,o)
        self.assertEqual(report["formatted"],3)
        with pdf.open(self.out) as d:
            for i,p in enumerate(d):
                self.assertAlmostEqual(p.rect.width,150*MM_TO_PT,places=3)
                self.assertAlmostEqual(p.rect.height,220*MM_TO_PT,places=3)
                self.assertIn(f"Searchable digital text page {i+1}",p.get_text())
                self.assertEqual(len(p.get_images()),0)
    def test_standard_landscape_and_selected(self):
        o=Options(paper="A3",orientation="Orizzontale",pages="1,3",margin_mm=5)
        report=optimize(self.src,self.out,o)
        self.assertEqual(report["formatted"],2)
        with pdf.open(self.out) as d:
            self.assertAlmostEqual(d[0].rect.width,420*MM_TO_PT,places=3)
            self.assertAlmostEqual(d[2].rect.height,297*MM_TO_PT,places=3)
            self.assertEqual(d[1].rect.width,600)
    def test_crop_and_format(self):
        o=Options(crop="Automatico",paper="A4",orientation="Auto")
        report=optimize(self.src,self.out,o)
        self.assertEqual((report["cropped"],report["formatted"]),(3,3))
        with pdf.open(self.out) as d:
            self.assertTrue(all("Searchable" in p.get_text() for p in d))
    def test_rotated_format_with_crop(self):
        path=self.root/"rotated.pdf"
        with pdf.open(self.src) as d:
            d[0].set_rotation(90);d.save(path)
        o=Options(crop="Manuale",left_mm=5,paper="A4",orientation="Auto",compression="Nessuna")
        optimize(path,self.out,o)
        with pdf.open(self.out) as d:
            self.assertGreater(d[0].rect.width,d[0].rect.height)
            self.assertIn("Searchable",d[0].get_text())
    def test_format_annot_visible(self):
        path=self.root/"annot.pdf"
        with pdf.open(self.src) as d:
            a=d[0].add_freetext_annot(pdf.Rect(30,300,200,330),"Comment",fontsize=12)
            a.update();d.save(path)
        optimize(path,self.out,Options(paper="A4",compression="Nessuna"))
        with pdf.open(self.out) as d:
            self.assertIn("Comment",d[0].get_text())
            self.assertIsNone(d[0].first_annot)
    def test_jpeg_quality_and_text(self):
        path=self.root/"scan.pdf";hi=self.root/"hi.pdf";lo=self.root/"lo.pdf"
        rng=np.random.default_rng(42);a=rng.integers(0,255,(1000,1000,3),dtype=np.uint8)
        im=Image.fromarray(a);buf=io.BytesIO();im.save(buf,"PNG")
        with pdf.open() as d:
            p=d.new_page(width=360,height=360);p.insert_image(p.rect,stream=buf.getvalue())
            p.insert_text((20,25),"OCR searchable label")
            d.save(path)
        optimize(path,hi,Options(compression="Immagini JPEG",dpi=200,quality=95))
        optimize(path,lo,Options(compression="Immagini JPEG",dpi=100,quality=40))
        self.assertLess(lo.stat().st_size,hi.stat().st_size)
        self.assertLess(hi.stat().st_size,path.stat().st_size)
        for f in (hi,lo):
            with pdf.open(f) as d:
                self.assertIn("OCR searchable label",d[0].get_text())
                self.assertEqual(d[0].rect.width,360)
    def test_transparent_image(self):
        path=self.root/"transparent.pdf"
        im=Image.new("RGBA",(400,400),(0,0,0,0));ImageDraw.Draw(im).rectangle((50,50,350,350),fill=(200,10,20,128))
        buf=io.BytesIO();im.save(buf,"PNG")
        with pdf.open() as d:
            p=d.new_page(width=200,height=200);p.insert_image(p.rect,stream=buf.getvalue());d.save(path)
        optimize(path,self.out,Options(compression="Immagini JPEG",dpi=100,quality=80))
        with pdf.open(self.out) as d:
            pix=d[0].get_pixmap();self.assertEqual(pix.pixel(5,5),(255,255,255))
            self.assertLess(pix.pixel(100,100)[1],200)
    def test_preview_dimensions_and_drag(self):
        o=Options(crop="Manuale",left_mm=10,top_mm=5,paper="A4")
        a,b,phys,note=preview(self.src,0,o)
        self.assertIn("210.0×297.0 mm",note)
        self.assertAlmostEqual(b.width/b.height,210/297,places=2)
        self.assertAlmostEqual(phys[0],400/MM_TO_PT)
        self.assertEqual(margins_from_selection(20,40,180,260,(0,0,200,300),(200,300)),(20.0,40.0,20.0,40.0))
    def test_preview_unselected(self):
        a,b,phys,note=preview(self.src,0,Options(crop="Automatico",paper="A4",pages="2"))
        self.assertEqual(a.size,b.size);self.assertIn("non selezionata",note)
    def test_dimensions_fit(self):
        w,h,r=dimensions(100,200,Options(paper="A4",margin_mm=10,orientation="Verticale"))
        self.assertAlmostEqual(r.width/r.height,.5)
        self.assertGreaterEqual(r.y0,10*MM_TO_PT-1e-6)
        self.assertAlmostEqual(r.x0,w-r.x1)
    def test_signed_and_encrypted(self):
        protected=self.root/"locked.pdf"
        with pdf.open(self.src) as d:d.save(protected,encryption=pdf.PDF_ENCRYPT_AES_256,owner_pw="abc",user_pw="pw")
        with self.assertRaises(ValueError):optimize(protected,self.out,Options())
        signed=self.root/"signed.pdf"
        with pdf.open(self.src) as d:
            widget=pdf.Widget();widget.field_name="Firma";widget.field_type=pdf.PDF_WIDGET_TYPE_SIGNATURE;widget.rect=pdf.Rect(20,20,120,80)
            d[0].add_widget(widget);d.save(signed)
        with self.assertRaises(ValueError):optimize(signed,self.out,Options())
        self.assertFalse(self.out.exists())
    def test_crop_only_nonzero_media_origin(self):
        with pdf.open() as doc:
            p=doc.new_page(width=400,height=600)
            p.set_mediabox(pdf.Rect(20,30,420,630));p.set_rotation(90)
            o=Options(crop="Manuale",left_mm=10,top_mm=5,right_mm=3,bottom_mm=2)
            w,h=p.rect.width,p.rect.height
            apply_crop(p,crop_rect(p,o))
            self.assertAlmostEqual(p.rect.width,w-13*MM_TO_PT,places=3)
            self.assertAlmostEqual(p.rect.height,h-7*MM_TO_PT,places=3)
    def test_many_pages_format(self):
        path=self.root/"many.pdf"
        with pdf.open() as d:
            for i in range(19):d.new_page(width=400,height=600).insert_text((50,50),f"Logical page {i}")
            d.save(path)
        r=optimize(path,self.out,Options(paper="A5",pages="3-17"))
        self.assertEqual(r["formatted"],15)
        with pdf.open(self.out) as d:
            self.assertEqual(len(d),19)
            for i,p in enumerate(d):self.assertIn(f"Logical page {i}",p.get_text())
    def test_preview_before_drag_noop(self):
        a,b,_,_=preview(self.src,0,Options(compression="Nessuna",crop="Manuale"))
        self.assertEqual(a.size,b.size)
    def test_cli_batch(self):
        import subprocess,sys
        dest=self.root/"dest";dest.mkdir()
        result=subprocess.run([sys.executable,"optimize_cli.py",str(self.src),"-o",str(dest),"--preset","Compressione conservativa"],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(json.loads(result.stdout)["results"]),1)
    def test_existing_destination(self):
        self.out.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):optimize(self.src,self.out,Options())
        self.assertEqual(self.out.read_bytes(),b"existing")
    def test_cancel_during_geometry(self):
        flag=False
        def progress(n,total,msg):
            nonlocal flag
            if msg=="Analisi e ritaglio":flag=True
        with self.assertRaises(Cancelled):optimize(self.src,self.out,Options(crop="Automatico"),progress,lambda:flag)
        self.assertFalse(self.out.exists());self.assertEqual(list(self.root.glob(".pdfpulito-opt-*")),[])
    def test_source_change(self):
        other=self.root/"other.pdf";other.write_bytes(self.src.read_bytes())
        def progress(n,total,msg):
            if msg.startswith("Verifica finale"):
                with other.open("ab") as f:f.write(b"\n%changed\n")
        with self.assertRaises(RuntimeError):optimize(other,self.out,Options(),progress)
        self.assertFalse(self.out.exists())
    def test_folder_and_batch_collisions(self):
        sub=self.root/"sub";sub.mkdir();same=sub/self.src.name;same.write_bytes(self.src.read_bytes())
        bad=self.root/"bad.PDF";bad.write_bytes(b"not pdf")
        (self.root/".cache").mkdir();(self.root/".cache"/"hidden.pdf").write_bytes(b"hidden")
        (self.root/"skip.txt").write_text("not pdf")
        (self.root/"copy.pdf").symlink_to(self.src)
        self.assertEqual(set(discover(self.root)),{self.src,bad})
        self.assertEqual(set(discover(self.root,True)),{self.src,same,bad})
        dest=self.root/"dest";dest.mkdir();(dest/"input_ottimizzato.pdf").write_text("existing")
        jobs=plan_batch([self.src,bad,same,self.src],dest)
        self.assertEqual(len(jobs),3);self.assertEqual(jobs[0][1].name,"input_ottimizzato_2.pdf")
        r=run_batch(jobs,Options())
        self.assertEqual(len(r["results"]),2);self.assertEqual(len(r["errors"]),1)
        self.assertEqual((dest/"input_ottimizzato.pdf").read_text(),"existing")
        self.assertEqual(len(list(dest.glob("*.pdf"))),3)
    def test_batch_cancellation_keeps_completed(self):
        other=self.root/"other.pdf";other.write_bytes(self.src.read_bytes());jobs=plan_batch([self.src,other],self.root)
        flag=False
        def result(kind,report):
            nonlocal flag
            flag=True
        r=run_batch(jobs,Options(),cancel=lambda:flag,on_result=result)
        self.assertTrue(r["cancelled"]);self.assertEqual(len(r["results"]),1)
        self.assertTrue(jobs[0][1].exists());self.assertFalse(jobs[1][1].exists())
    def test_profiles(self):
        path=self.root/"profile.json";o=Options(crop="Manuale",left_mm=10.5,paper="Personalizzato",width_mm=190.0)
        save_profile(path,o,"ottimizzazione")
        self.assertEqual(load_profile(path,Options,"ottimizzazione"),o)
        with self.assertRaises(FileExistsError):save_profile(path,o,"ottimizzazione")
        with self.assertRaises(ValueError):load_profile(path,Settings,"pulizia")
        clean=self.root/"clean.json";s=Settings(ocr=True,auto_rotate=True,quality=98)
        save_profile(clean,s,"pulizia");self.assertEqual(load_profile(clean,Settings,"pulizia"),s)
    def test_profile_validation(self):
        path=self.root/"profile.json"
        data={"schema":1,"tipo":"ottimizzazione","impostazioni":dataclasses.asdict(Options())}
        for key,value in (("quality","90"),("dpi",True),("width_mm",float("nan")),("paper","A7"),("pages",False)):
            values=dict(data["impostazioni"],**{key:value})
            path.write_text(json.dumps(dict(data,impostazioni=values)))
            with self.assertRaises(ValueError):load_profile(path,Options,"ottimizzazione")
        path.write_text(json.dumps(dict(data,impostazioni={"quality":85})))
        with self.assertRaises(ValueError):load_profile(path,Options,"ottimizzazione")
    def test_option_validation(self):
        for o in (Options(compression="Nessuna"),Options(quality=99),Options(dpi=601),Options(crop="Manuale"),Options(paper="A6",margin_mm=100),Options(width_mm=float("inf"))):
            with self.assertRaises(ValueError):o.validate()
        for o in PRESETS.values():o.validate()
    def test_range_validation(self):
        with self.assertRaises(ValueError):optimize(self.src,self.out,Options(paper="A4",pages="99"))
        self.assertFalse(self.out.exists())
    def test_symlink_output(self):
        self.out.symlink_to(self.src)
        with self.assertRaises(FileExistsError):optimize(self.src,self.out,Options())

if __name__=="__main__":unittest.main()
