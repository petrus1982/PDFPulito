"""OCR regression with a verified model directory and synthetic images."""
import dataclasses,io,os,tempfile,unittest,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import pymupdf as pdf
from engine import Settings,check_ocr,ocr_probe,searchable_ocr_pdf,process,BUNDLED_MODELS

def font():
    roots=[Path(__file__).parent/'assets/fonts/DejaVuSans.ttf',Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arial.ttf']
    for p in roots:
        if p.is_file():return ImageFont.truetype(str(p),54)
    return ImageFont.load_default(size=54)

def fixture(text):
    x=np.arange(1400,dtype=np.float32);gray=np.uint8(145+85*x/1399)
    im=Image.fromarray(np.tile(gray,(900,1))).convert('RGB')
    d=ImageDraw.Draw(im);f=font()
    for i in range(7):d.text((80,45+i*110),text,font=f,fill=(78,76,73))
    return im

class OCRDevTests(unittest.TestCase):
    def model(self,lang):
        s=Settings(ocr=True,language=lang)
        try:dir=Path(check_ocr(s))
        except RuntimeError as err:
            if os.environ.get('PDFPULITO_REQUIRE_OCR')=='1':raise
            self.skipTest(str(err))
        for l in lang.split('+'):
            with (dir/(l+'.traineddata')).open('rb') as f:self.assertEqual(hashlib.file_digest(f,'sha256').hexdigest(),BUNDLED_MODELS[l])
        return s,str(dir)
    def test_previous_profile_compatibility(self):
        from profiles import load_profile
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'profile.json';raw=dataclasses.asdict(Settings(ocr=True));raw.pop('ocr_enhance')
            p.write_text(json.dumps({'schema':1,'tipo':'pulizia','impostazioni':raw}),encoding='utf-8')
            s=load_profile(p,Settings,'pulizia');self.assertTrue(s.ocr);self.assertFalse(s.ocr_enhance)
    def test_probe_preserves_input(self):
        im=fixture('DOCUMENT TEST SAMPLE');original=im.tobytes();p=ocr_probe(im)
        self.assertEqual(p.size,im.size);self.assertEqual(p.mode,'L');self.assertEqual(im.tobytes(),original)
    def test_eng_searchable_and_lossless_visible(self):
        s,dir=self.model('eng');im=fixture('DOCUMENT TEST SAMPLE')
        for enhance in (False,True):
            b=searchable_ocr_pdf(im,300,dataclasses.replace(s,quality=100,ocr_enhance=enhance),dir)
            with pdf.open('pdf',b) as doc:
                page=doc[0]; recognized=page.get_text().upper()
                self.assertIn('SAMPLE',recognized)
                if enhance:
                    self.assertIn('DOCUMENT TEST SAMPLE',recognized);self.assertTrue(page.search_for('DOCUMENT'))
                self.assertEqual(page.get_pixmap(dpi=300,alpha=False).samples,im.tobytes())
        b=searchable_ocr_pdf(im,300,dataclasses.replace(s,quality=82),dir)
        with pdf.open('pdf',b) as doc:
            self.assertIn('DOCUMENT TEST SAMPLE',doc[0].get_text().upper())
            self.assertEqual(doc[0].get_images(full=True)[0][8],'DCTDecode')
    def test_italian_and_bilingual(self):
        for lang,text in [('ita','DOCUMENTO DI PROVA'),('ita+eng','DOCUMENTO DI PROVA DOCUMENT TEST')]:
            s,dir=self.model(lang);im=fixture(text)
            with pdf.open('pdf',searchable_ocr_pdf(im,300,s,dir)) as doc:
                self.assertIn('DOCUMENTO',doc[0].get_text().upper())
                if '+' in lang:self.assertIn('DOCUMENT TEST',doc[0].get_text().upper())
    def test_end_to_end_300dpi(self):
        s,dir=self.model('eng')
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'input.pdf';out=Path(d)/'out.pdf';im=fixture('DOCUMENT TEST SAMPLE');buf=io.BytesIO();im.save(buf,'PNG')
            with pdf.open() as p:
                for i in range(3):
                    page=p.new_page(width=336,height=216);page.insert_image(page.rect,stream=buf.getvalue())
                p.save(src)
            before=src.read_bytes();result=process(src,out,dataclasses.replace(s,dpi=300,quality=85,clean=0,contrast=0,sharpen=0,preserve_text=False),batch=1)
            self.assertEqual(result['output_pages'],3)
            with pdf.open(out) as p:self.assertTrue(all('DOCUMENT TEST SAMPLE' in page.get_text().upper() for page in p))
            self.assertEqual(src.read_bytes(),before)
