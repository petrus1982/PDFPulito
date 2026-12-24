"""Headless callback integration tests for the professional-print UI."""
import dataclasses,queue,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import pymupdf as pdf
from app import App
from print_layout import PrintOptions,PRESETS
from print_ui import PrintStudio,read_options

class Var:
    def __init__(self,value):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value

def variables(o):
    return {k:Var(v if type(v) is bool else str(v)) for k,v in dataclasses.asdict(o).items()}

class CallbackTests(unittest.TestCase):
    def test_numeric_fields(self):
        values=variables(PrintOptions(binding_mm=2.5,marks=True));values["binding_mm"].set("2,5")
        o=read_options(values);self.assertEqual(o.binding_mm,2.5);self.assertTrue(o.marks)
        values["rows"].set("abc")
        with self.assertRaises(ValueError):read_options(values)
    def test_mode_booklet(self):
        fake=SimpleNamespace(vars=variables(PrintOptions()))
        fake.vars["mode"].set("Libretto")
        PrintStudio.mode_changed(fake)
        # Tk StringVar converts numerics into strings; mimic this.
        for key in ("rows","cols","copies"):fake.vars[key].set(str(fake.vars[key].get()))
        o=read_options(fake.vars)
        self.assertEqual((o.rows,o.cols,o.orientation,o.duplex),(1,2,"Orizzontale","Lato corto"))
    def test_profile_save_load_callbacks(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"stampa.json";o=PRESETS["8 biglietti fronte-retro"]
            fake=SimpleNamespace(options=lambda:o,set_options=Mock(),status=Var(""),preset=Var(""),face=Var("1"))
            with patch("print_ui.filedialog.asksaveasfilename",return_value=str(path)),patch("print_ui.messagebox.showerror") as err:
                PrintStudio.save_profile(fake);err.assert_not_called()
            with patch("print_ui.filedialog.askopenfilename",return_value=str(path)),patch("print_ui.messagebox.showerror") as err:
                PrintStudio.load_profile(fake);err.assert_not_called()
            fake.set_options.assert_called_once_with(o)
    def test_start_export_confirmation_and_actual_pdf(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=root/"one.pdf";out=root/"out.pdf"
            with pdf.open() as d:
                for i in range(4):d.new_page(width=200,height=300).insert_text((50,50),f"Logical {i}")
                d.save(p)
            fake=SimpleNamespace(options=lambda:PrintOptions(rows=2,cols=2),paths=[p],logo=Var(""),busy=False,abort=threading.Event(),events=queue.Queue())
            fake.task=lambda kind,func,status:fake.events.put(("done",kind,func()))
            with patch("print_ui.filedialog.asksaveasfilename",return_value=str(out)),patch("print_ui.messagebox.askyesno",return_value=False):
                PrintStudio.start_export(fake)
            self.assertFalse(out.exists())
            with patch("print_ui.filedialog.asksaveasfilename",return_value=str(out)),patch("print_ui.messagebox.askyesno",return_value=True),patch("print_ui.messagebox.showerror") as err:
                PrintStudio.start_export(fake);err.assert_not_called()
            self.assertTrue(out.exists())
            self.assertEqual(list(fake.events.queue)[-1][2]["output_faces"],1)
            with pdf.open(out) as d:self.assertIn("Logical 3",d[0].get_text())
    def test_document_move(self):
        fake=SimpleNamespace(paths=["a","b","c"],list=Mock(),refresh_paths=Mock())
        fake.list.curselection.return_value=(1,);PrintStudio.move(fake,-1)
        self.assertEqual(fake.paths,["b","a","c"]);fake.refresh_paths.assert_called_once_with(0)
    def test_main_open_studio(self):
        fake=SimpleNamespace(busy=False,preview_busy=False,files=["a.pdf"],wait_window=Mock())
        with patch("print_ui.PrintStudio") as studio:
            App.open_print_studio(fake);studio.assert_called_once_with(fake,("a.pdf",));fake.wait_window.assert_called_once()
