"""Development checks for dialog dispatch and consistent palettes."""
import unittest, sys, tempfile, os
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from i18n import initialize_language
from ui_i18n import filedialog, messagebox, simpledialog, studio_colors
from app import STUDIO_THEMES

def contrast(a,b):
    def lum(h):
        rgb=[int(h[i:i+2],16)/255 for i in (1,3,5)]
        return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),rgb))
    a,b=sorted((lum(a),lum(b)));return (b+.05)/(a+.05)

class PolishTests(unittest.TestCase):
    def tearDown(self):initialize_language('it')
    def test_dialogs_resolve_current_native_callbacks(self):
        initialize_language('en')
        with patch('tkinter.filedialog.asksaveasfilename',return_value='output.pdf') as save:
            self.assertEqual(filedialog.asksaveasfilename(title='Selezione pagine'),'output.pdf')
            self.assertEqual(save.call_args.kwargs['title'],'Page selection')
        with patch('tkinter.messagebox.askyesno',return_value=False) as confirm:
            self.assertFalse(messagebox.askyesno('PDFPulito','Chiudi'))
            self.assertEqual(confirm.call_args.kwargs['message'],'Close')
        with patch('tkinter.simpledialog.askinteger',return_value=2) as ask:
            self.assertEqual(simpledialog.askinteger('PDFPulito','Pagina'),2)
            ask.assert_called_once()
    def test_palette_contrast(self):
        for name,colors in STUDIO_THEMES.items():
            c=studio_colors(SimpleNamespace(colors=colors,appearance=name))
            for fg,bg in (('text','card'),('muted','bg'),('muted','card'),('text','duplicate'),('text','first'),('accent','card')):
                self.assertGreaterEqual(contrast(c[fg],c[bg]),4.5,(name,fg,bg))
        self.assertEqual(studio_colors(object())['card'],'#ffffff')

@unittest.skipUnless(sys.platform=='win32','Windows desktop required')
class PolishWindows(unittest.TestCase):
    def test_bilingual_subwindows(self):
        from app import App,save_theme
        from productivity_ui import DocumentStudio
        from security_ui import SecurityStudio
        from print_ui import PrintStudio
        from organizer_ui import Organizer
        from optimize_ui import Optimizer
        from release_ui import GuideDialog,DiagnosticDialog
        for lang,theme in (('it','light'),('en','dark')):
            with self.subTest(lang=lang,theme=theme),tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'PDFPULITO_CONFIG_DIR':d}):
                initialize_language(lang);save_theme(theme);app=App()
                try:
                    app.update()
                    for cls in (DocumentStudio,SecurityStudio,PrintStudio,Organizer,Optimizer,GuideDialog,DiagnosticDialog):
                        dlg=cls(app)
                        try:
                            self.assertEqual(dlg.colors['bg'],app.colors['bg'])
                            self.assertEqual(dlg.cget('bg'),app.colors['bg'])
                            self.assertTrue(dlg.winfo_viewable())
                        finally:dlg.destroy();app.update()
                finally:app.destroy();initialize_language('it')
