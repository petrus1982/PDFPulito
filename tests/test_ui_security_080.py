"""Callbacks independent of Windows and a real Tk smoke where display exists."""
import unittest,tempfile,time,tkinter as tk
from pathlib import Path
from unittest.mock import patch,Mock
import pymupdf as pdf
from app import App
from security_ui import SecurityStudio
from archive_security import Redaction

class SecurityCallbacks(unittest.TestCase):
    def test_application_wiring(self):
        dummy=Mock();dummy.busy=False;dummy.preview_busy=False;dummy.files=["one.pdf"]
        with patch("security_ui.SecurityStudio") as studio:
            App.open_security_studio(dummy)
            studio.assert_called_once_with(dummy,("one.pdf",))
            dummy.wait_window.assert_called_once_with(studio.return_value)
    def test_busy_blocked(self):
        dummy=Mock();dummy.busy=True
        with patch("security_ui.SecurityStudio") as studio:
            App.open_security_studio(dummy);studio.assert_not_called()
    def test_manual_tools(self):
        dummy=Mock();dummy.regions=[Redaction(0,.1,.1,.4,.4),Redaction(1,.2,.2,.3,.3)]
        dummy.red_index=0
        SecurityStudio.clear_page(dummy);self.assertEqual(len(dummy.regions),1);self.assertEqual(dummy.regions[0].page,1)
        SecurityStudio.undo_redact(dummy);self.assertFalse(dummy.regions)

class GuiSecurity(unittest.TestCase):
    def test_tabs_and_workers(self):
        try:root=tk.Tk()
        except tk.TclError as e:self.skipTest("Display grafico non disponibile")
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"test.pdf";b=Path(td)/"second.pdf"
            for path,text in ((a,"Secret"),(b,"Changed")):
                with pdf.open() as d:d.new_page(width=240,height=180).insert_text((20,40),text);d.save(path)
            s=SecurityStudio(root,(a,b))
            self.addCleanup(lambda: s.destroy() if s.winfo_exists() else None)
            self.assertEqual(len(s.tabs.tabs()),5)
            def wait():
                limit=time.monotonic()+15
                while s.busy and time.monotonic()<limit:root.update();time.sleep(.02)
                self.assertFalse(s.busy)
            s.tabs.select(2);root.update();s.load_redact();wait()
            self.assertEqual(s.red_src.pages,1);self.assertIsNotNone(s.red_image)
            s.vars["r_search"].set("Secret");s.find_redact();wait()
            self.assertEqual(len(s.regions),1)
            s.clear_rects();self.assertEqual(len(s.regions),0)
            s.tabs.select(3);root.update();s.compare();wait()
            self.assertEqual(s.compare_result["different_pages"],1)
            s.tree.selection_set("1");s.preview_compare();wait()
            self.assertEqual(len(s.compare_photos),3)
            s.tabs.select(4);root.update();self.assertTrue(s.winfo_exists());s.destroy()
if __name__=="__main__":unittest.main()
