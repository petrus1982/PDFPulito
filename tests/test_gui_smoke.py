"""GUI smoke test: executed where a desktop/display is available."""
import tempfile,time,tkinter as tk,unittest
from pathlib import Path
import pymupdf as pdf
from app import App,PagePlan

class GuiSmoke(unittest.TestCase):
    def test_selective_preview(self):
        try: app=App()
        except tk.TclError as e:
            if "display" in str(e).lower(): self.skipTest("Display grafico non disponibile")
            raise
        try:
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"test.pdf"
                with pdf.open() as doc:
                    for text in ("Pagina uno","Pagina due"):
                        doc.new_page().insert_text((50,50),text)
                    doc.save(path)
                app.files.append(path); app.plans[path]=PagePlan("1","2")
                app.list.insert("end",path.name); app.list.selection_set(0)
                app.selection()
                self.assertIn("Elimina: 2",app.plan_label.get())
                app.page.set(2); app.start_preview()
                deadline=time.monotonic()+15
                while app.preview_busy and time.monotonic()<deadline:
                    app.update(); time.sleep(.02)
                self.assertFalse(app.preview_busy)
                self.assertIsNotNone(app.preview_images)
                self.assertIn("eliminare",app.preview_note.cget("text"))
        finally: app.destroy()

    def test_rotation_controls(self):
        try: app=App()
        except tk.TclError as e:
            if "display" in str(e).lower(): self.skipTest("Display grafico non disponibile")
            raise
        def wait_preview():
            deadline=time.monotonic()+15
            while app.preview_busy and time.monotonic()<deadline:
                app.update(); time.sleep(.02)
            self.assertFalse(app.preview_busy)
        try:
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"test_rotation.pdf"
                with pdf.open() as doc:
                    p=doc.new_page(width=400,height=560)
                    p.insert_text((55,75),"Questo documento è un esempio di testo.")
                    p.insert_text((55,105),"The text in this document is English.")
                    doc.save(path)
                app.files.append(path); app.plans[path]=PagePlan()
                app.list.insert("end",path.name); app.list.selection_set(0)
                app.selection()
                app.rotation_controls[2].invoke()
                wait_preview()
                self.assertEqual(app.plans[path].rotations,"1:90")
                self.assertIn("90°",app.rotation_label.get())
                self.assertEqual(app.preview_images[0].size,app.preview_images[1].size[::-1])
                app.rotation_controls[4].invoke()
                wait_preview()
                self.assertEqual(app.plans[path].rotations,"1:0")
                app.rotation_controls[5].invoke()
                wait_preview()
                self.assertEqual(app.plans[path].rotations,"")
        finally: app.destroy()

    def test_advanced_restoration_and_alternate_preview(self):
        try: app=App()
        except tk.TclError as e:
            if "display" in str(e).lower(): self.skipTest("Display grafico non disponibile")
            raise
        try:
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"test_format.pdf"
                with pdf.open() as doc:
                    p=doc.new_page(width=400,height=560)
                    p.insert_text((55,75),"Digital text - preserved")
                    doc.save(path)
                app.files.append(path); app.plans[path]=PagePlan()
                app.list.insert("end",path.name); app.list.selection_set(0); app.selection()
                app.preset.set("Restauro avanzato"); app.apply_preset()
                app.vars["paper_size"].set("A4")
                app.start_preview()
                deadline=time.monotonic()+15
                while app.preview_busy and time.monotonic()<deadline:
                    app.update();time.sleep(.02)
                self.assertFalse(app.preview_busy)
                self.assertIn("210.0×297.0 mm",app.preview_note.cget("text"))
                app.compare_mode.set("Alternata");app.set_compare_mode()
                app.compare_button.invoke()
                self.assertTrue(app.compare_original)
                self.assertIn("Originale",app.preview_headers[1].cget("text"))
                app.compare_button.invoke()
                self.assertFalse(app.compare_original)
                app.compare_mode.set("Affiancate"); app.set_compare_mode()
                self.assertEqual(str(app.compare_button.cget("state")),"disabled")
        finally: app.destroy()

    def test_page_organizer_thumbnails_and_reorder(self):
        from organizer_ui import Organizer
        try:app=App()
        except tk.TclError as e:
            if "display" in str(e).lower():self.skipTest("Display grafico non disponibile")
            raise
        organizer=None
        try:
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"test_organizer.pdf"
                with pdf.open() as d:
                    for text in ("One","Two","Three"):
                        d.new_page().insert_text((50,50),text)
                    d.save(path)
                organizer=Organizer(app,[path])
                deadline=time.monotonic()+15
                while (organizer.busy or len(organizer.photos)<3) and time.monotonic()<deadline:
                    app.update();time.sleep(.02)
                self.assertFalse(organizer.busy);self.assertEqual(len(organizer.photos),3)
                organizer.tree.selection_set("1")
                organizer.selection_changed()
                organizer.model.drop(0);organizer.refresh()
                self.assertEqual([r.index for r in organizer.model.pages],[1,0,2])
                organizer.undo();self.assertEqual([r.index for r in organizer.model.pages],[0,1,2])
        finally:
            if organizer and not organizer.closed:organizer.finish_close()
            app.destroy()

    def test_optimizer_preview_profile_and_drag(self):
        from optimize_ui import Optimizer
        from optimize import Options
        try:app=App()
        except tk.TclError as e:
            if "display" in str(e).lower():self.skipTest("Display grafico non disponibile")
            raise
        optimizer=None
        try:
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"test_optimize.pdf"
                with pdf.open() as d:
                    d.new_page(width=400,height=600).insert_text((100,100),"Text to keep")
                    d.save(path)
                optimizer=Optimizer(app,[path])
                optimizer.set_options(Options(crop="Automatico",paper="A4",orientation="Verticale"))
                optimizer.start_preview()
                deadline=time.monotonic()+15
                while optimizer.busy and time.monotonic()<deadline:
                    app.update();time.sleep(.02)
                self.assertFalse(optimizer.busy);self.assertIsNotNone(optimizer.images)
                self.assertIn("210.0×297.0 mm",optimizer.note.get())
                self.assertIsNotNone(optimizer.preview_box)
                optimizer.set_options(Options(crop="Manuale",left_mm=10))
                self.assertEqual(optimizer.options().left_mm,10)
        finally:
            if optimizer and not optimizer.closed:optimizer.finish_close()
            app.destroy()

    def test_print_studio_preview(self):
        from print_ui import PrintStudio
        from print_layout import PRESETS
        try:app=App()
        except tk.TclError as e:
            if "display" in str(e).lower():self.skipTest("Display grafico non disponibile")
            raise
        studio=None
        try:
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"print.pdf"
                with pdf.open() as d:
                    for i in range(4):d.new_page(width=200,height=300).insert_text((35,35),f"Page {i+1}")
                    d.save(path)
                studio=PrintStudio(app,[path]);studio.set_options(PRESETS["Libretto A4 → A5"])
                studio.start_preview()
                deadline=time.monotonic()+15
                while studio.busy and time.monotonic()<deadline:app.update();time.sleep(.02)
                self.assertFalse(studio.busy);self.assertIsNotNone(studio.image)
                self.assertEqual(studio.preview_info["slots"],(4,1))
                studio.step(1)
                deadline=time.monotonic()+15
                while studio.busy and time.monotonic()<deadline:app.update();time.sleep(.02)
                self.assertTrue(studio.preview_info["back"]);self.assertEqual(studio.preview_info["slots"],(2,3))
        finally:
            if studio and not studio.closed:studio.finish_close()
            app.destroy()
