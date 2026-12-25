"""Development regression checks (synthetic files only)."""
import tempfile, hashlib, json, os, time, unittest, sys
from pathlib import Path
from unittest.mock import patch
import pymupdf as pdf
from engine import Settings, PagePlan, process, Cancelled
from app import thumbnail_pages,render_thumbnails,load_theme,save_theme,load_appearance,App
from studio_tools import PlanHistory,save_session,load_session,inspect_page,estimate_size,update_history,read_history,sample_indices
from i18n import initialize_language,tr
from productivity import search_documents
from update_check import check_release

def make_pdf(path):
    with pdf.open() as d:
        for i in range(4):
            p=d.new_page(width=200,height=300);p.insert_text((20,40),f'Documento prova {i+1}')
        d.save(path)

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.src=self.root/'test.pdf';make_pdf(self.src);self.digest=hashlib.sha256(self.src.read_bytes()).digest()
    def tearDown(self):
        self.assertEqual(self.digest,hashlib.sha256(self.src.read_bytes()).digest());self.temp.cleanup()
    def test_thumbnails(self):
        self.assertEqual(thumbnail_pages(100000,100000),(99997,99998,99999,100000))
        images=render_thumbnails(self.src,(1,3,4,999));self.assertEqual(list(images),[1,3,4]);self.assertTrue(all(x.width<=82 and x.height<=108 for x in images.values()))
    def test_undo_redo(self):
        h=PlanHistory();a=PagePlan();b=PagePlan(rotations='2:90');h.record(self.src,a,b);self.assertEqual(h.undo(),(self.src,a));self.assertEqual(h.redo(),(self.src,b));h.forget(self.src);self.assertIsNone(h.undo())
    def test_session_roundtrip_and_no_overwrite(self):
        session=self.root/'session.json';s=Settings(dpi=150);plan=PagePlan(clean='2',rotations='1:90');save_session(session,[self.src],{self.src.resolve():plan},s,'',2)
        files,plans,settings,directory,page=load_session(session);self.assertEqual(files,[self.src.resolve()]);self.assertEqual(plans[self.src.resolve()],plan);self.assertEqual(settings,s);self.assertEqual(page,2)
        original=session.read_bytes()
        with self.assertRaises(FileExistsError):save_session(session,[self.src],{},s,'')
        self.assertEqual(session.read_bytes(),original)
    def test_session_reject_bad_settings_and_changed_stamp(self):
        session=self.root/'session.json';save_session(session,[self.src],{},Settings(),'');d=json.loads(session.read_text());d['settings']['dpi']=True;session.write_text(json.dumps(d));self.assertRaises(ValueError,load_session,session)
        d['settings']['dpi']=150;d['files'][0]['stamp']['mtime_ns']-=1;session.write_text(json.dumps(d));self.assertRaises(ValueError,load_session,session)
    def test_quality_and_estimate(self):
        s=Settings(dpi=150);q=inspect_page(self.src,0,s);self.assertEqual(q['suggested'],{});self.assertEqual(q['label'],'Pagina digitale: testo conservato')
        result=estimate_size(self.src,s,PagePlan(delete='2'));self.assertEqual(result['samples'],3);self.assertEqual(result['total'],3);self.assertGreater(result['estimated_bytes'],0);self.assertEqual(len(sample_indices(100000)),5)
        with self.assertRaises(Cancelled):estimate_size(self.src,s,PagePlan(),lambda:True)
    def test_processing_preserves_text_and_input(self):
        dest=self.root/'out.pdf';r=process(self.src,dest,Settings(dpi=150),plan=PagePlan(clean='2',delete='3',rotations='1:90'),batch=2)
        self.assertEqual(r['output_pages'],3)
        with pdf.open(dest) as d:self.assertEqual(d[0].rotation,90);self.assertIn('Documento prova',d[0].get_text())
        r=search_documents([dest],'Documento prova');self.assertEqual(r['matching_pages'],3)
    def test_history_and_theme(self):
        h=self.root/'history.json';update_history(h,['ok'],[],False);self.assertEqual(read_history(h)[0]['successes'],['ok'])
        with patch.dict(os.environ,{'PDFPULITO_CONFIG_DIR':str(self.root)}):
            save_theme('dark',150);self.assertEqual(load_theme(),'dark');save_theme('auto');self.assertEqual(load_theme(),'auto');self.assertEqual(load_appearance()['scale'],150)
    def test_english(self):
        initialize_language('en');self.assertEqual(tr('Salva sessione…'),'Save session…');self.assertEqual(tr('Analizza qualità…'),'Assess quality…');self.assertEqual(tr('Scala interfaccia…'),'Interface scale…');initialize_language('it')
    def test_update_check_offline_mock(self):
        class R:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def geturl(self):return 'https://api.github.com/repos/petrus1982/PDFPulito/releases/latest'
            def read(self,n):return b'{"tag_name":"v1.3.0","draft":false,"prerelease":false}'
        self.assertTrue(check_release('PDFPulito','1.2.0-dev',lambda *a,**k:R())['newer'])

@unittest.skipUnless(sys.platform=='win32','Windows desktop required')
class StudioWindowsGUI(unittest.TestCase):
    def test_scaled_english_window(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'PDFPULITO_CONFIG_DIR':d}):
            save_theme('dark',150);initialize_language('en');app=App()
            try:
                app.update()
                self.assertEqual(app.ui_scale,150);self.assertEqual(app.appearance,'dark')
                self.assertTrue(app.file_drop.active);self.assertEqual(app.drop_hint.cget('text'),'Drop one or more PDFs here')
                self.assertTrue(app.bind('<F6>'));self.assertTrue(app.bind('<Control-Shift-O>'))
                self.assertTrue(app.start_button.winfo_ismapped())
            finally:app.destroy();initialize_language('it')
    def test_studio_window(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'PDFPULITO_CONFIG_DIR':d}):
            src=Path(d)/'test.pdf';make_pdf(src);initialize_language('it');app=App()
            try:
                app.update();app.add_paths([src]);deadline=time.monotonic()+12
                while time.monotonic()<deadline and (not app._thumb_refs or app._thumb_running):app.update();time.sleep(.03)
                self.assertTrue(app._thumb_refs);app.apply_appearance('dark');self.assertEqual(app.appearance,'dark');app.apply_appearance('light');self.assertEqual(app.appearance,'light')
                app.go_to_thumbnail(2);deadline=time.monotonic()+15
                while time.monotonic()<deadline and (app.preview_busy or app.preview_images is None):app.update();time.sleep(.03)
                self.assertEqual(app.page.get(),2);self.assertIsNotNone(app.preview_images)
            finally:app.destroy()
if __name__=='__main__':unittest.main()
