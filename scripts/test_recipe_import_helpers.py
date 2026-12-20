################################################################################
#
# test_recipe_import_helpers.py
# ----------------
# Unit tests for deterministic recipe import helpers
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 13 Dec 2026
# @version 0.1.0
#
################################################################################

import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch


def _load_helpers():
    spec = importlib.util.spec_from_file_location(
        "recipe_import_helpers", "scripts/recipe_import_helpers.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestRecipeImportHelpers(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    @patch("subprocess.run")
    def test_fetch_issue_metadata_full(self, mock_run):
        helpers = _load_helpers()
        payload = {
            "title": "Applied Kitchen Corn Salad",
            "body": (
                "Source: https://example.com/corn-salad.\n"
                "Bake-off: https://www.thepancakeprincess.com/best-corn/\n"
                "![img](https://github.com/user-attachments/assets/abc-123)\n"
                "- [X] Generate hero image\n"
            ),
            "labels": [{"name": "new recipe"}, {"name": "enhancement"}],
        }
        mock_res = MagicMock(stdout=json.dumps(payload), returncode=0)
        mock_run.return_value = mock_res

        meta = helpers.fetch_issue_metadata("42")
        self.assertEqual(meta["issue"], "42")
        self.assertEqual(meta["title"], "Applied Kitchen Corn Salad")
        self.assertEqual(meta["recipe_url"], "https://example.com/corn-salad")
        self.assertEqual(
            meta["pancake_princess_url"],
            "https://www.thepancakeprincess.com/best-corn/",
        )
        self.assertEqual(
            meta["attachments"],
            ["https://github.com/user-attachments/assets/abc-123"],
        )
        self.assertTrue(meta["hero_image_requested"])
        self.assertTrue(meta["is_applied_kitchen"])
        self.assertEqual(meta["labels"], ["new recipe", "enhancement"])

    @patch("subprocess.run")
    def test_fetch_issue_metadata_pancake_princess_only(self, mock_run):
        helpers = _load_helpers()
        payload = {
            "title": "Bake-off winner",
            "body": "https://www.thepancakeprincess.com/best-roll/",
            "labels": [],
        }
        mock_run.return_value = MagicMock(
            stdout=json.dumps(payload), returncode=0
        )

        meta = helpers.fetch_issue_metadata(99)
        self.assertEqual(
            meta["recipe_url"],
            "https://www.thepancakeprincess.com/best-roll/",
        )
        self.assertIsNone(meta["pancake_princess_url"])
        self.assertFalse(meta["hero_image_requested"])
        self.assertFalse(meta["is_applied_kitchen"])

    @patch("subprocess.run")
    def test_fetch_issue_metadata_youtube_id_fallback(self, mock_run):
        helpers = _load_helpers()
        payload = {
            "title": "YT recipe",
            "body": "Video ID: dQw4w9WgXcQ",
            "labels": [],
        }
        mock_run.return_value = MagicMock(
            stdout=json.dumps(payload), returncode=0
        )

        meta = helpers.fetch_issue_metadata(100)
        self.assertEqual(meta["recipe_url"], "dQw4w9WgXcQ")

    def test_normalize_cook_yaml_frontmatter(self):
        helpers = _load_helpers()
        cook_path = os.path.join(self.test_dir, "Spicy Dish.cook")
        with open(cook_path, "w", encoding="utf-8") as f:
            f.write(
                "---\n"
                "title: Spicy Dish\n"
                "source: Applied Kitchen\n"
                "tags:\n"
                "  - main\n"
                "  - vegetarian\n"
                "---\n\n"
                "Add @terasi{1/2%tsp}, @shrimp paste{1%tsp}, "
                "@belacan{1%tsp}, and @sambal ulek{1%Tbsp}.\n"
            )

        changes = helpers.normalize_cook_file(cook_path)
        self.assertEqual(
            changes,
            [
                "terasi->vegetarian terasi",
                "sambal ulek->sambal oelek",
                "tag:applied-kitchen",
            ],
        )
        with open(cook_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertEqual(content.count("@vegetarian terasi{"), 3)
        self.assertIn("@sambal oelek{1%Tbsp}", content)
        self.assertIn("  - applied-kitchen\n", content)

        # Idempotent on second call
        self.assertEqual(helpers.normalize_cook_file(cook_path), [])

    def test_normalize_cook_metadata_headers_and_self_skip(self):
        helpers = _load_helpers()
        header_cook = os.path.join(self.test_dir, "Hash.cook")
        with open(header_cook, "w", encoding="utf-8") as f:
            f.write(
                ">> source: Applied Kitchen\n"
                ">> tags: breakfast, vegetarian\n\n"
                "Cook @potatoes{2}.\n"
            )
        changes = helpers.normalize_cook_file(header_cook)
        self.assertEqual(changes, ["tag:applied-kitchen"])
        with open(header_cook, "r", encoding="utf-8") as f:
            self.assertIn("applied-kitchen", f.read())

        self_terasi = os.path.join(self.test_dir, "Vegetarian Terasi.cook")
        with open(self_terasi, "w", encoding="utf-8") as f:
            f.write("Simulates @terasi{1%tsp}.\n")
        self.assertEqual(helpers.normalize_cook_file(self_terasi), [])

    def test_postprocess_markdown_links_and_idempotency(self):
        helpers = _load_helpers()
        nested = os.path.join(self.test_dir, "docs", "sides", "potatoes")
        os.makedirs(nested, exist_ok=True)
        md_path = os.path.join(nested, "dish.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(
                "---\n"
                "tags:\n"
                "  - side\n"
                "---\n\n"
                "# Dish\n\n"
                "## :salt: Ingredients\n\n"
                "- 1/2 tsp terasi\n"
                "- 1 Tbsp sambal ulek\n"
                "- 1 tsp [Sambal Oelek]"
                "(../../sauces-and-dressings/gravy-and-savory-sauces/"
                "sambal-oelek.md)\n\n"
                "## :pencil: Instructions\n\n"
                "1. Stir in vegetarian terasi and sambal oelek; "
                "ignore `terasi`.\n"
            )

        orig_cwd = os.getcwd()
        try:
            os.chdir(self.test_dir)
            rel_md = os.path.relpath(md_path, self.test_dir)
            changes = helpers.postprocess_markdown(rel_md)
            self.assertEqual(
                changes, ["link:vegetarian-terasi", "link:sambal-oelek"]
            )
            with open(rel_md, "r", encoding="utf-8") as f:
                text = f.read()
            self.assertIn(
                "[Vegetarian Terasi](../../ingredients/vegetarian-terasi.md)",
                text,
            )
            self.assertIn(
                "[Sambal Oelek](../../sauces-and-dressings/"
                "gravy-and-savory-sauces/sambal-oelek.md)",
                text,
            )
            self.assertIn("ignore `terasi`.", text)
            # Second call is a no-op
            self.assertEqual(helpers.postprocess_markdown(rel_md), [])
        finally:
            os.chdir(orig_cwd)

    def test_postprocess_markdown_pancake_princess_and_applied_kitchen(self):
        helpers = _load_helpers()
        docs_dir = os.path.join(self.test_dir, "docs", "breads")
        os.makedirs(docs_dir, exist_ok=True)
        md_path = os.path.join(docs_dir, "rolls.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(
                "---\n"
                "tags:\n"
                "  - bread\n"
                "---\n\n"
                "# Rolls\n\n"
                "## :link: Source\n\n"
                "- [King Arthur](https://www.kingarthurbaking.com/rolls)\n\n"
                "[1]: <../assets/images/rolls.webp>\n"
            )

        pp_url = "https://www.thepancakeprincess.com/best-roll-bake-off/"
        changes = helpers.postprocess_markdown(
            md_path, pancake_princess_url=pp_url, is_applied_kitchen=True
        )
        self.assertEqual(
            changes, ["source:pancake-princess", "tag:applied-kitchen"]
        )
        with open(md_path, "r", encoding="utf-8") as f:
            out = f.read()
        self.assertIn(f"- [The Pancake Princess]({pp_url})\n\n[1]:", out)
        self.assertIn("  - applied-kitchen\n", out)
        self.assertEqual(
            helpers.postprocess_markdown(
                md_path, pancake_princess_url=pp_url, is_applied_kitchen=True
            ),
            [],
        )

    @patch("subprocess.run")
    def test_fetch_issue_metadata_image_issue_no_false_youtube_id(
        self, mock_run
    ):
        helpers = _load_helpers()
        payload = {
            "title": "[Recipe]: Cream Cheese Spritz Cookies",
            "body": (
                "### Recipe Name\n\nCream Cheese Spritz Cookies\n\n"
                "### Recipe Image\n\n"
                '<img src="https://github.com/user-attachments/assets/'
                '29f5b5b3-a43e-4de2-b796-e88cce7f6bb3" />\n\n'
                "Ingredients, All-purpose flour, and tablespoons.\n"
                "-----------\n"
                "- [x] Generate hero image\n"
            ),
            "labels": [{"name": "new recipe"}],
        }
        mock_run.return_value = MagicMock(
            stdout=json.dumps(payload), returncode=0
        )

        meta = helpers.fetch_issue_metadata(1514)
        self.assertIsNone(meta["recipe_url"])
        self.assertNotIn("body", meta)
        self.assertEqual(
            meta["attachments"],
            [
                "https://github.com/user-attachments/assets/"
                "29f5b5b3-a43e-4de2-b796-e88cce7f6bb3"
            ],
        )
        self.assertTrue(meta["hero_image_requested"])

    @patch("subprocess.run")
    def test_fetch_issue_metadata_include_body_and_extractors(self, mock_run):
        helpers = _load_helpers()
        body = (
            "### Recipe Name\n\nApple / Cider Tart\n\n"
            "### Source URL (Optional)\n\nOXO Test Kitchen\n\n"
            "### Transcription / Notes (Optional)\n\n_No response_\n"
        )
        payload = {
            "title": "[Recipe]: Fallback Title",
            "body": body,
            "labels": [],
        }
        mock_run.return_value = MagicMock(
            stdout=json.dumps(payload), returncode=0
        )

        meta = helpers.fetch_issue_metadata(77, include_body=True)
        self.assertEqual(meta["body"], body)
        self.assertEqual(
            helpers.extract_issue_section(
                body, r"Source URL(?:\s*\(Optional\))?"
            ),
            "OXO Test Kitchen",
        )
        self.assertEqual(
            helpers.extract_issue_section(
                body, r"Transcription / Notes(?:\s*\(Optional\))?"
            ),
            "",
        )
        self.assertEqual(
            helpers.extract_recipe_name_from_issue(
                payload["title"], body, "77"
            ),
            "Apple - Cider Tart",
        )
        self.assertEqual(
            helpers.extract_recipe_name_from_issue(
                "[Recipe]: Lemon Bars?", "", "77"
            ),
            "Lemon Bars",
        )

    def test_normalize_cook_cashew_cream_and_self_skip(self):
        helpers = _load_helpers()
        cook_path = os.path.join(self.test_dir, "Tomato Soup.cook")
        with open(cook_path, "w", encoding="utf-8") as f:
            f.write("Top with @cashew cream{1/2%cup}.\n")

        changes = helpers.normalize_cook_file(cook_path)
        self.assertEqual(changes, ["cashew cream->cashew crema"])
        with open(cook_path, "r", encoding="utf-8") as f:
            self.assertIn("@cashew crema{1/2%cup}", f.read())

        # Idempotent on second call
        self.assertEqual(helpers.normalize_cook_file(cook_path), [])

        self_cashew = os.path.join(self.test_dir, "Cashew Crema.cook")
        with open(self_cashew, "w", encoding="utf-8") as f:
            f.write("Alias for @cashew cream{1/2%cup}.\n")
        self.assertEqual(helpers.normalize_cook_file(self_cashew), [])

    def test_postprocess_markdown_cashew_cream_and_inline_skip(self):
        helpers = _load_helpers()
        soup_dir = os.path.join(self.test_dir, "docs", "soups-and-stews")
        main_dir = os.path.join(self.test_dir, "docs", "main")
        self_dir = os.path.join(
            self.test_dir,
            "docs",
            "sauces-and-dressings",
            "dips-and-spreads",
        )
        os.makedirs(soup_dir, exist_ok=True)
        os.makedirs(main_dir, exist_ok=True)
        os.makedirs(self_dir, exist_ok=True)

        soup_md = os.path.join(soup_dir, "soup.md")
        with open(soup_md, "w", encoding="utf-8") as f:
            f.write(
                "---\n"
                "tags:\n"
                "  - soup\n"
                "---\n\n"
                "# Soup\n\n"
                "Puree in a blender and top with cashew cream.\n"
            )

        inline_md = os.path.join(main_dir, "stroganoff.md")
        with open(inline_md, "w", encoding="utf-8") as f:
            f.write(
                "---\n"
                "tags:\n"
                "  - main\n"
                "---\n\n"
                "# Stroganoff\n\n"
                "Blend raw cashews in a blender to make cashew cream.\n"
            )

        self_md = os.path.join(self_dir, "cashew-crema.md")
        with open(self_md, "w", encoding="utf-8") as f:
            f.write(
                "---\n"
                "tags:\n"
                "  - dip\n"
                "---\n\n"
                "# Cashew Crema\n\n"
                "If the cashew cream is grainy, strain it.\n"
            )

        orig_cwd = os.getcwd()
        try:
            os.chdir(self.test_dir)
            rel_soup = os.path.relpath(soup_md, self.test_dir)
            changes = helpers.postprocess_markdown(rel_soup)
            self.assertEqual(changes, ["link:cashew-crema"])
            with open(rel_soup, "r", encoding="utf-8") as f:
                self.assertIn(
                    "[Cashew Crema]"
                    "(../sauces-and-dressings/dips-and-spreads/"
                    "cashew-crema.md)",
                    f.read(),
                )
            self.assertEqual(helpers.postprocess_markdown(rel_soup), [])

            rel_inline = os.path.relpath(inline_md, self.test_dir)
            self.assertEqual(helpers.postprocess_markdown(rel_inline), [])
            with open(rel_inline, "r", encoding="utf-8") as f:
                self.assertNotIn("cashew-crema.md", f.read())

            rel_self = os.path.relpath(self_md, self.test_dir)
            self.assertEqual(helpers.postprocess_markdown(rel_self), [])
        finally:
            os.chdir(orig_cwd)


if __name__ == "__main__":
    unittest.main()
