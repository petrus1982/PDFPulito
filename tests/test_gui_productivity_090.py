import os,tempfile,time,unittest,tkinter as tk
from pathlib import Path
from unittest.mock import patch,Mock
import pymupdf as pdf
from app import App
from productivity_ui import DocumentStudio

class CallbackTests(unittest.TestCase):
    def test_application_wiring(self):
        dummy=Mock();dummy.busy=False;dummy.preview_busy=False;dummy.files=["one.pdf"]
        with patch("productivity_ui.DocumentStudio") as studio:
            App.open_document_studio(dummy)
            studio.assert_called_once_with(dummy,("one.pdf",))
            dummy.wait_window.assert_called_once_with(studio.return_value)
    def test_busy_blocked(self):
        dummy=Mock();dummy.busy=True
        with patch("productivity_ui.DocumentStudio") as studio:App.open_document_studio(dummy);studio.assert_not_called()

class GuiProductivity(unittest.TestCase):
    def test_real_document_studio(self):
        try:root=tk.Tk()
        except tk.TclError as e:self.skipTest("Display grafico non disponibile")
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"test.pdf";b=Path(td)/"new.pdf"
            with pdf.open() as d:
                for text in ("Fattura esempio","Seconda pagina"):d.new_page(width=240,height=180).insert_text((20,40),text)
                d.set_toc([[1,"Intro",1],[1,"Capitolo",2]]);d.save(a)
            errors=[]
            with patch("tkinter.messagebox.showerror",side_effect=lambda *a,**k:errors.append(str(a))),patch("tkinter.messagebox.showinfo"),patch("tkinter.messagebox.askyesno",return_value=True):
                s=DocumentStudio(root,(a,));self.assertEqual(len(s.tabs.tabs()),4)
                def wait():
                    limit=time.monotonic()+20
                    while s.busy and time.monotonic()<limit:root.update();time.sleep(.02)
                    self.assertFalse(s.busy);self.assertFalse(errors,errors)
                s.vars["query"].set("fattura");s.search();wait()
                self.assertEqual(s.search_result["matches"],1)
                s.search_tree.selection_set("0");root.update();self.assertIn("Fattura",s.search_detail.get("1.0","end"))
                s.tabs.select(1);root.update();s.audit();wait();self.assertEqual(s.inventory_result["rows"][0]["pages"],2)
                s.tabs.select(2);root.update();s.load_document();wait();self.assertIn("Capitolo",s.outline.get("1.0","end"))
                s.vars["meta_title"].set("Titolo prova")
                with patch("tkinter.filedialog.asksaveasfilename",return_value=str(b)):s.write_document();wait()
                with pdf.open(b) as d:self.assertEqual(d.metadata["title"],"Titolo prova")
                s.tabs.select(3);root.update()
                with patch("tkinter.filedialog.askdirectory",return_value=td):s.workflow();wait()
                self.assertEqual(len(s.batch_result["results"]),1)
                self.assertTrue((Path(td)/"test_elaborato.pdf").exists())
                s.destroy();root.update()
if __name__=="__main__":unittest.main()
