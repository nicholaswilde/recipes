################################################################################
#
# test_import_manual_recipe.py
# ----------------
# Unit tests for import_manual_recipe.py --from-issue scaffolding
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 13 Dec 2026
# @version 0.1.0
#
################################################################################

import contextlib
import importlib.util
import io
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "import_manual_recipe", "scripts/import_manual_recipe.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestImportManualRecipeScaffold(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.orig_cwd = os.getcwd()
        self.mod = _load_module()

    def tearDown(self):
        os.chdir(self.orig_cwd)
        shutil.rmtree(self.test_dir)

    def _run_scaffold(self, meta, *, hero_requested=False, applied=False, **kw):
        meta = dict(meta)
        meta["hero_image_requested"] = hero_requested
        meta["is_applied_kitchen"] = applied
        buf = io.StringIO()
        os.chdir(self.test_dir)
        with (
            patch.object(self.mod, "fetch_issue_metadata", return_value=meta),
            patch.object(
                self.mod,
                "download_attachment",
                return_value="/tmp/recipe-issue-99/attachment-1.jpg",
            ),
            patch.object(
                self.mod,
                "ocr_image",
                return_value="1 cup flour\nBake at 350F.",
            ),
            contextlib.redirect_stdout(buf),
        ):
            draft = self.mod.scaffold_from_issue("99", **kw)
        return draft, buf.getvalue()

    def test_scaffold_applied_kitchen_and_hero_omits_image_flag(self):
        meta = {
            "issue": "99",
            "title": "[Recipe]: Test Tart",
            "body": (
                "### Recipe Name\n\nTest Tart\n\n"
                "### Recipe Image\n\n"
                '<img src="https://github.com/user-attachments/assets/1" />\n'
                "Keep crust chilled.\n\n"
                "### Hero Image\n\n- [x] Generate hero image\n\n"
                "### Source URL (Optional)\n\nApplied Kitchen\n"
            ),
            "attachments": ["https://github.com/user-attachments/assets/1"],
            "labels": ["new recipe"],
        }
        draft, out = self._run_scaffold(
            meta, hero_requested=True, applied=True, category="desserts"
        )
        self.assertEqual(draft, os.path.join("cook", "desserts", "Test Tart.cook"))
        with open(draft, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("source: Applied Kitchen\n", content)
        self.assertIn("tags:\n  - applied-kitchen\n", content)
        self.assertIn("-- Keep crust chilled.\n", content)
        self.assertIn("-- OCR (attachment-1.jpg):\n", content)
        self.assertIn("-- 1 cup flour\n", content)
        self.assertNotIn(" -i ", out)
        self.assertIn("generate hero image", out)

    def test_scaffold_non_hero_includes_image_flag_and_force_guard(self):
        meta = {
            "issue": "99",
            "title": "[Recipe]: Simple Dip",
            "body": (
                "### Recipe Name\n\nSimple Dip\n\n"
                "### Source URL (Optional)\n\n_No response_\n"
            ),
            "attachments": ["https://github.com/user-attachments/assets/2"],
            "labels": [],
        }
        draft, out = self._run_scaffold(
            meta, hero_requested=False, applied=False, category="appetizers"
        )
        self.assertIn(' -i "/tmp/recipe-issue-99/attachment-1.jpg"', out)
        self.assertNotIn("generate hero image", out)

        with self.assertRaises(SystemExit) as ctx:
            self._run_scaffold(
                meta, hero_requested=False, applied=False, category="appetizers"
            )
        self.assertEqual(ctx.exception.code, 1)

        draft2, _ = self._run_scaffold(
            meta,
            hero_requested=False,
            applied=False,
            category="appetizers",
            force=True,
        )
        self.assertEqual(draft2, draft)


if __name__ == "__main__":
    unittest.main()
