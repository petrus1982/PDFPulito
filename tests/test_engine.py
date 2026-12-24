import tempfile,unittest,dataclasses,hashlib,io,os
from unittest.mock import patch
from pathlib import Path
import pymupdf as pdf
from PIL import Image,ImageDraw
from engine import Settings,PagePlan,parse_ranges,process,preview,Cancelled,check_ocr,clean_image,fingerprint,ocr_pdf

def scan(text=True):
    im=Image.new("RGB",(620,880),(228,228,228))
    if text:
        d=ImageDraw.Draw(im)
        for i in range(10): d.text((70,100+i*45),"TEST PDF PULITO - esempio di testo",fill="black")
    buf=io.BytesIO(); im.save(buf,"PNG"); return buf.getvalue()

def fixture(path,n=5):
    with pdf.open() as d:
        p=d.new_page(width=400,height=560); p.insert_text((55,75),"Digital text - preserved")
        for i in range(n-1):
            p=d.new_page(width=400,height=560)
            p.insert_image(p.rect,stream=scan(i!=n-2))
        d.save(path)

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.dir=Path(self.tmp.name)
        self.src=self.dir/"input.pdf"; self.out=self.dir/"output.pdf"; fixture(self.src)
        self.s=Settings(dpi=150,blank=True,clean=100,sharpen=0)
    def tearDown(self): self.tmp.cleanup()
    def test_batch_and_text(self):
        original=hashlib.sha256(self.src.read_bytes()).digest()
        r=process(self.src,self.out,self.s,batch=2)
        self.assertEqual(r["output_pages"],4)
        self.assertEqual(r["removed"],1)
        self.assertEqual(r["preserved"],1)
        with pdf.open(self.out) as d:
            self.assertEqual(len(d),4); self.assertIn("Digital text",d[0].get_text())
            self.assertAlmostEqual(d[1].rect.width,400)
        self.assertEqual(original,hashlib.sha256(self.src.read_bytes()).digest())
    def test_cancel_resume(self):
        stop=False
        def cb(n,t,m):
            nonlocal stop
            if n==2: stop=True
        with self.assertRaises(Cancelled): process(self.src,self.out,self.s,cb,lambda:stop,batch=3)
        self.assertFalse(self.out.exists())
        with self.assertRaises(RuntimeError): process(self.src,self.out,dataclasses.replace(self.s,dpi=200))
        r=process(self.src,self.out,self.s,batch=3)
        self.assertEqual(r["output_pages"],4)
    def test_preview(self):
        before,after,note=preview(self.src,1,self.s)
        self.assertEqual(before.size,after.size)
        self.assertGreater(after.getpixel((20,20))[0],before.getpixel((20,20))[0])
        self.assertIn("digitale",preview(self.src,0,self.s)[2])
    def test_no_overwrite(self):
        with self.assertRaises(ValueError): process(self.src,self.src,self.s)
        self.out.write_bytes(b"existing")
        with self.assertRaises(FileExistsError): process(self.src,self.out,self.s)
        self.assertEqual(self.out.read_bytes(),b"existing")
    def test_crop_and_bw(self):
        s=Settings(dpi=150,mode="bw",crop=True,clean=100)
        process(self.src,self.out,s,batch=2)
        with pdf.open(self.out) as d:
            self.assertLess(d[1].rect.width,400)
    def test_ocr(self):
        s=Settings(dpi=200,ocr=True,language="eng",clean=100)
        with patch.dict(os.environ, {"PATH":"","TESSDATA_PREFIX":"/missing-models"}, clear=False):
            self.assertTrue(Path(check_ocr(s),"eng.traineddata").is_file())
            process(self.src,self.out,s,batch=2)
        with pdf.open(self.out) as d:
            self.assertIn("TEST",d[1].get_text().upper())
    def test_pixel_limit(self):
        s=Settings(dpi=600,max_pixels=1_000_000)
        r=process(self.src,self.out,s)
        self.assertGreater(r["reduced_dpi"],0)

    def test_selective_pages_and_manual_delete(self):
        plan=PagePlan("2","3")
        r=process(self.src,self.out,self.s,batch=1,plan=plan)
        self.assertEqual((r["output_pages"],r["manual_removed"],r["blank_removed"],r["unchanged"]),(4,1,0,3))
        with pdf.open(self.src) as src,pdf.open(self.out) as out:
            self.assertIn("Digital text",out[0].get_text())
            self.assertEqual(src[3].get_pixmap().samples,out[2].get_pixmap().samples)
            self.assertEqual(src[4].get_pixmap().samples,out[3].get_pixmap().samples)
            self.assertNotEqual(src[1].get_pixmap().samples,out[1].get_pixmap().samples)
        self.assertEqual(preview(self.src,2,self.s,plan)[2],"Pagina da eliminare manualmente")
        self.assertIn("non selezionata",preview(self.src,3,self.s,plan)[2])

    def test_range_validation(self):
        self.assertEqual(parse_ranges("1, 3-4,4",5),{0,2,3})
        self.assertIsNone(parse_ranges("tutte",5,all_allowed=True))
        self.assertEqual(parse_ranges("nessuna",5,all_allowed=True),set())
        for spec in ("0","6","2-1","1,,3","1-","1.5","-2"):
            with self.subTest(spec=spec),self.assertRaises(ValueError): parse_ranges(spec,5)
        with self.assertRaises(ValueError): process(self.src,self.out,self.s,plan=PagePlan("tutte","1-5"))
        self.assertFalse(self.out.exists())
        self.assertFalse((self.dir/".output.pdf.pdfpulito").exists())

    def test_only_delete_does_not_require_ocr(self):
        s=Settings(ocr=True,language="missing_test",blank=True)
        r=process(self.src,self.out,s,plan=PagePlan("nessuna","2"))
        self.assertEqual((r["manual_removed"],r["unchanged"],r["blank_removed"]),(1,4,0))

    def test_delete_overrides_clean(self):
        r=process(self.src,self.out,self.s,plan=PagePlan("2-5","2,3"))
        self.assertEqual((r["manual_removed"],r["blank_removed"],r["output_pages"]),(2,1,2))

    def test_resume_page_plan(self):
        plan=PagePlan("2,5","3")
        stopped=False
        def cb(n,t,m):
            nonlocal stopped
            if n==2: stopped=True
        with self.assertRaises(Cancelled):
            process(self.src,self.out,self.s,cb,lambda:stopped,batch=3,plan=plan)
        with self.assertRaises(RuntimeError):
            process(self.src,self.out,self.s,plan=PagePlan("tutte","3"))
        r=process(self.src,self.out,self.s,batch=2,plan=plan)
        self.assertEqual((r["output_pages"],r["manual_removed"],r["blank_removed"],r["unchanged"]),(3,1,1,2))

    def test_whitening_highlights(self):
        im=Image.new("RGB",(4,1))
        im.putdata([(235,235,235),(100,100,100),(240,170,75),(200,200,200)])
        s=Settings(clean=0,contrast=0,sharpen=0,whiten=100)
        result=clean_image(im.copy(),s)
        self.assertEqual(result.getpixel((0,0)),(255,255,255))
        self.assertEqual(result.getpixel((1,0)),(100,100,100))
        self.assertEqual(result.getpixel((2,0)),(240,170,75))
        self.assertGreater(result.getpixel((3,0))[0],200)

    def test_full_hash_detects_middle_change(self):
        file=self.dir/"hash.bin"
        file.write_bytes(b"a"*(4*1024*1024))
        stat=file.stat(); before=fingerprint(file)
        with file.open("r+b") as f: f.seek(2*1024*1024); f.write(b"b")
        os.utime(file,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        after=fingerprint(file)
        self.assertEqual(before["size"],after["size"])
        self.assertEqual(before["mtime_ns"],after["mtime_ns"])
        self.assertNotEqual(before["sha256"],after["sha256"])

    def test_source_change_blocks_output(self):
        stat=self.src.stat()
        def cb(n,t,m):
            if n==1: os.utime(self.src,ns=(stat.st_atime_ns,stat.st_mtime_ns+1000000))
        with self.assertRaisesRegex(RuntimeError,"sorgente è cambiato"):
            process(self.src,self.out,self.s,cb)
        self.assertFalse(self.out.exists())

    def test_native_ocr_italian_and_bilingual(self):
        im=Image.new("RGB",(1300,500),"white")
        draw=ImageDraw.Draw(im)
        draw.text((40,60),"BENVENUTO IN ITALIA",fill="black",font_size=56)
        draw.text((40,190),"DOCUMENTO DI PROVA",fill="black",font_size=56)
        draw.text((40,320),"HELLO WORLD",fill="black",font_size=56)
        with patch.dict(os.environ,{"PATH":"","TESSDATA_PREFIX":"/no-external-models"},clear=False):
            for lang in ("ita","eng","ita+eng"):
                with self.subTest(lang=lang):
                    s=Settings(ocr=True,language=lang)
                    data=ocr_pdf(im,200,s,check_ocr(s))
                    with pdf.open("pdf",data) as d:
                        text=d[0].get_text().upper()
                        self.assertIn("BENVENUTO",text)
                        self.assertIn("DOCUMENTO",text)
                        self.assertIn("HELLO",text)
                        self.assertAlmostEqual(d[0].rect.width,1300*72/200,delta=2)
                        self.assertAlmostEqual(d[0].rect.height,500*72/200,delta=2)

    def test_ocr_grayscale_bw_and_searchable_document(self):
        im=Image.new("L",(1100,270),255)
        ImageDraw.Draw(im).text((40,70),"DOCUMENTO ITALIANO",fill=0,font_size=55)
        for mode in ("gray","bw"):
            with self.subTest(mode=mode):
                s=Settings(ocr=True,language="ita",mode=mode)
                data=ocr_pdf(im.convert("1") if mode=="bw" else im,200,s,check_ocr(s))
                with pdf.open("pdf",data) as d:
                    self.assertIn("ITALIANO",d[0].get_text().upper())
                    self.assertGreater(len(d[0].search_for("ITALIANO")),0)

    def test_ocr_missing_model_blocks_output(self):
        with patch.dict(os.environ,{"TESSDATA_PREFIX":"/nonexistent"},clear=False):
            with self.assertRaisesRegex(RuntimeError,"Modelli OCR mancanti"):
                process(self.src,self.out,Settings(ocr=True,language="missing_test"))
        self.assertFalse(self.out.exists())

if __name__=="__main__": unittest.main()
