"""Non-destructive composition, duplicate detection and transactional export."""
import tempfile,unittest,hashlib,io,os
from pathlib import Path
from unittest.mock import patch
import pymupdf as pdf
from PIL import Image,ImageDraw
from engine import Cancelled
from organizer import (catalog,load_source,PageCollection,PageRef,move_to,move_boundary,split_every,
                       split_after,split_targets,export,find_duplicates,thumbnails)

def fixture(path,texts,rotation=0):
    with pdf.open() as d:
        for i,text in enumerate(texts):
            p=d.new_page(width=250,height=350)
            p.insert_text((30,70),text,fontsize=15)
            p.draw_rect(pdf.Rect(25,90,90,120),color=(.05,.2,.6),fill=(.05,.2,.6))
            if rotation:p.set_rotation(rotation)
        d.save(path)

def texts(path):
    with pdf.open(path) as d:return [p.get_text().strip() for p in d]

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").digest()

class OrganizerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.a=self.root/"a.pdf";self.b=self.root/"b.pdf"
        fixture(self.a,["A one","A two","A one"]);fixture(self.b,["B one","A one","B three"])
        self.originals={p:sha(p) for p in (self.a,self.b)}
        self.pages=catalog([self.a,self.b])
    def tearDown(self):
        for p,digest in self.originals.items():self.assertEqual(sha(p),digest)
        self.temp.cleanup()
    def test_merge_and_reorder_no_rasterization(self):
        out=self.root/"merged.pdf"
        order=(self.pages[5],self.pages[0],self.pages[3],self.pages[1])
        r=export([order],[out],batch=1)
        self.assertEqual((r["files"],r["pages"]),(1,4))
        self.assertEqual(texts(out),["B three","A one","B one","A two"])
        with pdf.open(out) as d:
            for p in d:self.assertFalse(p.get_images());self.assertEqual(len(p.get_drawings()),1)
    def test_split_fixed(self):
        groups=split_every(self.pages,4);targets=split_targets(self.root,"Fascicolo",len(groups))
        r=export(groups,targets)
        self.assertEqual(r["pages"],6)
        self.assertEqual(texts(targets[0]),["A one","A two","A one","B one"])
        self.assertEqual(texts(targets[1]),["A one","B three"])
    def test_split_after_and_single_pages(self):
        self.assertEqual(tuple(map(len,split_after(self.pages,[1,4,5]))),(2,3,1))
        self.assertEqual(tuple(map(len,split_every(self.pages,1))),(1,)*6)
        with self.assertRaises(ValueError):split_every(self.pages,0)
    def test_extract_selection_and_model_undo(self):
        model=PageCollection(self.pages);model.select({1,3,5})
        out=self.root/"selected.pdf";export([model.selection()],[out])
        self.assertEqual(texts(out),["A two","B one","B three"])
        model.remove();self.assertEqual(len(model.pages),3);model.undo()
        self.assertEqual(model.pages,self.pages)
        model.select(range(6));model.remove();self.assertEqual(model.pages,());model.undo()
        self.assertEqual(model.pages,self.pages)
    def test_drag_boundary_before_after_multiselection(self):
        pages=tuple(range(6))
        order,selection=move_boundary(pages,{1,3},6)
        self.assertEqual(order,(0,2,4,5,1,3));self.assertEqual(selection,(4,5))
        order,selection=move_boundary(pages,{3,4},1)
        self.assertEqual(order,(0,3,4,1,2,5));self.assertEqual(selection,(1,2))
        self.assertEqual(move_boundary(pages,{2,3},4)[0],pages)
        self.assertEqual(move_to(pages,{4},0)[0],(4,0,1,2,3,5))
        with self.assertRaises(ValueError):move_to(pages,{1},6)
    def test_exact_duplicate_groups_and_keep_first(self):
        groups,skipped=find_duplicates(self.pages)
        self.assertEqual((groups,skipped),(((0,2,4),),0))
        model=PageCollection(self.pages);model.set_groups(groups)
        self.assertEqual(model.selected,{2,4})
        self.assertEqual(len(model.pages),6) # detection never removes
        model.remove();self.assertEqual(len(model.pages),4)
        out=self.root/"dedup.pdf";export([model.pages],[out])
        self.assertEqual(texts(out),["A one","A two","B one","B three"])
        model.undo();self.assertEqual(model.pages,self.pages)
    def test_duplicate_excludes_annotated_linked_or_different_text(self):
        p=self.root/"similar.pdf"
        with pdf.open() as d:
            for i in range(5):
                page=d.new_page(width=250,height=350)
                page.insert_text((30,70),"identical" if i!=4 else "different",fontsize=15)
                if i==2:page.add_rect_annot(pdf.Rect(40,100,60,120)).update()
                if i==3:page.insert_link({"kind":pdf.LINK_URI,"from":pdf.Rect(0,0,30,30),"uri":"https://example.com"})
            d.save(p)
        groups,skipped=find_duplicates(catalog([p]))
        self.assertEqual(groups,((0,1),));self.assertEqual(skipped,2)
    def test_duplicate_scans_and_hidden_text(self):
        p=self.root/"scan.pdf";im=Image.new("RGB",(600,800),"white")
        ImageDraw.Draw(im).text((50,60),"SCANSIONE DI PROVA",fill="black",font_size=32)
        b=io.BytesIO();im.save(b,"PNG")
        with pdf.open() as d:
            for i in range(3):
                page=d.new_page(width=300,height=400);page.insert_image(page.rect,stream=b.getvalue())
                if i==2:page.insert_text((30,100),"hidden text",render_mode=3)
            d.save(p)
        self.assertEqual(find_duplicates(catalog([p]))[0],((0,1),))
    def test_thumbnails_bounded_rotation_and_order(self):
        path=self.root/"rotated.pdf";fixture(path,["rotation"],90)
        refs=catalog([path])+self.pages[:2]
        data=list(thumbnails(refs,100,78))
        self.assertEqual([i for i,_ in data],[0,1,2])
        for _,raw in data:
            with Image.open(io.BytesIO(raw)) as im:
                self.assertLessEqual(im.width,101);self.assertLessEqual(im.height,79)
        with Image.open(io.BytesIO(data[0][1])) as im:self.assertGreater(im.width,im.height)
    def test_preserve_rotation_and_annotations_widgets(self):
        p=self.root/"annot.pdf";out=self.root/"annot_out.pdf"
        with pdf.open() as d:
            page=d.new_page(width=250,height=350);page.insert_text((30,70),"Form")
            page.add_rect_annot(pdf.Rect(40,100,60,120)).update()
            widget=pdf.Widget();widget.field_name="Nome";widget.field_type=pdf.PDF_WIDGET_TYPE_TEXT
            widget.rect=pdf.Rect(20,130,200,155);widget.field_value="Pietro";page.add_widget(widget)
            page.set_rotation(90);d.save(p)
        export([catalog([p])],[out])
        with pdf.open(out) as d:
            page=d[0];self.assertEqual(page.rotation,90)
            self.assertEqual(page.first_widget.field_value,"Pietro");self.assertIsNotNone(page.first_annot)
    def test_no_overwrite_preflight_all_parts(self):
        existing=self.root/"existing.pdf";existing.write_bytes(b"important")
        new=self.root/"new.pdf"
        with self.assertRaises(FileExistsError):export([self.pages[:1],self.pages[1:]],[new,existing])
        self.assertFalse(new.exists());self.assertEqual(existing.read_bytes(),b"important")
        with self.assertRaises(FileExistsError):export([self.pages],[self.a])
    def test_cancel_no_partial_outputs(self):
        out=self.root/"cancel.pdf";state={"stop":False}
        def progress(n,total,msg):
            if n>0:state["stop"]=True
        with self.assertRaises(Cancelled):
            export([self.pages],[out],progress,lambda:state["stop"],batch=1)
        self.assertFalse(out.exists());self.assertFalse(list(self.root.glob(".pdfpulito-organizer-*")))
    def test_atomic_rollback_if_second_target_appears(self):
        a,b=self.root/"part1.pdf",self.root/"part2.pdf"
        from organizer import _publish
        def race(temp,path,cancel):
            if path==b:b.write_bytes(b"other writer")
            return _publish(temp,path,cancel)
        with patch("organizer._publish",side_effect=race),self.assertRaises(FileExistsError):
            export([self.pages[:3],self.pages[3:]],[a,b])
        self.assertFalse(a.exists());self.assertEqual(b.read_bytes(),b"other writer")
    def test_fallback_copy_when_hardlink_unavailable(self):
        out=self.root/"fallback.pdf"
        with patch("organizer.os.link",side_effect=OSError("no hardlinks")):
            export([self.pages],[out],batch=2)
        self.assertEqual(len(texts(out)),6)
    def test_changed_source_rejected(self):
        p=self.root/"changed.pdf";fixture(p,["old"])
        pages=catalog([p]);fixture(p,["new content"])
        with self.assertRaises(RuntimeError):export([pages],[self.root/"out.pdf"])
        self.assertFalse((self.root/"out.pdf").exists())
    def test_same_size_same_mtime_mutation_detected_during_export(self):
        p=self.root/"changed2.pdf";fixture(p,["original"])
        refs=catalog([p]);st=p.stat();data=p.read_bytes()
        def progress(n,total,msg):
            if n>0 and "Composizione" in msg and p.read_bytes()==data:
                replacement=data.replace(b"%PDF-1.7",b"%PDF-1.6",1)
                if replacement==data:replacement=data.replace(b"%PDF-1.7",b"%PDF-1.6",1)
                if replacement!=data:p.write_bytes(replacement);os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
        if b"%PDF-1.7" not in data:self.skipTest("Test fixture header different")
        with self.assertRaises(RuntimeError):export([refs],[self.root/"out.pdf"],progress)
        self.assertFalse((self.root/"out.pdf").exists())
    def test_validation_encrypted_pdf_and_bad_names(self):
        p=self.root/"protected.pdf"
        with pdf.open() as d:
            d.new_page();d.save(p,encryption=pdf.PDF_ENCRYPT_AES_256,user_pw="secret",owner_pw="owner")
        with self.assertRaises(ValueError):load_source(p)
        for name in ("../escape","a/b","a\\b","...","a:",""):
            with self.subTest(name=name),self.assertRaises(ValueError):split_targets(self.root,name,2)
        with self.assertRaises(ValueError):export([self.pages],[self.root/"not.txt"])
    def test_duplicate_cancel(self):
        with self.assertRaises(Cancelled):find_duplicates(self.pages,cancel=lambda:True)
    def test_large_page_thumbnails(self):
        p=self.root/"large.pdf"
        with pdf.open() as d:
            page=d.new_page(width=5000,height=8000);page.insert_text((50,50),"Large");d.save(p)
        raw=list(thumbnails(catalog([p])))[0][1]
        with Image.open(io.BytesIO(raw)) as im:self.assertLessEqual(im.height,79)

    def test_append_iterator_and_undo(self):
        model=PageCollection(self.pages[:2]);model.append(iter(self.pages[2:]))
        self.assertEqual(model.pages,self.pages);model.undo();self.assertEqual(model.pages,self.pages[:2])
    def test_symlink_output_rejected(self):
        link=self.root/"link.pdf";target=self.root/"missing.pdf"
        try:link.symlink_to(target)
        except (OSError,NotImplementedError):self.skipTest("Symlink non disponibile")
        with self.assertRaises(FileExistsError):export([self.pages],[link])
        self.assertTrue(link.is_symlink());self.assertFalse(target.exists())
    def test_cli_merge_extract_and_duplicates(self):
        import subprocess,sys,json
        command=[sys.executable,str(Path(__file__).resolve().parents[1]/"organizer_cli.py")]
        out=self.root/"cli.pdf"
        r=subprocess.run(command+["unisci",str(out),str(self.b),str(self.a)],capture_output=True,check=True,text=True)
        self.assertEqual(json.loads(r.stdout)["pages"],6)
        self.assertEqual(texts(out),["B one","A one","B three","A one","A two","A one"])
        sub=self.root/"cli_extract.pdf"
        subprocess.run(command+["estrai",str(out),str(sub),"2,4"],capture_output=True,check=True)
        self.assertEqual(texts(sub),["A one","A one"])
        r=subprocess.run(command+["duplicati",str(sub)],capture_output=True,check=True,text=True)
        self.assertEqual(json.loads(r.stdout),{"gruppi":[[1,2]],"pagine_interattive_escluse":0,"rimosse":0})
