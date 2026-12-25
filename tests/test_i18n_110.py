import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import tkinter as tk

import i18n
from i18n import (tr, initialize_language, load_preference, save_preference,
                  resolve_language, normalize_range, range_display, diagnostic_report)
from ui_i18n import _MappedMixin, Combobox, RangeEntry
from engine import Settings, PagePlan
from optimize import Options, PRESETS
from print_layout import PrintOptions
from profiles import save_profile, load_profile
from diagnostics import run_diagnostics

class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env=patch.dict(os.environ, {"PDFPULITO_CONFIG_DIR": self.temp.name,
                                        "PDFPULITO_LANGUAGE": "auto"})
        self.env.start();self.addCleanup(self.env.stop)
        self.addCleanup(i18n.initialize_language,"it")

    def test_preference_and_atomic_save(self):
        self.assertEqual(load_preference(),"auto")
        save_preference("en");self.assertEqual(load_preference(),"en")
        self.assertEqual(resolve_language("en"),"en")
        save_preference("it");self.assertEqual(load_preference(),"it")
        self.assertEqual(list(Path(self.temp.name).glob(".preferences-*")),[])
        with self.assertRaises(ValueError):save_preference("fr")

    def test_invalid_config_falls_back(self):
        i18n.preference_path().write_text("{broken",encoding="utf-8")
        self.assertEqual(load_preference(),"auto")
        i18n.preference_path().write_text('{"language":"fr"}',encoding="utf-8")
        self.assertEqual(load_preference(),"auto")

    def test_auto_os_language(self):
        with patch("i18n.system_language",return_value="it"):
            self.assertEqual(resolve_language("auto"),"it")
        with patch("i18n.system_language",return_value="en"):
            self.assertEqual(resolve_language("auto"),"en")

    def test_language_independent_of_ocr(self):
        initialize_language("en")
        self.assertEqual(Settings().language,"ita")
        self.assertEqual(tr("Lingua OCR"),"OCR language")
        initialize_language("it")
        self.assertEqual(tr("Lingua OCR"),"Lingua OCR")

    def test_exact_and_dynamic_strings(self):
        initialize_language("en")
        self.assertEqual(tr("Aggiungi PDF"),"Add PDF")
        self.assertEqual(tr("Pagine da pulire (tutte, nessuna, oppure 1,3-5):"),
                         "Pages to clean (all, none, or 1,3-5):")
        self.assertEqual(tr("Pagina 2 · Automatica"),"Page 2 · Automatic")
        self.assertEqual(tr("Pagina 2 · Manuale 90° in senso orario rispetto all’originale"),
                         "Page 2 · Manual 90° clockwise from the original")
        self.assertEqual(tr("Anteprima a 120 dpi · Rotazione automatica: 90°"),"Preview at 120 dpi · Automatic rotation: 90°")
        self.assertEqual(tr("3 file in coda · Selezionato: 10 pagine · 10.1 MB"),
                         "3 queued files · Selected: 10 pages · 10.1 MB")
        self.assertEqual(tr("Non è possibile eliminare tutte le pagine."),"You cannot delete every page.")
        self.assertEqual(tr("Sorgente cambiato: /tmp/Documento italiano.pdf"),
                         "Source changed: /tmp/Documento italiano.pdf")
        self.assertEqual(tr("1/2 · Motore PDF e pulizia"),"1/2 · PDF engine and cleaning")
        self.assertEqual(tr("4/5 documenti completati; 1 errori · interrotto"),"4/5 documents completed; 1 errors · stopped")

    def test_catalog_placeholder_integrity(self):
        for it,en in i18n.CATALOG.items():
            self.assertEqual(it.count("{}"),en.count("{}"),it)
            if "{}" in it:
                en.format(*[str(n) for n in range(it.count("{}"))])
        self.assertGreaterEqual(len(i18n.CATALOG),950)

    def test_profile_backward_compatibility_and_range(self):
        initialize_language("en")
        for cls,kind,instance in ((Settings,"pulizia",Settings(ocr=True,language="ita+eng",format_orientation="Orizzontale")),
                (Options,"ottimizzazione",Options(crop="Manuale",left_mm=2.5)),
                (PrintOptions,"stampa",PrintOptions(orientation="Orizzontale"))):
            p=Path(self.temp.name)/f"{kind}.json"
            save_profile(p,instance,kind)
            self.assertEqual(load_profile(p,cls,kind),instance)
        self.assertEqual(range_display("tutte"),"all")
        self.assertEqual(normalize_range("ALL"),"tutte")
        self.assertEqual(normalize_range("none"),"nessuna")
        self.assertEqual(PagePlan(clean="all").resolve(4),PagePlan(clean="tutte").resolve(4))

    def test_canonical_tk_variable_mapping_without_display(self):
        initialize_language("en")
        root=tk.Tcl()
        original=tk.StringVar(master=root,value="Verticale")
        class MockMapped(_MappedMixin):
            def bind(self,*args,**kw): pass
        widget=MockMapped()
        kw={"textvariable":original}
        widget._prepare_mapping(root,kw,lambda s:tr(s),lambda s:{"Portrait":"Verticale","Landscape":"Orizzontale"}.get(s,s))
        widget._finish_mapping()
        self.assertEqual(kw["textvariable"].get(),"Portrait")
        kw["textvariable"].set("Landscape")
        self.assertEqual(original.get(),"Orizzontale")
        original.set("Verticale")
        self.assertEqual(kw["textvariable"].get(),"Portrait")
        self.assertNotEqual(original,kw["textvariable"])

    def test_diagnostics_real_quick_translation(self):
        initialize_language("en")
        original=run_diagnostics(full=False)
        self.assertEqual(original["status"],"ok",original)
        report=diagnostic_report(original)
        self.assertEqual(report["language"],"en")
        self.assertEqual(report["status"],"ok")
        self.assertEqual(report["tests"][0]["test"],"Runtime and temporary writes")
        self.assertIn("free temporary disk space",report["tests"][0]["detail"])
        self.assertEqual(report["tests"][3]["test"],"Italian OCR")
        self.assertEqual(original["tests"][3]["test"],"OCR italiano")
        self.assertNotIn(str(Path.home()),str(report))

    def test_bundled_guides(self):
        root=Path(i18n.__file__).parent
        for name in ("GUIDA_RAPIDA.txt","GUIDA_RAPIDA_EN.txt","README.md","README_EN.md"):
            self.assertTrue((root/name).is_file())
            self.assertIn("1.2.0-rc.1" if name.startswith("GUIDA_") else "1.1.0",(root/name).read_text(encoding="utf-8"))

class LocalizedGuiTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.initialize_language,"it")
        initialize_language("en")
        from app import App
        try:self.app=App()
        except tk.TclError as exc:
            if "display" in str(exc).lower():self.skipTest("Display grafico non disponibile")
            raise
        self.addCleanup(self.app.destroy)

    def test_english_main_and_canonical_selection(self):
        from ui_i18n import ttk
        def walk(w):
            yield w
            for child in w.winfo_children():yield from walk(child)
        self.app.update()
        buttons=[w for w in walk(self.app) if isinstance(w,ttk.Button)]
        self.assertIn("Add PDF",[w.cget("text") for w in buttons])
        choices=[w for w in walk(self.app) if isinstance(w,Combobox)]
        orient=next(w for w in choices if "Landscape" in w.cget("values"))
        orient.set("Landscape")
        self.assertEqual(self.app.vars["format_orientation"].get(),"Orizzontale")
        self.assertEqual(self.app.get_settings().format_orientation,"Orizzontale")
        self.app.geometry("980x670+5+5");self.app.update()
        self.assertTrue(self.app.start_button.winfo_ismapped())
        self.assertLessEqual(self.app.start_button.winfo_rooty()+self.app.start_button.winfo_height(),
                             self.app.winfo_rooty()+self.app.winfo_height())

    def test_english_workspaces_and_guide(self):
        from organizer_ui import Organizer
        from optimize_ui import Optimizer
        from print_ui import PrintStudio
        from security_ui import SecurityStudio
        from productivity_ui import DocumentStudio
        from release_ui import GuideDialog,DiagnosticDialog
        for cls,title in ((Organizer,"PDFPulito · Organize pages"),(Optimizer,"PDFPulito · Optimize PDF"),
                          (PrintStudio,"PDFPulito · Professional printing"),
                          (SecurityStudio,"PDFPulito · Archive, security and conversions"),
                          (DocumentStudio,"PDFPulito · Document center"),
                          (GuideDialog,"PDFPulito help"),(DiagnosticDialog,"Offline diagnostics")):
            dlg=cls(self.app)
            try:self.assertEqual(dlg.title(),title)
            finally:dlg.destroy()
