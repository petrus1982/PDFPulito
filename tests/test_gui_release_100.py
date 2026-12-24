import tempfile,time,tkinter as tk,unittest
from pathlib import Path
import pymupdf as pdf
from app import App
from release_ui import GuideDialog,DiagnosticDialog

class ReleaseGUI100(unittest.TestCase):
    def setUp(self):
        try:self.app=App()
        except tk.TclError as e:
            if "display" in str(e).lower():self.skipTest("Display grafico non disponibile")
            raise
        self.addCleanup(self.app.destroy)
    def test_guide_visible(self):
        dlg=GuideDialog(self.app)
        try:
            self.assertTrue(dlg.winfo_viewable())
            self.assertEqual(dlg.title(),"Guida PDFPulito")
        finally:dlg.destroy()
    def test_diagnostics_real_quick(self):
        dlg=DiagnosticDialog(self.app)
        try:
            dlg.full.set(False);dlg.start()
            deadline=time.monotonic()+30
            while dlg.busy and time.monotonic()<deadline:self.app.update();time.sleep(.02)
            self.assertFalse(dlg.busy)
            self.assertEqual(dlg.report["status"],"ok",dlg.report)
            self.assertEqual(len(dlg.tree.get_children()),5)
            self.assertEqual(str(dlg.save_button.cget("state")),"normal")
        finally:dlg.destroy()
    def test_bad_document_clears_previous_preview(self):
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"test.pdf";b=Path(td)/"bad.pdf"
            with pdf.open() as d:d.new_page().insert_text((20,30),"TEST");d.save(a)
            b.write_text("not pdf")
            self.app.add_paths([a,b])
            self.app.start_preview()
            deadline=time.monotonic()+15
            while self.app.preview_busy and time.monotonic()<deadline:self.app.update();time.sleep(.02)
            self.assertIsNotNone(self.app.preview_images)
            self.app.list.selection_clear(0,"end");self.app.list.selection_set(1);self.app.selection()
            self.assertEqual(self.app.page_count,0)
            self.assertIsNone(self.app.preview_images)
    def test_preview_controls_lock_and_restore(self):
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"test.pdf"
            with pdf.open() as d:d.new_page().insert_text((20,30),"TEST");d.save(a)
            self.app.add_paths([a]);self.app.start_preview()
            self.assertTrue(self.app.preview_busy)
            self.assertEqual(str(self.app.list.cget("state")),"disabled")
            self.assertEqual(str(self.app.start_button.cget("state")),"disabled")
            deadline=time.monotonic()+20
            while self.app.preview_busy and time.monotonic()<deadline:self.app.update();time.sleep(.02)
            self.assertFalse(self.app.preview_busy)
            self.assertEqual(str(self.app.list.cget("state")),"normal")

    def test_footer_stays_visible_at_minimum(self):
        self.app.geometry("980x670+5+5");self.app.update()
        for button in (self.app.start_button,self.app.stop_button):
            self.assertTrue(button.winfo_ismapped())
            self.assertGreaterEqual(button.winfo_height(),button.winfo_reqheight()-2)
            self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),self.app.winfo_rooty()+self.app.winfo_height())
