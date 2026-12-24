"""Regression tests for the release's checkpoint and local self-test features."""
import dataclasses, hashlib, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import pymupdf as pdf
from engine import process, Settings, PagePlan, Cancelled, fingerprint
from diagnostics import run_diagnostics, save_diagnostic_report

class Checkpoints100(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.src=self.root/"source.pdf";self.out=self.root/"result.pdf"
        with pdf.open() as d:
            for n in range(5):d.new_page(width=200,height=300).insert_text((20,45),f"Page {n+1}")
            d.save(self.src)
        self.before=self.src.read_bytes()
        self.plan=PagePlan(clean="nessuna")
        self.s=Settings(dpi=150)
        self.work=self.root/".result.pdf.pdfpulito"
        self.state=self.work/"state.json"
    def interrupt(self):
        stop=False
        def cb(n,t,m):
            nonlocal stop
            if n==2:stop=True
        with self.assertRaises(Cancelled):
            process(self.src,self.out,self.s,cb,lambda:stop,batch=3,plan=self.plan)
        self.assertFalse(self.out.exists());self.assertEqual(self.src.read_bytes(),self.before)
        return json.loads(self.state.read_text())
    def resume(self):
        return process(self.src,self.out,self.s,batch=2,plan=self.plan)
    def test_hash_and_resume(self):
        s=self.interrupt()
        self.assertEqual(len(s["chunk_hashes"]),1)
        p=self.work/s["chunks"][0]
        self.assertEqual(s["chunk_hashes"][p.name],hashlib.sha256(p.read_bytes()).hexdigest())
        self.assertEqual(self.resume()["output_pages"],5)
        with pdf.open(self.out) as d:self.assertEqual([p.get_text().strip() for p in d],[f"Page {n+1}" for n in range(5)])
        self.assertFalse(self.work.exists())
        self.assertEqual(self.src.read_bytes(),self.before)
    def test_resume_legacy_schema4(self):
        s=self.interrupt();s.pop("chunk_hashes")
        self.state.write_text(json.dumps(s))
        self.assertEqual(self.resume()["output_pages"],5)
    def test_modified_chunk_rejected(self):
        s=self.interrupt()
        p=self.work/s["chunks"][0]
        with pdf.open(p) as d:d[0].insert_text((10,20),"Different");d.saveIncr()
        with self.assertRaises(RuntimeError):self.resume()
        self.assertFalse(self.out.exists());self.assertTrue(p.exists())
    def test_legacy_invalid_page_count_rejected(self):
        s=self.interrupt();s.pop("chunk_hashes")
        p=self.work/s["chunks"][0]
        with pdf.open(p) as d:d.delete_page(0);d.saveIncr()
        self.state.write_text(json.dumps(s))
        with self.assertRaises(RuntimeError):self.resume()
        self.assertFalse(self.out.exists())
    def test_external_path_rejected(self):
        s=self.interrupt();s["chunks"]=["../source.pdf"];s.pop("chunk_hashes")
        self.state.write_text(json.dumps(s))
        with self.assertRaises(RuntimeError):self.resume()
        self.assertEqual(self.src.read_bytes(),self.before)
    def test_invalid_counter_rejected(self):
        s=self.interrupt();s["removed"]=900
        self.state.write_text(json.dumps(s))
        with self.assertRaises(RuntimeError):self.resume()
        self.assertFalse(self.out.exists())
    def test_unknown_files_preserved(self):
        self.interrupt();x=self.work/"mio_documento.txt";x.write_text("KEEP")
        self.assertEqual(self.resume()["output_pages"],5)
        self.assertEqual(x.read_text(),"KEEP")
        self.assertFalse(self.state.exists())
    def test_foreign_checkpoint_dir_refused(self):
        self.work.mkdir();x=self.work/"mio_documento.txt";x.write_text("KEEP")
        with self.assertRaises(RuntimeError):self.resume()
        self.assertEqual(x.read_text(),"KEEP")
        self.assertFalse(self.out.exists())
    def test_symlink_work_refused(self):
        external=self.root/"external";external.mkdir()
        try:self.work.symlink_to(external,target_is_directory=True)
        except OSError:self.skipTest("Symlink non supportato")
        with self.assertRaises(RuntimeError):self.resume()
        self.assertEqual(list(external.iterdir()),[])
    def test_symlink_chunk_refused(self):
        s=self.interrupt();p=self.work/s["chunks"][0];p.unlink()
        try:p.symlink_to(self.src)
        except OSError:self.skipTest("Symlink non supportato")
        with self.assertRaises(RuntimeError):self.resume()
        self.assertEqual(self.src.read_bytes(),self.before)
    def test_dangling_output_symlink_refused(self):
        dst=self.root/"elsewhere.pdf"
        try:self.out.symlink_to(dst)
        except OSError:self.skipTest("Symlink non supportato")
        with self.assertRaises(FileExistsError):self.resume()
        self.assertFalse(dst.exists())
    def test_fingerprint_cancellation(self):
        with self.assertRaises(Cancelled):fingerprint(self.src,lambda:True)
    def test_cancellation_during_final_commit(self):
        stop=False
        def cb(n,t,m):
            nonlocal stop
            if m=="Composizione finale…":stop=True
        with self.assertRaises(Cancelled):process(self.src,self.out,self.s,cb,lambda:stop,plan=self.plan)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.resume()["output_pages"],5)
    def test_signature_field_rejected(self):
        signed=self.root/"signature.pdf"
        with pdf.open(self.src) as d:
            widget=pdf.Widget();widget.field_name="Firma";widget.field_type=pdf.PDF_WIDGET_TYPE_SIGNATURE;widget.rect=pdf.Rect(15,100,170,140)
            d[0].add_widget(widget);d.save(signed)
        with self.assertRaisesRegex(ValueError,"firma digitale"):process(signed,self.out,self.s)
        self.assertFalse(self.out.exists())

