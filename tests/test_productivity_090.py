import csv,hashlib,json,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import pymupdf as pdf
from PIL import Image,ImageDraw,ImageFont
from engine import Settings,Cancelled
from productivity import *
from productivity_ui import parse_outline,format_outline,summary_report

class ProductivityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.addCleanup(self.temp.cleanup)
        self.src=self.root/"manuale.pdf"
        with pdf.open() as d:
            for i,text in enumerate(("Fattura NUMERO 123. Fattura.","Seconda pagina contabilità","Terza pagina")):
                p=d.new_page(width=595,height=842);p.insert_text((50,80),text,fontsize=16)
            d.set_toc([[1,"Introduzione",1],[2,"Dettagli",1],[1,"Capitolo",2]])
            d.set_metadata({"title":"Manuale","author":"Autore","subject":"Soggetto","keywords":"uno; due"})
            d.embfile_add("allegato.txt",b"contenuto allegato")
            d.save(self.src)
        self.before=hashlib.sha256(self.src.read_bytes()).digest()
    def unchanged(self):self.assertEqual(hashlib.sha256(self.src.read_bytes()).digest(),self.before)
    def scan(self):
        path=self.root/"scan.pdf";im=Image.new("RGB",(1200,600),"white")
        font=ImageFont.truetype(str(Path(__file__).resolve().parents[1]/"assets/fonts/DejaVuSans.ttf"),75)
        ImageDraw.Draw(im).text((65,140),"DOCUMENTO TEST OCR",font=font,fill="black")
        with pdf.open() as d:
            p=d.new_page(width=432,height=216);buf=__import__("io").BytesIO();im.save(buf,"PNG");p.insert_image(p.rect,stream=buf.getvalue());d.save(path)
        return path
    def test_literal_search_case(self):
        r=search_documents([self.src],"fattura")
        self.assertEqual(r["matches"],2);self.assertEqual(r["matching_pages"],1);self.assertIn("Fattura",r["rows"][0]["snippet"])
        self.assertEqual(search_documents([self.src],"fattura",case_sensitive=True)["matches"],0)
        self.assertEqual(search_documents([self.src],".")["matches"],2)
        self.unchanged()
    def test_whitespace_normalization(self):
        self.assertEqual(search_documents([self.src],"fattura   numero")["matches"],1)
    def test_empty_query(self):
        with self.assertRaises(ValueError):search_documents([self.src],"  ")
    def test_result_cap(self):
        r=search_documents([self.src],"pagina",max_results=1)
        self.assertEqual(r["matching_pages"],2);self.assertEqual(len(r["rows"]),1);self.assertTrue(r["truncated"])
    def test_search_ocr_real(self):
        p=self.scan()
        self.assertEqual(search_documents([p],"documento")["matches"],0)
        r=search_documents([p],"documento",ocr=True,dpi=200,language="ita")
        self.assertEqual(r["matches"],1);self.assertEqual(r["ocr_pages"],1);self.assertEqual(r["rows"][0]["source"],"OCR")
    def test_search_cancel(self):
        # Cancellation in directory snapshot propagates as Cancelled before work.
        with self.assertRaises(Cancelled):search_documents([self.src],"pagina",cancel=lambda:True)
    def test_search_invalid_pdf_continues(self):
        bad=self.root/"bad.pdf";bad.write_text("invalid")
        r=search_documents([bad,self.src],"fattura");self.assertEqual(r["scanned_files"],1);self.assertEqual(len(r["errors"]),1)
    def test_extract_real_text(self):
        target=self.root/"text.txt";r=extract_text(self.src,target)
        self.assertEqual(r["pages"],3)
        text=target.read_text(encoding="utf-8-sig");self.assertIn("Fattura",text);self.assertIn("Pagina 3 / 3",text);self.unchanged()
    def test_extract_ocr_real(self):
        p=self.scan();target=self.root/"ocr.txt";r=extract_text(p,target,ocr=True,dpi=200,language="ita")
        self.assertEqual(r["ocr_pages"],1);self.assertIn("DOCUMENTO",target.read_text(encoding="utf-8-sig").upper())
    def test_extract_no_overwrite_cancel(self):
        target=self.root/"text.txt";target.write_text("keep")
        with self.assertRaises(FileExistsError):extract_text(self.src,target)
        self.assertEqual(target.read_text(),"keep")
        out=self.root/"cancel.txt"
        with self.assertRaises(Cancelled):extract_text(self.src,out,cancel=lambda:True)
        self.assertFalse(out.exists());self.unchanged()
    def test_paths_recursive(self):
        folder=self.root/"nested";folder.mkdir();shutil.copy2(self.src,folder/"copy.PDF")
        self.assertEqual(len(input_paths([self.root],False)),1);self.assertEqual(len(input_paths([self.root,self.src],True)),2)
    def test_planner_collision_casefold(self):
        (self.root/"MANUALE_TESTO.TXT").write_text("keep")
        folder=self.root/"a";folder.mkdir();other=folder/self.src.name;shutil.copy2(self.src,other)
        jobs=plan_outputs([self.src,other],self.root,"_testo",".txt")
        self.assertEqual([p.name for s,p in jobs],["manuale_testo_2.txt","manuale_testo_3.txt"])
    def test_extract_batch_errors(self):
        bad=self.root/"bad.pdf";bad.write_text("bad")
        r=extract_batch([bad,self.src],self.root);self.assertEqual(len(r["results"]),1);self.assertEqual(len(r["errors"]),1)
        self.assertFalse((self.root/"bad_testo.txt").exists())
    def test_inventory_geometry_text(self):
        p=self.scan();r=inventory([self.src,p],include_metadata=True)
        a,b=r["rows"];self.assertEqual(a["formats"],{"A4":3});self.assertEqual(a["text_pages"],3);self.assertEqual(a["attachments"],1);self.assertEqual(a["bookmarks"],3)
        self.assertEqual(b["image_only_pages"],1);self.assertEqual(b["landscape"],1);self.assertEqual(a["metadata"]["title"],"Manuale")
    def test_inventory_duplicate(self):
        other=self.root/"duplicate.pdf";shutil.copy2(self.src,other)
        r=inventory([self.src,other],sha256=True)
        self.assertEqual(len(r["duplicate_groups"]),1);self.assertEqual(r["rows"][0]["sha256"],r["rows"][1]["sha256"])
    def encrypted(self,empty=False):
        target=self.root/"encrypted.pdf"
        with pdf.open(self.src) as d:d.save(target,encryption=pdf.PDF_ENCRYPT_AES_256,user_pw="" if empty else "UserPass123",owner_pw="OwnerPass123",permissions=0)
        return target
    def test_protected_rejected_and_inventoried(self):
        p=self.encrypted();r=inventory([p],sha256=True)
        self.assertEqual(r["rows"][0]["status"],"protetto");self.assertNotIn("pages",r["rows"][0])
        self.assertEqual(len(search_documents([p],"fattura")["errors"]),1)
        with self.assertRaises(ValueError):extract_text(p,self.root/"locked.txt")
    def test_empty_user_password_rejected(self):
        p=self.encrypted(True);self.assertEqual(inventory([p])["rows"][0]["status"],"protetto")
        with self.assertRaises(ValueError):document_info(p)
        with self.assertRaises(ValueError):workflow_document(p,self.root/"out.pdf",Workflow())
    def test_existing_tools_reject_empty_user_password(self):
        from engine import process,preview
        from organizer import load_source
        from optimize import optimize,Options
        p=self.encrypted(True)
        with self.assertRaises(ValueError):process(p,self.root/"old_clean.pdf",Settings())
        with self.assertRaises(ValueError):preview(p,0,Settings())
        with self.assertRaises(ValueError):load_source(p)
        with self.assertRaises(ValueError):optimize(p,self.root/"old_opt.pdf",Options())
    def test_cli_search(self):
        import subprocess,sys
        r=subprocess.run([sys.executable,"productivity_cli.py","search",str(self.src),"--query","fattura"],capture_output=True,text=True,check=True)
        a=json.loads(r.stdout);self.assertEqual(a["matches"],2);self.assertNotIn("snippet",a["rows"][0])
    def test_report_snippets_default_omitted(self):
        r=search_documents([self.src],"fattura");path=self.root/"report.json"
        save_report(r,path)
        a=json.loads(path.read_text());self.assertNotIn("snippet",a["rows"][0])
        self.assertNotIn("Fattura",path.read_text())
        other=self.root/"included.json";save_report(r,other,include_snippets=True);self.assertIn("snippet",json.loads(other.read_text())["rows"][0])
    def test_report_csv_injection(self):
        r={"rows":[{"file":"=HYPERLINK(1)","snippet":"+1+1","count":1}]};out=self.root/"table.csv";save_report(r,out,include_snippets=True)
        with out.open(encoding="utf-8-sig",newline="") as f:row=next(csv.DictReader(f,delimiter=";"))
        self.assertEqual(row["file"],"'=HYPERLINK(1)");self.assertEqual(row["snippet"],"'+1+1")
    def test_report_no_overwrite(self):
        out=self.root/"a.csv";out.write_text("keep")
        with self.assertRaises(FileExistsError):save_report({"rows":[]},out)
        self.assertEqual(out.read_text(),"keep")
    def test_metadata_toc_preserved(self):
        info=document_info(self.src);out=self.root/"edited.pdf"
        result=save_document(info["source"],out,metadata={"title":"Titolo nuovo"})
        self.assertEqual(result["pages"],3)
        with pdf.open(out) as d:
            self.assertEqual(d.metadata["title"],"Titolo nuovo");self.assertEqual(d.metadata["author"],"Autore")
            self.assertEqual(d.get_toc(),info["toc"]);self.assertEqual(d.embfile_get("allegato.txt"),b"contenuto allegato")
        self.unchanged()
    def test_bookmarks_replace(self):
        info=document_info(self.src);out=self.root/"edited.pdf";toc=[[1,"A",1],[2,"B",3]]
        save_document(info["source"],out,toc=toc)
        with pdf.open(out) as d:self.assertEqual(d.get_toc(),toc);self.assertEqual(d.metadata["title"],"Manuale")
    def test_clear_metadata_xmp(self):
        source=self.root/"xmp.pdf"
        with pdf.open(self.src) as d:d.set_xml_metadata("<x>test</x>");d.save(source)
        info=document_info(source);out=self.root/"clear.pdf"
        save_document(info["source"],out,metadata={k:"" for k in META_KEYS},remove_xmp=True)
        with pdf.open(out) as d:self.assertFalse(d.metadata["title"]);self.assertFalse(d.metadata["author"]);self.assertFalse(d.get_xml_metadata());self.assertEqual(d.embfile_count(),1)
    def test_pdfa_metadata_edit_rejected(self):
        source=self.root/"declared.pdf"
        with pdf.open(self.src) as d:d.set_xml_metadata('<rdf xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">test</rdf>');d.save(source)
        with self.assertRaises(ValueError):save_document(document_info(source)["source"],self.root/"new.pdf",metadata={"title":"new"})
        self.assertFalse((self.root/"new.pdf").exists())
    def test_bookmark_validation(self):
        for toc in ([[2,"x",1]],[[1,"x",0]],[[1,"x",1],[3,"y",2]],[[1,"",1]],[[1,"x",-1]]):
            with self.assertRaises(ValueError):validate_toc(toc,3)
    def test_outline_parse(self):
        toc=[[1,"A | B",1],[2,"C",2]]
        self.assertEqual(parse_outline(format_outline(toc),3),toc)
        with self.assertRaises(ValueError):parse_outline("1 | x | Titolo",3)
    def test_save_stale_source(self):
        info=document_info(self.src);self.src.write_bytes(self.src.read_bytes()+b" ")
        with self.assertRaises(RuntimeError):save_document(info["source"],self.root/"new.pdf",metadata={"title":"new"})
    def test_split_bookmarks(self):
        info=document_info(self.src);r=split_bookmarks(info["source"],self.root,1)
        self.assertEqual(r["files"],2);self.assertEqual(r["boundaries"],[2])
        with pdf.open(r["outputs"][0]) as d:self.assertEqual(len(d),1);self.assertIn("Fattura",d[0].get_text())
        with pdf.open(r["outputs"][1]) as d:self.assertEqual(len(d),2);self.assertIn("Seconda",d[0].get_text())
        with self.assertRaises(FileExistsError):split_bookmarks(info["source"],self.root,1)
        self.unchanged()
    def test_split_invalid_level(self):
        with self.assertRaises(ValueError):split_bookmarks(document_info(self.src)["source"],self.root,9)
    def test_workflow_clean_compress(self):
        target=self.root/"new.pdf";r=workflow_document(self.src,target,Workflow(clean=True,optimize=True),Settings(dpi=72))
        self.assertEqual([p["name"] for p in r["phases"]],["Pulizia","Compressione senza perdita"])
        with pdf.open(target) as d:self.assertEqual(len(d),3);self.assertIn("Fattura",d[0].get_text())
        self.unchanged()
    def test_workflow_archive_real(self):
        target=self.root/"arch.pdf";r=workflow_document(self.src,target,Workflow(optimize=True,archive=True,archive_dpi=72))
        self.assertEqual(r["output_pages"],3);self.assertTrue(r["phases"][-1]["result"]["compliant"])
        self.unchanged()
    def test_workflow_no_stage_published_on_failure(self):
        target=self.root/"new.pdf"
        with patch("productivity.archive_pdf",side_effect=RuntimeError("test")):
            with self.assertRaises(RuntimeError):workflow_document(self.src,target,Workflow(optimize=True,archive=True))
        self.assertFalse(target.exists());self.assertFalse(list(self.root.glob(".pdfpulito-workflow-*")));self.unchanged()
    def test_workflow_no_steps(self):
        with self.assertRaises(ValueError):Workflow(False,False,False).validate()
    def test_workflow_batch_errors_continues(self):
        bad=self.root/"bad.pdf";bad.write_text("bad")
        r=workflow_batch([bad,self.src],self.root,Workflow())
        self.assertEqual(len(r["results"]),1);self.assertEqual(len(r["errors"]),1);self.assertFalse((self.root/"bad_elaborato.pdf").exists())
    def test_workflow_cancel_retains_completed(self):
        other=self.root/"second.pdf";shutil.copy2(self.src,other);flag=[False]
        def progress(n,t,m):
            if n==1 and "documenti" in m:flag[0]=True
        r=workflow_batch([self.src,other],self.root,Workflow(),progress=progress,cancel=lambda:flag[0])
        self.assertTrue(r["cancelled"]);self.assertEqual(len(r["results"]),1)
        self.assertTrue((self.root/"manuale_elaborato.pdf").exists());self.assertFalse((self.root/"second_elaborato.pdf").exists())
    def test_auto_orientation_after_crop(self):
        from optimize import Options,preview
        _,_,_,auto=preview(self.src,0,Options(crop="Automatico",paper="A4",orientation="Auto"))
        _,_,_,vertical=preview(self.src,0,Options(crop="Automatico",paper="A4",orientation="Verticale"))
        self.assertIn("297.0×210.0 mm",auto)
        self.assertIn("210.0×297.0 mm",vertical)
    def test_report_summary(self):
        self.assertIn("1/2",summary_report({"results":[{}],"errors":[{}],"total":2}))
if __name__=="__main__":unittest.main()
