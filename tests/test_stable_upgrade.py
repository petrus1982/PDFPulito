import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import i18n

class StableUpgradeTests(unittest.TestCase):
    def test_existing_stable_preferences_and_preview_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            stable=base/"PDFPulito"/"preferences.json"
            preview=base/"PDFPulito-dev"/"preferences.json"
            for p,lang in ((stable,"en"),(preview,"it")):
                p.parent.mkdir()
                p.write_text(json.dumps({"language":lang,"custom":"keep"}),encoding="utf-8")
            prior=preview.read_bytes()
            with patch.dict(os.environ,{"APPDATA":d,"PDFPULITO_CONFIG_DIR":""}),patch.object(i18n.sys,"platform","win32"):
                self.assertEqual(i18n.preference_path(),stable)
                self.assertEqual(i18n.load_preference(),"en")
                i18n.save_preference("it")
                self.assertEqual(json.loads(stable.read_text(encoding="utf-8")),{"language":"it","custom":"keep"})
            self.assertEqual(preview.read_bytes(),prior)
