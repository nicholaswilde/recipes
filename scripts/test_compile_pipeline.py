################################################################################
#
# test_compile_pipeline.py
# ----------------
# Tests for cook-docs compile pipeline (weights sync, enrichment, webp, nav, merge, doctor)
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 15 Nov 2026
# @version 0.3.0
#
################################################################################

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sync_weights = _load_module("sync_weights_yaml", "scripts/sync_weights_yaml.py")


class TestCookDocsCompilePipeline(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.cook_root = Path(self.tmp_dir) / "cook"
        self.docs_root = Path(self.tmp_dir) / "docs"
        self.assets_dir = self.docs_root / "assets" / "images"
        self.cook_root.mkdir(parents=True)
        self.docs_root.mkdir(parents=True)
        shutil.copy("cook/recipe.md.gotmpl", self.cook_root / "recipe.md.gotmpl")

    def tearDown(self):
        shutil.rmtree(self.tmp_dir)

    def _run_cook_docs(self, *extra_args, nav_file=""):
        cmd = [
            "cook-docs",
            "-C",
            ".cookdocs.toml",
            "-c",
            str(self.cook_root),
            "-o",
            str(self.docs_root),
            "--assets-dir",
            str(self.assets_dir),
            *(["--nav-file", str(nav_file)] if nav_file else ["--no-nav-sync"]),
            *extra_args,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(
            res.returncode,
            0,
            f"cook-docs failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        return res

    def test_weights_yaml_in_sync_with_measuring_md(self):
        data = sync_weights.build_weights_data(Path("docs/reference/measuring.md"))
        weights = data["weights"]
        self.assertIn("baking powder", weights)
        self.assertIn("basil pesto", weights)
        self.assertIn("all-purpose flour", weights)
        self.assertIn("whole milk", weights)
        self.assertIn("basil", data["exclude_small_units"])
        self.assertIn("cinnamon", data["exclude_small_units"])
        self.assertIn("ginger", data["exclude_small_units"])
        self.assertIn("pesto", data["exclude_small_units_except"])
        self.assertIn("sugar", data["exclude_small_units_except"])
        self.assertIn("crystallized", data["exclude_small_units_except"])
        self.assertIn("evaporated milk", weights["milk (evaporated)"]["aliases"])
        cream_aliases = weights["cream (heavy cream, light cream, or half-and-half)"]["aliases"]
        self.assertIn("heavy cream", cream_aliases)
        self.assertIn("whipping cream", cream_aliases)
        self.assertIn("half-and-half", cream_aliases)

    def test_enrichment_weights_emojis_step_links_and_title_emoji(self):
        ing_dir = self.cook_root / "ingredients"
        main_dir = self.cook_root / "main"
        ing_dir.mkdir()
        main_dir.mkdir()

        (ing_dir / "Rice Flour.cook").write_text(
            "---\nsource: https://example.com\n---\nGrind @rice{1%cup}.\n",
            encoding="utf-8",
        )
        recipe = main_dir / "Weight Test Soup.cook"
        recipe.write_text(
            """---
serves: 4
source: https://example.com
---

Mix @baking powder{1%tsp}, @basil pesto{2%Tbsp}, @fresh basil{2%Tbsp}, @cinnamon sugar{1%tsp}, @ground cinnamon{1%tsp}, @crystallized ginger{1%Tbsp}, @butter{1/2%cup}, @all-purpose flour{1 1/2%cups}, @honey{1%Tbsp}, @kosher salt{1%tsp}, @ground cumin{1%tsp}, @cream cheese{8%oz}, @low-sodium chicken or vegetable stock{6%cups}, @whole black peppercorns{1%tsp}, @fennel seeds{1%tsp}, @whole milk{1%cup}, @rice flour{1/4%cup}, @agave{0.25 to 0.5%cup}, @salt{pinch}, @neutral oil{}, @instant lemon pudding mix{3.4%oz}, @russet potatoes{1.5%lbs}, @agave syrup{4%fl oz}, @vodka{2%fl oz}, @evaporated milk{12%fl oz}, @heavy cream{4%fl oz}, and @dark chocolate{100%g} in a #saucepan{} and #large bowl{}.
""",
            encoding="utf-8",
        )

        self._run_cook_docs(str(recipe))
        out = (self.docs_root / "main" / "weight-test-soup.md").read_text(encoding="utf-8")

        # Native titleEmoji resolution from .cookdocs.toml [emoji.titles]
        self.assertIn("# :stew: Weight Test Soup", out)
        # Weight guard (exclude_small_units + exclude_small_units_except)
        self.assertIn("- :chestnut: 1 tsp (4 g) baking powder", out)
        self.assertIn("- :herb: 2 tbsp (28 g) basil pesto", out)
        self.assertIn("- :herb: 2 tbsp fresh basil", out)
        self.assertIn("- :candy: 1 tsp (4 g) cinnamon sugar", out)
        self.assertIn("- :chestnut: 1 tsp ground cinnamon", out)
        self.assertIn("1 tbsp (12 g) crystallized ginger", out)
        self.assertIn("- :butter: 1/2 cup (113 g) butter", out)
        self.assertIn("- :bread: 1 1/2 cups (180 g) all-purpose flour", out)
        self.assertIn("- :honey_pot: 1 tbsp (21 g) honey", out)
        self.assertIn("- :salt: 1 tsp kosher salt", out)
        self.assertIn("- :chestnut: 1 tsp ground cumin", out)
        self.assertIn("- :cheese: 8 oz (227 g) cream cheese", out)
        # Imperial mass conversion (cook-docs#89): unmapped oz/lbs -> g; fl oz stays volumetric; g/kg unchanged
        self.assertIn("3.4 oz (96 g) instant lemon pudding mix", out)
        self.assertIn("1.5 lbs (680 g) russet potatoes", out)
        self.assertIn("4 fl oz (168 g) agave syrup", out)
        self.assertIn("- :tangerine: 2 fl oz vodka", out)
        self.assertNotIn(":tangerine: 2 fl oz (", out)
        self.assertIn("12 fl oz (339 g) evaporated milk", out)
        self.assertIn("4 fl oz (114 g) heavy cream", out)
        self.assertIn("100 g dark chocolate", out)
        self.assertNotIn("100 g (", out)
        self.assertIn("- :stew: 6 cups low-sodium chicken or vegetable stock", out)
        self.assertIn("- :hot_pepper: 1 tsp whole black peppercorns", out)
        self.assertIn("- :herb: 1 tsp fennel seeds", out)
        self.assertIn("- :glass_of_milk: 1 cup (227 g) whole milk", out)
        self.assertIn("- :bread: 1/4 cup (36 g) [rice flour](../ingredients/rice-flour.md)", out)
        # Built-in cook.ingredients formatting for text & bare items
        self.assertIn("- :apple: 0.25 to 0.5 cup agave", out)
        self.assertIn("- :salt: salt (pinch)", out)
        self.assertIn("- :avocado: neutral oil", out)
        self.assertIn("- :shallow_pan_of_food: saucepan", out)
        self.assertIn("- :bowl_with_spoon: large bowl", out)
        # link_in_steps cross-links inside Step directions
        self.assertIn("[rice flour](../ingredients/rice-flour.md), agave", out)

    def test_category_tags_webp_conversion_and_nav_sync(self):
        pesto_dir = self.cook_root / "sauces-and-dressings" / "gravy-and-savory-sauces" / "pesto"
        butter_dir = self.cook_root / "ingredients" / "butter"
        pesto_dir.mkdir(parents=True)
        butter_dir.mkdir(parents=True)

        pesto = pesto_dir / "Zzz Herb Pesto.cook"
        pesto.write_text(
            "---\nsource: https://example.com/pesto\nserves: 4\ntags:\n  - summer\n---\nBlend @olive oil{1/2%cup}.\n",
            encoding="utf-8",
        )
        Image.new("RGB", (16, 16), (40, 140, 60)).save(pesto_dir / "Zzz Herb Pesto.jpg", "JPEG")

        butter = butter_dir / "Zzz Compound Blend.cook"
        butter.write_text(
            "---\nsource: https://example.com/butter\nserves: 8\n---\nWhip @butter{1%cup}.\n",
            encoding="utf-8",
        )
        Image.new("RGBA", (16, 16), (255, 220, 100, 255)).save(
            butter_dir / "Zzz Compound Blend.png", "PNG"
        )

        tmp_nav = Path(self.tmp_dir) / "zensical.toml"
        shutil.copy("zensical.toml", tmp_nav)

        self._run_cook_docs(str(pesto), str(butter), nav_file=tmp_nav)

        pesto_md = (
            self.docs_root
            / "sauces-and-dressings"
            / "gravy-and-savory-sauces"
            / "pesto"
            / "zzz-herb-pesto.md"
        ).read_text(encoding="utf-8")
        # Category tags merged with frontmatter tags
        self.assertIn("  - sauce", pesto_md)
        self.assertIn("  - pesto", pesto_md)
        self.assertIn("  - summer", pesto_md)
        # Native JPEG -> WebP conversion via convert_images = "webp"
        self.assertIn("hero: assets/images/zzz-herb-pesto.webp", pesto_md)
        self.assertIn("[1]: <../../../assets/images/zzz-herb-pesto.webp>", pesto_md)
        self.assertTrue((self.assets_dir / "zzz-herb-pesto.webp").is_file())
        self.assertFalse((self.assets_dir / "zzz-herb-pesto.jpg").exists())
        # Empty cookware heading omitted natively
        self.assertNotIn("## :cooking: Cookware", pesto_md)

        butter_md = (
            self.docs_root / "ingredients" / "butter" / "zzz-compound-blend.md"
        ).read_text(encoding="utf-8")
        # Category fallback titleEmoji from [emoji.categories] ("ingredients/butter" = "butter")
        self.assertIn("# :butter: Zzz Compound Blend", butter_md)
        self.assertIn("  - butter", butter_md)
        self.assertIn("  - ingredient", butter_md)
        # PNG preserved untouched
        self.assertIn("hero: assets/images/zzz-compound-blend.png", butter_md)
        self.assertTrue((self.assets_dir / "zzz-compound-blend.png").is_file())

        # Nav file updated cleanly for both flattened & nested sections
        nav_text = tmp_nav.read_text(encoding="utf-8")
        self.assertIn(
            '{ "Zzz Herb Pesto" = "sauces-and-dressings/gravy-and-savory-sauces/pesto/zzz-herb-pesto.md" }',
            nav_text,
        )
        self.assertIn(
            '{ "Zzz Compound Blend" = "ingredients/butter/zzz-compound-blend.md" }',
            nav_text,
        )

    def test_doctor_only_ignored_ingredients(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        bad = main_dir / "Spray Test.cook"
        bad.write_text(
            "---\nsource: https://example.com\n---\nCoat pan with @nonstick baking spray{}.\n",
            encoding="utf-8",
        )
        res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "doctor",
                "--only",
                "ignored",
                "--strict",
                str(bad),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("nonstick baking spray", res.stdout + res.stderr)

    def test_merge_preserves_manual_edits_while_updating_cook_content(self):
        breads_cook = self.cook_root / "breads"
        breads_docs = self.docs_root / "breads"
        breads_cook.mkdir()
        breads_docs.mkdir()

        existing = """---
comments: true
tags:
  - bread
  - favorite
hero: assets/images/custom-bread.webp
---

# :baguette_bread: Custom Bread

![Custom Bread][1]{ loading=lazy }

| :fork_and_knife_with_plate: Serves | :timer_clock: Total Time |
|:----------------------------------:|:-----------------------: |
| 2 loaves | 1 hour |

## :salt: Ingredients

- :bread: 2 cups (240 g) all-purpose flour

## :cooking: Cookware

- :bowl_with_spoon: 1 large bowl

## :pencil: Instructions

### Step 1

Mix old flour.

!!! tip

    Let the dough rest for extra flavor.

## :zap: Variations

Add sesame seeds on top.[^1]

## :link: Source

- [King Arthur Baking](https://www.kingarthurbaking.com/example)

## :link: References

- [Pancake Princess](https://www.thepancakeprincess.com/example)

[1]: <../assets/images/custom-bread.webp>
[^1]:
    Toast seeds lightly first.
"""
        md_path = breads_docs / "custom-bread.md"
        md_path.write_text(existing, encoding="utf-8")

        cook_path = breads_cook / "Custom Bread.cook"
        cook_path.write_text(
            """---
serves: 3 loaves
total time: 2 hours
source: https://www.kingarthurbaking.com/example
tags:
  - bread
  - sourdough
---

Mix @all-purpose flour{3%cups} and @salt{1%tsp} in a #large bowl{}.
""",
            encoding="utf-8",
        )

        self._run_cook_docs(str(cook_path))
        merged = md_path.read_text(encoding="utf-8")

        # Updated .cook fields & ingredients applied
        self.assertIn("serves: 3 loaves", merged)
        self.assertIn("- :bread: 3 cups (360 g) all-purpose flour", merged)
        self.assertIn("- :salt: 1 tsp salt", merged)
        self.assertIn("Mix all-purpose flour and salt in a large bowl.", merged)

        # Preserved manual edits
        self.assertIn("- favorite", merged)
        self.assertIn("- sourdough", merged)
        self.assertIn("hero: assets/images/custom-bread.webp", merged)
        self.assertIn("# :bread: Custom Bread", merged)
        self.assertIn("![Custom Bread][1]{ loading=lazy }", merged)
        self.assertIn("[1]: <../assets/images/custom-bread.webp>", merged)
        self.assertIn("!!! tip", merged)
        self.assertIn("Let the dough rest for extra flavor.", merged)
        self.assertIn("## :zap: Variations", merged)
        self.assertIn("## :link: References", merged)
        self.assertIn("- [King Arthur Baking](https://www.kingarthurbaking.com/example)", merged)
        self.assertNotIn("<https://www.kingarthurbaking.com/example>", merged)
        self.assertIn("[^1]:", merged)

    def test_merge_preserves_manual_tabs_when_compiled_has_none(self):
        pie_cook = self.cook_root / "desserts" / "pie"
        pie_docs = self.docs_root / "desserts" / "pie"
        pie_cook.mkdir(parents=True)
        pie_docs.mkdir(parents=True)

        existing = """---
comments: true
---

# :pie: Apple Pie

## :salt: Ingredients

=== "9 Inch"

    - :apple: 4 cups apples

=== "10 Inch"

    - :apple: 6 cups apples

## :pencil: Instructions

### Step 1

Bake pie.
"""
        md_path = pie_docs / "apple-pie.md"
        md_path.write_text(existing, encoding="utf-8")

        cook_path = pie_cook / "Apple Pie.cook"
        cook_path.write_text("Bake @apples{4%cups} thoroughly.\n", encoding="utf-8")

        self._run_cook_docs(str(cook_path))
        merged = md_path.read_text(encoding="utf-8")
        self.assertIn('=== "9 Inch"', merged)
        self.assertIn('=== "10 Inch"', merged)
        self.assertIn("Bake apples thoroughly.", merged)

    def test_cooklang_sections_notes_prep_notes_and_timer_ranges(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        recipe = main_dir / "Section Note Test.cook"
        recipe.write_text(
            """---
serves: 4
source: https://example.com/sections
---

> Make ahead and chill overnight.

== Batter ==

Cream @unsalted butter{1%cup}(softened) and bake for ~{3-5%minutes}.

== Glaze ==

Brush with @honey{2%Tbsp}.
""",
            encoding="utf-8",
        )

        self._run_cook_docs(str(recipe))
        out = (self.docs_root / "main" / "section-note-test.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("### Batter", out)
        self.assertIn("#### Step 1", out)
        self.assertIn("### Glaze", out)
        self.assertIn("softened", out)
        self.assertIn("3-5 minutes", out)
        self.assertIn("!!! note", out)
        self.assertIn("Make ahead and chill overnight.", out)
        self.assertNotIn("## :memo: Notes", out)

    def test_doctor_emojis_json_structured_details(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        recipe = main_dir / "Emoji Details Test.cook"
        recipe.write_text(
            """---
source: https://example.com
---

Stir @mystery spice (optional){1%tsp} in a #magic vessel{}.
""",
            encoding="utf-8",
        )
        res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "doctor",
                "--only",
                "emojis",
                "--json",
                str(recipe),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        report = json.loads(res.stdout)
        emoji_checks = [
            c for c in report["checks"] if c["category"] == "recipe_emojis"
        ]
        self.assertEqual(len(emoji_checks), 1)
        details = emoji_checks[0]["details"]
        self.assertIn("mystery spice (optional)", details["unmapped_ingredients"])
        self.assertIn("magic vessel", details["unmapped_cookware"])

    def test_doctor_ignore_deprecated_and_strict_only_ignored(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        legacy = main_dir / "Legacy Meta.cook"
        legacy.write_text(
            ">> source: https://example.com\n>> serves: 2\n\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        ok_res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "doctor",
                "--only",
                "syntax,ignored",
                "--ignore-rule",
                "deprecated_metadata_syntax",
                "--strict-only",
                "ignored",
                str(legacy),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stdout + ok_res.stderr)

        bad = main_dir / "Legacy Spray.cook"
        bad.write_text(
            ">> source: https://example.com\n\nCoat with @nonstick baking spray{}.\n",
            encoding="utf-8",
        )
        bad_res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "doctor",
                "--only",
                "syntax,ignored",
                "--ignore-rule",
                "deprecated_metadata_syntax",
                "--strict-only",
                "ignored",
                str(bad),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(bad_res.returncode, 0)
        self.assertIn("nonstick baking spray", bad_res.stdout + bad_res.stderr)

    def test_doctor_nav_broken_and_prune_nav(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        recipe = main_dir / "Good Dish.cook"
        recipe.write_text(
            "---\nsource: https://example.com\n---\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        nav_path = self.docs_root.parent / "zensical.toml"
        nav_path.write_text(
            '[project]\ndocs_dir = "docs"\n\n'
            '[[project.nav]]\nMain = [\n'
            '  { "Ghost Dish" = "main/ghost-dish.md" },\n'
            ']\n',
            encoding="utf-8",
        )

        self._run_cook_docs(str(recipe), nav_file=nav_path)

        audit = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--nav-file",
                str(nav_path),
                "doctor",
                "--only",
                "nav",
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        report = json.loads(audit.stdout)
        broken = [
            c
            for c in report["checks"]
            if c.get("category") == "nav"
            and (c.get("details") or {}).get("kind") == "broken"
        ]
        self.assertEqual(len(broken), 1)
        self.assertEqual(broken[0]["details"]["rel_path"], "main/ghost-dish.md")

        self._run_cook_docs("--prune-nav", str(recipe), nav_file=nav_path)
        nav_after = nav_path.read_text(encoding="utf-8")
        self.assertNotIn("main/ghost-dish.md", nav_after)
        self.assertIn("main/good-dish.md", nav_after)

    def test_jsonify_json_array_single_recipe(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        recipe = main_dir / "Array Test.cook"
        recipe.write_text(
            "---\nsource: https://example.com\n---\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "--jsonify",
                "--json-array",
                str(recipe),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(res.stdout)
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["Ingredients"][0]["Name"], "salt")

    def test_truncated_jpeg_native_recovery(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        recipe = main_dir / "Truncated Hero.cook"
        jpg = main_dir / "Truncated Hero.jpg"
        recipe.write_text(
            "---\nsource: https://example.com\n---\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        Image.effect_noise((128, 128), 64).convert("RGB").save(jpg, "JPEG")
        raw = jpg.read_bytes()
        jpg.write_bytes(raw[: len(raw) * 2 // 3])

        self._run_cook_docs(str(recipe))
        self.assertTrue((self.assets_dir / "truncated-hero.webp").is_file())
        self.assertFalse((self.assets_dir / "truncated-hero.jpg").exists())
        out = (self.docs_root / "main" / "truncated-hero.md").read_text(encoding="utf-8")
        self.assertIn("hero: assets/images/truncated-hero.webp", out)

    def test_ingredient_aliases_cross_linking(self):
        ing_dir = self.cook_root / "ingredients"
        sauc_dir = self.cook_root / "sauces-and-dressings"
        gravy_dir = sauc_dir / "gravy-and-savory-sauces"
        dips_dir = sauc_dir / "dips-and-spreads"
        main_dir = self.cook_root / "main"
        for d in (ing_dir, gravy_dir, dips_dir, main_dir):
            d.mkdir(parents=True)

        (ing_dir / "Vegetarian Terasi.cook").write_text(
            "---\nsource: https://example.com\n---\nMix @miso{1%tbsp}.\n",
            encoding="utf-8",
        )
        (gravy_dir / "Sambal Oelek.cook").write_text(
            "---\nsource: https://example.com\n---\nBlend @red chiles{4}.\n",
            encoding="utf-8",
        )
        (dips_dir / "Cashew Crema.cook").write_text(
            "---\nsource: https://example.com\n---\nBlend @cashews{1%cup}.\n",
            encoding="utf-8",
        )
        recipe = main_dir / "Alias Curry.cook"
        recipe.write_text(
            "---\nsource: https://example.com\n---\n"
            "Stir @shrimp paste{1%tsp}, @sambal ulek{1%Tbsp}, and @cashew cream{2%Tbsp}.\n",
            encoding="utf-8",
        )

        self._run_cook_docs(str(recipe))
        out = (self.docs_root / "main" / "alias-curry.md").read_text(encoding="utf-8")
        self.assertIn("[Vegetarian Terasi](../ingredients/vegetarian-terasi.md)", out)
        self.assertIn(
            "[Sambal Oelek](../sauces-and-dressings/gravy-and-savory-sauces/sambal-oelek.md)",
            out,
        )
        self.assertIn(
            "[Cashew Crema](../sauces-and-dressings/dips-and-spreads/cashew-crema.md)",
            out,
        )

        # Verify alias inherits canonical recipe's emoji when alias has no own entry
        emoji_path = self.docs_root.parent / "emoji.yaml"
        emoji_path.write_text(
            "emoji:\n  ingredients:\n    - herb:\n        - vegetarian terasi\n  cookware: []\n",
            encoding="utf-8",
        )
        inherit_recipe = main_dir / "Emoji Inherit.cook"
        inherit_recipe.write_text(
            "---\nsource: https://example.com\n---\nStir @shrimp paste{1%tsp}.\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--emoji-file",
                str(emoji_path),
                "--no-nav-sync",
                str(inherit_recipe),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        inherit_out = (self.docs_root / "main" / "emoji-inherit.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "- :herb: 1 tsp [Vegetarian Terasi](../ingredients/vegetarian-terasi.md)",
            inherit_out,
        )

    def test_nav_subcommand_dedupe_prune_and_audit(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        (main_dir / "Good Dish.cook").write_text(
            "---\nsource: https://example.com\n---\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        (main_dir / "Unlisted Dish.cook").write_text(
            "---\nsource: https://example.com\n---\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        (self.docs_root / "main").mkdir(parents=True)
        (self.docs_root / "main" / "good-dish.md").write_text("# Good Dish\n", encoding="utf-8")

        nav_path = self.docs_root.parent / "zensical.toml"
        nav_path.write_text(
            '[project]\ndocs_dir = "docs"\n\n'
            "[[project.nav]]\nMain = [\n"
            '  { "Good Dish" = "main/good-dish.md" },\n'
            '  { "Good Dish" = "main/good-dish.md" },\n'
            '  { "Ghost Dish" = "main/ghost-dish.md" },\n'
            "]\n",
            encoding="utf-8",
        )

        # doctor --only nav ignores nav_missing but fails on nav_broken / nav_duplicate
        strict_res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--nav-file",
                str(nav_path),
                "doctor",
                "--only",
                "nav",
                "--ignore-rule",
                "nav_missing",
                "--strict-only",
                "nav_duplicate",
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(strict_res.returncode, 0)

        # nav audit --ignore-rule / --strict-only fails on duplicate directly
        audit_dup_res = subprocess.run(
            [
                "cook-docs",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--nav-file",
                str(nav_path),
                "nav",
                "audit",
                "--ignore-rule",
                "nav_missing",
                "--strict-only",
                "nav_duplicate",
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(audit_dup_res.returncode, 0)

        # Standalone nav dedupe removes duplicate while keeping valid & ghost
        subprocess.run(
            ["cook-docs", "--nav-file", str(nav_path), "nav", "dedupe"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(nav_path.read_text(encoding="utf-8").count("main/good-dish.md"), 1)

        # Standalone nav prune removes broken ghost entry
        subprocess.run(
            ["cook-docs", "--nav-file", str(nav_path), "nav", "prune"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertNotIn("main/ghost-dish.md", nav_path.read_text(encoding="utf-8"))

        # Standalone nav audit reports 0 broken, 0 duplicate, 1 missing
        audit_res = subprocess.run(
            [
                "cook-docs",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--nav-file",
                str(nav_path),
                "nav",
                "audit",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        audit = json.loads(audit_res.stdout)
        self.assertTrue(audit["healthy"])
        self.assertEqual(len(audit["broken_entries"]), 0)
        self.assertEqual(len(audit["duplicate_entries"]), 0)
        self.assertEqual(len(audit["missing_entries"]), 1)

        # nav audit --ignore-unbacked ignores matching unbacked docs
        notes_dir = self.docs_root / "notes"
        notes_dir.mkdir(parents=True)
        (notes_dir / "scratch.md").write_text("# Scratch\n", encoding="utf-8")
        unbacked_res = subprocess.run(
            [
                "cook-docs",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--nav-file",
                str(nav_path),
                "nav",
                "audit",
                "--ignore-rule",
                "nav_missing",
                "--include-unbacked-docs",
                "--ignore-unbacked",
                "notes/**",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(json.loads(unbacked_res.stdout)["unbacked_docs"], [])

        # doctor --only nav now exits 0 and emits [OK] summary when nav_missing is ignored
        ok_res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--nav-file",
                str(nav_path),
                "doctor",
                "--only",
                "nav",
                "--ignore-rule",
                "nav_missing",
                "--strict-only",
                "nav_duplicate",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stdout + ok_res.stderr)
        self.assertIn("[OK]", ok_res.stdout)
        self.assertIn("Nav integrity valid:", ok_res.stdout)

    def test_nav_sync_skips_uncompiled_and_preserves_curated_titles(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        (main_dir / "Existing Dish.cook").write_text(
            "---\nsource: https://example.com\n---\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        (main_dir / "Uncompiled Dish.cook").write_text(
            "---\nsource: https://example.com\n---\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        docs_main = self.docs_root / "main"
        docs_main.mkdir(parents=True)
        (docs_main / "existing.md").write_text("# Existing Dish\n", encoding="utf-8")

        nav_path = self.docs_root.parent / "zensical.toml"
        nav_path.write_text(
            '[project]\ndocs_dir = "docs"\n\n'
            "[[project.nav]]\nMain = [\n"
            '  { "My Curated Title" = "main/existing.md" },\n'
            "]\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                "cook-docs",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--nav-file",
                str(nav_path),
                "nav",
                "sync",
                "--prune",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        nav_text = nav_path.read_text(encoding="utf-8")
        self.assertIn('"My Curated Title" = "main/existing.md"', nav_text)
        self.assertNotIn("main/existing-dish.md", nav_text)
        self.assertNotIn("main/uncompiled-dish.md", nav_text)

    def test_sum_timers_hour_minute_formatting(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        hm_recipe = main_dir / "Hour Minute.cook"
        hm_recipe.write_text(
            "---\nsource: https://example.com\nserves: 2\n---\n"
            "Simmer ~{1%hour} and rest ~{30%minutes}.\n",
            encoding="utf-8",
        )
        hh_recipe = main_dir / "Two Hours.cook"
        hh_recipe.write_text(
            "---\nsource: https://example.com\nserves: 2\n---\n"
            "Simmer ~{1%hour} and braise ~{1%hour}.\n",
            encoding="utf-8",
        )
        self._run_cook_docs(str(hm_recipe))
        self._run_cook_docs(str(hh_recipe))
        hm_out = (self.docs_root / "main" / "hour-minute.md").read_text(encoding="utf-8")
        hh_out = (self.docs_root / "main" / "two-hours.md").read_text(encoding="utf-8")
        self.assertIn("| 2 | 1 hour 30 minutes |", hm_out)
        self.assertIn("| 2 | 2 hours |", hh_out)

    def test_timer_range_upper_bound_and_quantity_range_grams(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        recipe = main_dir / "Range And Table.cook"
        recipe.write_text(
            "---\nsource: https://example.com\nserves: 4\n---\n"
            "Stir @all-purpose flour{1-2%cups} and bake ~{5-10%minutes}.\n",
            encoding="utf-8",
        )
        self._run_cook_docs(str(recipe))
        md_path = self.docs_root / "main" / "range-and-table.md"
        out = md_path.read_text(encoding="utf-8")
        self.assertIn("| 4 | 10 minutes |", out)
        self.assertIn("- :bread: 1-2 cups (120-240 g) all-purpose flour", out)
        for line in out.splitlines():
            if "|" in line:
                self.assertFalse(line.endswith(" "), f"Trailing space in table line: {line!r}")
        if shutil.which("rumdl"):
            rumdl_res = subprocess.run(
                ["rumdl", "check", str(md_path)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(rumdl_res.returncode, 0, rumdl_res.stdout + rumdl_res.stderr)

    def test_notes_section_merge_no_duplicate_heading(self):
        main_dir = self.cook_root / "main"
        out_dir = self.docs_root / "main"
        main_dir.mkdir()
        out_dir.mkdir(parents=True)
        recipe = main_dir / "Notes Merge.cook"
        md_path = out_dir / "notes-merge.md"
        recipe.write_text(
            "---\nsource: https://example.com\n---\n"
            "> Cook note from source.\n\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        md_path.write_text(
            "---\ncomments: true\ntags:\n  - main\n---\n\n"
            "# :shallow_pan_of_food: Notes Merge\n\n"
            "## Notes\n\n"
            "Manual kitchen note.\n\n"
            "## :link: Source\n\n"
            "- <https://example.com>\n",
            encoding="utf-8",
        )
        self._run_cook_docs("--note-style", "section", str(recipe))
        out = md_path.read_text(encoding="utf-8")
        self.assertEqual(out.count("Notes\n"), 1)
        self.assertIn("Manual kitchen note.", out)
        self.assertIn("Cook note from source.", out)

    def test_doctor_distinct_syntax_rules_and_no_optimize_png(self):
        main_dir = self.cook_root / "main"
        main_dir.mkdir()
        recipe = main_dir / "Syntax Rules.cook"
        recipe.write_text(
            "---\nsource: https://example.com\nservings: 2 loaves\n---\n"
            "Mix @sugar{1.75%} and cook ~~{3%minutes}.\n",
            encoding="utf-8",
        )
        res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "doctor",
                "--only",
                "syntax",
                "--json",
                str(recipe),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        rules = {
            (c.get("details") or {}).get("rule")
            for c in json.loads(res.stdout)["checks"]
            if c.get("category") == "recipe_syntax"
        }
        self.assertIn("unsupported_metadata_value", rules)
        self.assertIn("empty_quantity_unit", rules)
        self.assertIn("invalid_single_word_name", rules)

        # Verify doctor warns with unresolved_ingredient_alias when tmp cook_root lacks canonical recipes
        alias_doc_res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "doctor",
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        alias_rules = {
            (c.get("details") or {}).get("rule")
            for c in json.loads(alias_doc_res.stdout)["checks"]
            if c.get("category") == "ingredient_aliases"
        }
        self.assertIn("unresolved_ingredient_alias", alias_rules)

        # Verify --no-convert-images --no-optimize-png passes --strict with neither cwebp nor oxipng on PATH
        cook_docs_bin = shutil.which("cook-docs")
        self.assertIsNotNone(cook_docs_bin)
        with tempfile.TemporaryDirectory() as bin_dir:
            (Path(bin_dir) / "cook-docs").symlink_to(cook_docs_bin)
            env = {"PATH": bin_dir}
            strict_res = subprocess.run(
                [
                    "cook-docs",
                    "-C",
                    ".cookdocs.toml",
                    "-o",
                    str(self.docs_root),
                    "--no-convert-images",
                    "--no-optimize-png",
                    "doctor",
                    "--strict",
                ],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(strict_res.returncode, 0, strict_res.stdout + strict_res.stderr)

    def test_inline_admonition_callout_prefixes_and_merge_preservation(self):
        main_dir = self.cook_root / "main"
        out_dir = self.docs_root / "main"
        main_dir.mkdir()
        out_dir.mkdir(parents=True)
        recipe = main_dir / "Callout Merge.cook"
        md_path = out_dir / "callout-merge.md"
        recipe.write_text(
            "---\nserves: 2\nsource: https://example.com\n---\n\n"
            "> [!tip] Make ahead\n"
            "> Keeps 3 days refrigerated.\n\n"
            "Mix @salt{1%tsp}.\n\n"
            "> Serve warm.\n\n"
            "Bake ~{10%minutes}.\n",
            encoding="utf-8",
        )
        md_path.write_text(
            "---\ncomments: true\ntags:\n  - main\n---\n\n"
            "# :shallow_pan_of_food: Callout Merge\n\n"
            "## :pencil: Instructions\n\n"
            "### Step 1\n\n"
            "Mix salt.\n\n"
            "!!! tip\n\n"
            "    Manual kitchen tip.\n\n"
            "### Step 2\n\n"
            "Bake 10 minutes.\n",
            encoding="utf-8",
        )
        self._run_cook_docs(str(recipe))
        out = md_path.read_text(encoding="utf-8")
        self.assertIn('!!! tip "Make ahead"', out)
        self.assertIn("Keeps 3 days refrigerated.", out)
        self.assertIn("!!! note", out)
        self.assertIn("Serve warm.", out)
        self.assertIn("Manual kitchen tip.", out)
        self.assertNotIn("## :memo: Notes", out)

    def test_v0103_v0104_cooklang_syntax_and_recipe_references(self):
        sauces_dir = self.cook_root / "sauces-and-dressings"
        sauces_dir.mkdir()
        (sauces_dir / "Tofu Mayonnaise.cook").write_text(
            "---\nserves: 4\nsource: https://example.com/tofu-mayo\n---\n\n"
            "Blend @tofu{1%block}.\n",
            encoding="utf-8",
        )
        recipe = sauces_dir / "Ref Demo.cook"
        recipe.write_text(
            "---\nserves: 4 portions\nsource: https://example.com/ref-demo\n---\n\n"
            "> See [Tofu Mayo](<./Tofu Mayonnaise.cook>) for the base.\n\n"
            "> Unsafe: [Click](javascript:alert(1)).\n\n"
            "Stir @./Tofu Mayonnaise{1%cup}, @?chives{1%tbsp}, and @salt{=1%tsp} "
            "in #bowl|mixing bowl{}(chilled) for ~{2—3%minutes}.\n",
            encoding="utf-8",
        )
        self._run_cook_docs(str(recipe))
        out = (self.docs_root / "sauces-and-dressings" / "ref-demo.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("[Tofu Mayonnaise](tofu-mayonnaise.md)", out)
        self.assertIn("(optional)", out)
        self.assertIn("chilled", out)
        self.assertIn("mixing bowl", out)
        self.assertIn("2-3 minutes", out)
        self.assertIn("[Tofu Mayo](tofu-mayonnaise.md)", out)
        self.assertNotIn("javascript:", out)
        self.assertIn("Unsafe: Click.", out)

        bad_ref = sauces_dir / "Bad Ref.cook"
        bad_ref.write_text(
            "---\nserves: 1\nsource: https://example.com/bad\n---\n\n"
            "Add @./DoesNotExist{1%cup} and @../../../etc/passwd{1%tsp}.\n",
            encoding="utf-8",
        )
        res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "-o",
                str(self.docs_root),
                "--no-convert-images",
                "--no-optimize-png",
                "doctor",
                "--only",
                "references",
                "--json",
                str(bad_ref),
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(res.returncode, 0)
        ref_checks = [
            c
            for c in json.loads(res.stdout)["checks"]
            if c.get("category") == "recipe_references" and c.get("severity") == "error"
        ]
        self.assertEqual(len(ref_checks), 2)

    def test_nav_audit_skips_uncompiled_and_prune_include_index(self):
        main_dir = self.cook_root / "main"
        out_dir = self.docs_root / "main"
        main_dir.mkdir()
        out_dir.mkdir(parents=True)
        (main_dir / "Compiled.cook").write_text(
            "---\nserves: 2\nsource: https://example.com\n---\n\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        (main_dir / "Uncompiled.cook").write_text(
            "---\nserves: 2\nsource: https://example.com\n---\n\nMix @salt{1%tsp}.\n",
            encoding="utf-8",
        )
        (out_dir / "compiled.md").write_text("# Compiled\n", encoding="utf-8")
        index_md = self.docs_root / "index.md"
        index_md.write_text("# Home\n", encoding="utf-8")
        nav_path = Path(self.tmp_dir) / "zensical.toml"
        nav_path.write_text(
            "[project]\n"
            'docs_dir = "docs"\n'
            "[[project.nav]]\n"
            'Home = "index.md"\n'
            "[[project.nav]]\n"
            "Main = [\n"
            '  { "Compiled" = "main/compiled.md" },\n'
            "]\n",
            encoding="utf-8",
        )

        # nav audit --strict passes with an uncompiled .cook file present
        audit_res = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "--nav-file",
                str(nav_path),
                "nav",
                "audit",
                "--docs-dir",
                str(self.docs_root),
                "--strict",
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(audit_res.returncode, 0, audit_res.stdout + audit_res.stderr)
        audit_data = json.loads(audit_res.stdout)
        self.assertTrue(audit_data["healthy"])
        self.assertEqual(audit_data["missing_entries"], [])

        # nav prune preserves broken index.md by default and removes it with --include-index
        index_md.unlink()
        prune_default = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "--nav-file",
                str(nav_path),
                "nav",
                "prune",
                "--docs-dir",
                str(self.docs_root),
                "--dry-run",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        default_data = json.loads(prune_default.stdout)
        self.assertFalse(default_data["modified"])
        self.assertEqual(
            [e["rel_path"] for e in default_data["preserved_broken"]],
            ["index.md"],
        )

        prune_idx = subprocess.run(
            [
                "cook-docs",
                "-C",
                ".cookdocs.toml",
                "-c",
                str(self.cook_root),
                "--nav-file",
                str(nav_path),
                "nav",
                "prune",
                "--docs-dir",
                str(self.docs_root),
                "--include-index",
                "--dry-run",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        idx_data = json.loads(prune_idx.stdout)
        self.assertTrue(idx_data["modified"])
        self.assertEqual(idx_data["preserved_broken"], [])
        self.assertEqual(
            [c["rel_path"] for c in idx_data["changes"]],
            ["index.md"],
        )


if __name__ == "__main__":
    unittest.main()
