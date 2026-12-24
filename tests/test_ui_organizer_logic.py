"""Headless tests of exact desktop callbacks; visual smoke test separate."""
import tempfile,unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from organizer import PageCollection
from organizer_ui import Organizer

class OrganizerCallbackTests(unittest.TestCase):
    def test_drag_release_moves_selected_block_after_target(self):
        tree=Mock();tree.identify_row.return_value="4";tree.bbox.return_value=(0,100,100,80)
        fake=SimpleNamespace(tree=tree,drag=(0,0,{1,2}),dragging=True,busy=False,
                             model=PageCollection(range(6)),status=Mock(),refresh=Mock(),start_index=0,PAGE_SIZE=36)
        result=Organizer.drag_release(fake,SimpleNamespace(x=20,y=160))
        self.assertEqual(result,"break")
        self.assertEqual(fake.model.pages,(0,3,4,1,2,5));self.assertEqual(fake.model.selected,{3,4})
        fake.refresh.assert_called_once()
    def test_cross_view_selection_kept(self):
        fake=SimpleNamespace(busy=False,closed=False,start_index=36,PAGE_SIZE=36,
            model=PageCollection(range(80)),tree=Mock(),update_counts=Mock())
        fake.model.select({0,40,75});fake.tree.selection.return_value=("37","38")
        Organizer.selection_changed(fake)
        self.assertEqual(fake.model.selected,{0,37,38,75})
    def test_remove_duplicates_requires_confirmation(self):
        model=PageCollection(range(7));model.set_groups(((0,2,5),(1,4)))
        fake=SimpleNamespace(busy=False,model=model,status=Mock(),refresh=Mock())
        with patch("organizer_ui.messagebox.askyesno",return_value=False):
            Organizer.remove_duplicates(fake)
            self.assertEqual(model.pages,tuple(range(7)))
        with patch("organizer_ui.messagebox.askyesno",return_value=True):
            Organizer.remove_duplicates(fake)
        self.assertEqual(model.pages,(0,1,3,6));model.undo();self.assertEqual(model.pages,tuple(range(7)))
    def test_extraction_uses_selected_positions_in_order(self):
        model=PageCollection(range(7));model.select({5,1,3})
        fake=SimpleNamespace(busy=False,model=model,save_group=Mock())
        Organizer.extract_selected(fake)
        fake.save_group.assert_called_once_with((1,3,5),"PDF_estratto.pdf")
    def test_split_at_selected_boundaries(self):
        model=PageCollection(range(7));model.select({1,3})
        fake=SimpleNamespace(busy=False,model=model,choose_split=Mock())
        Organizer.split_selected(fake)
        fake.choose_split.assert_called_once_with(((0,1),(2,3),(4,5,6)))
