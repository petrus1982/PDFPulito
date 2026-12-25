"""Headless tests of the exact callback used by the manual GUI controls."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from app import App,PagePlan
from studio_tools import PlanHistory

class RotationCallbackTests(unittest.TestCase):
    def test_controls_preserve_per_page_rules_and_reset(self):
        path=Path("test.pdf"); other=Path("other.pdf")
        fake=SimpleNamespace(plan_history=PlanHistory(),busy=False,preview_busy=False,page_count=4,
            list=SimpleNamespace(curselection=lambda:(0,)),
            page=SimpleNamespace(get=lambda:2),files=[path,other],
            plans={path:PagePlan("1-3","4","1:180"),other:PagePlan(rotations="1:270")},
            update_plan_label=Mock(),start_preview=Mock())
        # Exercise the same callbacks attached to the GUI buttons.
        App.change_rotation(fake,90)
        self.assertEqual(fake.plans[path].rotations,"1:180,2:90")
        App.change_rotation(fake,-90)
        self.assertEqual(fake.plans[path].rotations,"1:180,2:0")
        App.change_rotation(fake,180)
        self.assertEqual(fake.plans[path].rotations,"1:180,2:180")
        App.change_rotation(fake,0,absolute=True)
        self.assertEqual(fake.plans[path].rotations,"1:180,2:0")
        App.change_rotation(fake,None)
        self.assertEqual(fake.plans[path],PagePlan("1-3","4","1:180"))
        self.assertEqual(fake.plans[other],PagePlan(rotations="1:270"))
        self.assertEqual(fake.start_preview.call_count,5)