class Diagnostics100(unittest.TestCase):
    def test_real_full(self):
        r=run_diagnostics()
        self.assertEqual(r["status"],"ok",r)
        self.assertEqual(len(r["tests"]),6)
        self.assertNotIn(str(Path.home()),json.dumps(r))
    def test_quick(self):
        r=run_diagnostics(full=False);self.assertEqual(r["status"],"ok",r)
        self.assertEqual(len(r["tests"]),5)
    def test_cancel(self):
        r=run_diagnostics(cancel=lambda:True);self.assertEqual(r["status"],"interrotta");self.assertFalse(r["tests"])
    def test_failure_does_not_claim_success(self):
        with patch("diagnostics.archive_pdf",side_effect=RuntimeError("/secret/name")):
            r=run_diagnostics()
        self.assertEqual(r["status"],"errore")
        self.assertEqual(r["tests"][-1]["status"],"errore")
        self.assertNotIn("/secret/name",json.dumps(r))
    def test_report_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"report.json"
            save_diagnostic_report({"status":"ok"},out)
            with self.assertRaises(FileExistsError):save_diagnostic_report({"status":"errore"},out)
            self.assertEqual(json.loads(out.read_text()),{"status":"ok"})

class Installer100(unittest.TestCase):
    def test_explicit_delete_list(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"windows"))
        try:
            from uninstall_manifest import commands
            with tempfile.TemporaryDirectory() as td:
                p=Path(td);(p/"runtime"/"nested").mkdir(parents=True)
                (p/"runtime"/"nested"/"a.dll").write_bytes(b"a")
                (p/"x$y.txt").write_text("x")
                rows=commands(p)
                self.assertIn('  Delete "$INSTDIR\\runtime\\nested\\a.dll"',rows)
                self.assertIn('  Delete "$INSTDIR\\x$$y.txt"',rows)
                self.assertTrue(all("/r " not in row for row in rows))
                self.assertLess(rows.index('  RMDir "$INSTDIR\\runtime\\nested"'),rows.index('  RMDir "$INSTDIR\\runtime"'))
        finally:sys.path.pop(0)
