"""Headless tests for optimization UI callback wiring and saved profiles."""
import dataclasses,queue,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import pymupdf as pdf
from app import App,Settings
from optimize import Options,PRESETS
from optimize_ui import Optimizer

class Var:
    def __init__(self,value):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value

class CallbackTests(unittest.TestCase):
    def test_numeric_fields_and_comma(self):
        values={k:Var(str(v)) for k,v in dataclasses.asdict(Options(crop="Manuale",left_mm=2.5)).items()}
        values["left_mm"].set("2,5")
        fake=SimpleNamespace(vars=values)
        o=Optimizer.options(fake)
        self.assertEqual(o.left_mm,2.5)
        values["dpi"].set("abc")
        with self.assertRaises(ValueError):Optimizer.options(fake)
    def test_cleaning_profile_callbacks(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"pulizia.json"
            expected=Settings(ocr=True,language="ita+eng",mode="gray",shadow=81,auto_rotate=True,quality=95,paper_size="A4")
            fake=SimpleNamespace(vars={k:Var(v) for k,v in dataclasses.asdict(Settings()).items()},get_settings=lambda:expected,
              status=Var(""),preset=Var(""),mode_label=Var(""),busy=False,preview_busy=False,update_rotation_label=Mock())
            with patch("app.filedialog.asksaveasfilename",return_value=str(path)),patch("app.messagebox.showerror") as err:
                App.save_custom_profile(fake);err.assert_not_called()
            self.assertTrue(path.exists())
            with patch("app.filedialog.askopenfilename",return_value=str(path)),patch("app.messagebox.showerror") as err:
                App.load_custom_profile(fake);err.assert_not_called()
            self.assertEqual(App.get_settings(fake),expected)
            self.assertEqual(fake.mode_label.get(),"Scala di grigi")
            self.assertEqual(fake.preset.get(),"Personalizzato")
    def test_optimizer_profile_callbacks(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"ottimizzazione.json"
            expected=PRESETS["Scansioni da stampare"]
            fake=SimpleNamespace(options=lambda:expected,set_options=Mock(),status=Var(""),preset=Var(""))
            with patch("optimize_ui.filedialog.asksaveasfilename",return_value=str(path)),patch("optimize_ui.messagebox.showerror") as err:
                Optimizer.save_profile(fake);err.assert_not_called()
            with patch("optimize_ui.filedialog.askopenfilename",return_value=str(path)),patch("optimize_ui.messagebox.showerror") as err:
                Optimizer.load_profile(fake);err.assert_not_called()
            fake.set_options.assert_called_once_with(expected)
    def test_optimizer_start_confirmation_and_jobs(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);files=[root/"one.pdf",root/"two.pdf"]
            for src in files:
                with pdf.open() as d:d.new_page().insert_text((50,50),"Keep text");d.save(src)
            fake=SimpleNamespace(options=lambda:Options(paper="A4"),paths=files,directory=Var(str(root)),busy=False,
              log=Mock(),abort=threading.Event(),events=queue.Queue(),set_busy=Mock())
            fake.task=lambda kind,func,status:fake.events.put(("done",kind,func()))
            with patch("optimize_ui.messagebox.askyesno",return_value=False):
                Optimizer.start(fake)
            self.assertFalse((root/"one_ottimizzato.pdf").exists())
            with patch("optimize_ui.messagebox.askyesno",return_value=True),patch("optimize_ui.messagebox.showerror") as err:
                Optimizer.start(fake);err.assert_not_called()
            done=list(fake.events.queue)[-1]
            self.assertEqual(len(done[2]["results"]),2)
            for src in files:
                out=src.with_name(src.stem+"_ottimizzato.pdf")
                with pdf.open(out) as d:self.assertIn("Keep text",d[0].get_text())
