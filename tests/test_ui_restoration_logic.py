"""Headless callback tests for the exact desktop controls."""
import dataclasses, queue, tempfile, threading, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import pymupdf as pdf
from app import App,PagePlan,Settings

class Var:
    def __init__(self,value): self.value=value
    def get(self): return self.value
    def set(self,value): self.value=value

class CallbackTests(unittest.TestCase):
    def test_comparison_callbacks(self):
        a,b=Mock(),Mock()
        fake=SimpleNamespace(compare_mode=Var("Affiancate"),compare_original=True,
                             preview_wrappers=[a,b],compare_button=Mock(),draw_previews=Mock())
        fake.compare_mode.set("Alternata")
        App.set_compare_mode(fake)
        a.grid_remove.assert_called_once()
        b.grid_configure.assert_called_with(column=0,columnspan=2)
        self.assertFalse(fake.compare_original)
        App.swap_compare(fake)
        self.assertTrue(fake.compare_original)
        fake.compare_button.configure.assert_called_with(text="Mostra risultato")
        App.swap_compare(fake); self.assertFalse(fake.compare_original)
        fake.compare_mode.set("Affiancate"); App.set_compare_mode(fake)
        b.grid_configure.assert_called_with(column=1,columnspan=1)
        fake.compare_button.configure.assert_called_with(state="disabled",text="Mostra originale")
    def test_restoration_profile_does_not_destroy_geometry_choices(self):
        values=dataclasses.asdict(Settings(paper_size="A5",format_orientation="Orizzontale",margin_mm=10,auto_rotate=True))
        fake=SimpleNamespace(vars={k:Var(v) for k,v in values.items()},preset=Var("Restauro avanzato"),mode_label=Var("Colore"))
        App.apply_preset(fake)
        s=App.get_settings(fake)
        self.assertTrue(s.border_crop and s.spot_remove and s.deskew and s.auto_rotate)
        self.assertGreater(s.shadow,0)
        self.assertEqual((s.paper_size,s.format_orientation,s.margin_mm),("A5","Orizzontale",10))
        fake.preset.set("Scansione standard"); App.apply_preset(fake)
        s=App.get_settings(fake)
        self.assertFalse(s.border_crop or s.spot_remove or s.shadow)
        self.assertEqual(s.paper_size,"A5")
    def test_batch_runs_remaining_files_only_with_confirmation(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); files=[root/f"document{i}.pdf" for i in range(3)]
            for src in files:
                with pdf.open() as d:
                    d.new_page().insert_text((50,50),"Digital text - preserved")
                    d.save(src)
            existing=root/"document0_pulito.pdf";existing.write_bytes(b"existing file")
            fake=SimpleNamespace(get_settings=lambda:Settings(paper_size="A4"),files=files,
                  plans={p:PagePlan() for p in files},directory=Var(str(root)),busy=False,preview_busy=False,
                  stop=threading.Event(),set_busy=Mock(),percent=Var(0),progress_label=Var("0"),events=queue.Queue())
            class SynchronousThread:
                def __init__(self,target,daemon=False):self.target=target
                def start(self):self.target()
            with patch("app.messagebox.askyesno",return_value=False),patch("app.threading.Thread",SynchronousThread):
                App.start(fake)
                self.assertFalse((root/"document1_pulito.pdf").exists())
            with patch("app.messagebox.askyesno",return_value=True) as confirm,patch("app.threading.Thread",SynchronousThread):
                App.start(fake)
                confirm.assert_called_once()
            self.assertEqual(existing.read_bytes(),b"existing file")
            for i in (1,2):
                with pdf.open(root/f"document{i}_pulito.pdf") as d:
                    self.assertIn("Digital text",d[0].get_text())
                    self.assertAlmostEqual(d[0].rect.width,210*72/25.4,places=3)
            events=list(fake.events.queue); self.assertEqual(events[-1][0],"done")
            self.assertEqual(len(events[-1][1]),2);self.assertEqual(events[-1][2],[])
