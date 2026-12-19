################################################################################
#
# test_scrape_to_cook.py
# ----------------
# Test the scrape_to_cook recipe parser
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 14 Jun 2026
# @version 0.1.0
#
################################################################################

import unittest
import os
import sys

# Import functions from scrape_to_cook directly
import importlib.util
spec = importlib.util.spec_from_file_location("scrape_to_cook", "scripts/scrape_to_cook.py")
scrape_to_cook = importlib.util.module_from_spec(spec)
sys.modules["scrape_to_cook"] = scrape_to_cook
spec.loader.exec_module(scrape_to_cook)

class TestScrapeToCook(unittest.TestCase):
    def test_module_exists(self):
        self.assertIsNotNone(scrape_to_cook, "scrape_to_cook module should exist")

    def test_parse_iso_duration(self):
        self.assertEqual(scrape_to_cook.parse_iso_duration("PT15M"), "15 minutes")
        self.assertEqual(scrape_to_cook.parse_iso_duration("PT1H30M"), "1 hour 30 minutes")
        self.assertEqual(scrape_to_cook.parse_iso_duration("PT2H"), "2 hours")
        self.assertEqual(scrape_to_cook.parse_iso_duration(""), "")

    def test_parse_ingredient(self):
        self.assertEqual(
            scrape_to_cook.parse_ingredient("2 1/2 cups all-purpose flour"),
            "@all-purpose flour{2.5%cups}"
        )
        self.assertEqual(
            scrape_to_cook.parse_ingredient("1 tsp salt"),
            "@salt{1%tsp}"
        )
        # Ignored ingredient from cook/config/ignored_ingredients.yaml
        self.assertEqual(
            scrape_to_cook.parse_ingredient("nonstick baking spray"),
            "nonstick baking spray"
        )
        self.assertEqual(
            scrape_to_cook.parse_ingredient("3 large eggs"),
            "@eggs{3%large}"
        )

    def test_format_time_range(self):
        self.assertEqual(
            scrape_to_cook.format_time_range("7-8 minutes"),
            "7 to ~{8%minutes}"
        )
        self.assertEqual(
            scrape_to_cook.format_time_range("10 to 12 minutes"),
            "10 to ~{12%minutes}"
        )
        self.assertEqual(
            scrape_to_cook.format_time_range("about 5 minutes"),
            "about ~{5%minutes}"
        )

    def test_resolve_category(self):
        self.assertEqual(scrape_to_cook.resolve_category("Dessert"), "desserts")
        self.assertEqual(scrape_to_cook.resolve_category("Bread & Buns"), "breads")
        self.assertEqual(scrape_to_cook.resolve_category("Soup"), "soups-and-stews")
        self.assertEqual(scrape_to_cook.resolve_category("Something Unknown"), "main")

    def test_extract_json_ld_recipe(self):
        html = """
        <html>
        <head>
          <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@graph": [
              {
                "@type": "Recipe",
                "name": "Dummy Chocolate Cake",
                "recipeYield": ["8 servings"],
                "prepTime": "PT15M",
                "cookTime": "PT45M",
                "recipeIngredient": [
                  "1 cup sugar",
                  "2 cups flour"
                ],
                "recipeInstructions": [
                  {
                    "@type": "HowToStep",
                    "text": "Mix sugar and flour."
                  },
                  {
                    "@type": "HowToStep",
                    "text": "Bake for 45 minutes."
                  }
                ]
              }
            ]
          }
          </script>
        </head>
        <body></body>
        </html>
        """
        recipe = scrape_to_cook.extract_json_ld_recipe(html)
        self.assertIsNotNone(recipe)
        self.assertEqual(recipe.get("name"), "Dummy Chocolate Cake")
        self.assertEqual(recipe.get("recipeYield"), ["8 servings"])
        self.assertEqual(recipe.get("recipeIngredient"), ["1 cup sugar", "2 cups flour"])

    def test_extract_wprm_recipe(self):
        html = """
        <div class="wprm-recipe-container">
          <span class="wprm-recipe-name">WPRM Oatmeal Cookies</span>
          <span class="wprm-recipe-servings">12</span>
          <div class="wprm-recipe-ingredient">
            <span class="wprm-recipe-ingredient-amount">1</span>
            <span class="wprm-recipe-ingredient-unit">cup</span>
            <span class="wprm-recipe-ingredient-name">oats</span>
          </div>
          <div class="wprm-recipe-instruction">
            <div class="wprm-recipe-instruction-text">Bake cookies.</div>
          </div>
        </div>
        """
        recipe = scrape_to_cook.extract_wprm_recipe(html)
        self.assertIsNotNone(recipe)
        self.assertEqual(recipe["name"], "WPRM Oatmeal Cookies")
        self.assertEqual(recipe["servings"], "12")
        self.assertEqual(recipe["ingredients"], ["1 cup oats"])
        self.assertEqual(recipe["instructions"], ["Bake cookies."])

    def test_format_minutes_to_duration(self):
        self.assertEqual(scrape_to_cook.format_minutes_to_duration(15), "15 minutes")
        self.assertEqual(scrape_to_cook.format_minutes_to_duration(60), "1 hour")
        self.assertEqual(scrape_to_cook.format_minutes_to_duration(90), "1 hour 30 minutes")
        self.assertEqual(scrape_to_cook.format_minutes_to_duration(120), "2 hours")
        self.assertEqual(scrape_to_cook.format_minutes_to_duration(125), "2 hours 5 minutes")
        self.assertEqual(scrape_to_cook.format_minutes_to_duration(0), "")
        self.assertEqual(scrape_to_cook.format_minutes_to_duration(None), "")

    def test_extract_recipe_scrapers_supported(self):
        html = """
        <html>
        <head>
          <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "Recipe",
            "name": "Triple Chocolate Cake",
            "recipeYield": "12 servings",
            "prepTime": "PT30M",
            "cookTime": "PT35M",
            "totalTime": "PT1H5M",
            "recipeIngredient": [
              "2 cups sugar",
              "1 3/4 cups all-purpose flour",
              "3/4 cup cocoa powder"
            ],
            "recipeInstructions": [
              {
                "@type": "HowToStep",
                "text": "Preheat oven to 350F."
              },
              {
                "@type": "HowToStep",
                "text": "Mix dry ingredients."
              }
            ],
            "recipeCategory": "Cake",
            "image": "https://sallysbakingaddiction.com/wp-content/uploads/cake.jpg"
          }
          </script>
        </head>
        <body></body>
        </html>
        """
        url = "https://sallysbakingaddiction.com/triple-chocolate-cake/"
        recipe = scrape_to_cook.extract_recipe_scrapers(html, url, supported_only=True)
        self.assertIsNotNone(recipe)
        self.assertEqual(recipe["name"], "Triple Chocolate Cake")
        self.assertEqual(recipe["servings"], "12")
        self.assertEqual(recipe["prep_time"], "30 minutes")
        self.assertEqual(recipe["cook_time"], "35 minutes")
        self.assertEqual(recipe["total_time"], "1 hour 5 minutes")
        self.assertEqual(recipe["image_url"], "https://sallysbakingaddiction.com/wp-content/uploads/cake.jpg")
        self.assertEqual(
            recipe["ingredients"],
            ["2 cups sugar", "1 3/4 cups all-purpose flour", "3/4 cup cocoa powder"]
        )
        self.assertEqual(
            recipe["instructions"],
            ["Preheat oven to 350F.", "Mix dry ingredients."]
        )
        self.assertEqual(recipe["category"], "Cake")

    def test_extract_recipe_scrapers_unsupported(self):
        html = "<html><body><h1>Recipe</h1></body></html>"
        url = "https://unsupported-site-12345.org/recipe"
        recipe = scrape_to_cook.extract_recipe_scrapers(html, url, supported_only=True)
        self.assertIsNone(recipe)

    def test_scrape_recipe_priority(self):
        # 1. Supported site should parse via recipe-scrapers
        sally_html = """
        <html>
        <head>
          <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "Recipe",
            "name": "Sally Cake",
            "recipeIngredient": ["1 cup flour"],
            "recipeInstructions": [{"@type": "HowToStep", "text": "Bake cake."}]
          }
          </script>
        </head>
        <body></body>
        </html>
        """
        sally_url = "https://sallysbakingaddiction.com/sally-cake/"
        res_sally = scrape_to_cook.scrape_recipe(sally_html, sally_url)
        self.assertIsNotNone(res_sally)
        self.assertEqual(res_sally["name"], "Sally Cake")
        self.assertEqual(res_sally["ingredients"], ["1 cup flour"])

        # 2. Unsupported site with JSON-LD should fallback to JSON-LD
        generic_json_html = """
        <html>
        <head>
          <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "Recipe",
            "name": "Generic JSON Recipe",
            "recipeIngredient": ["1 cup rice"],
            "recipeInstructions": [{"@type": "HowToStep", "text": "Boil rice."}]
          }
          </script>
        </head>
        <body></body>
        </html>
        """
        unsupported_url = "https://my-obscure-blog.net/recipe"
        res_json = scrape_to_cook.scrape_recipe(generic_json_html, unsupported_url)
        self.assertIsNotNone(res_json)
        self.assertEqual(res_json["name"], "Generic JSON Recipe")
        self.assertEqual(res_json["ingredients"], ["1 cup rice"])

        # 3. Unsupported site with WPRM should fallback to WPRM
        generic_wprm_html = """
        <div class="wprm-recipe-container">
          <span class="wprm-recipe-name">WPRM Fallback Recipe</span>
          <div class="wprm-recipe-ingredient">
            <span class="wprm-recipe-ingredient-amount">2</span>
            <span class="wprm-recipe-ingredient-unit">tbsp</span>
            <span class="wprm-recipe-ingredient-name">olive oil</span>
          </div>
          <div class="wprm-recipe-instruction">
            <div class="wprm-recipe-instruction-text">Heat oil in pan.</div>
          </div>
        </div>
        """
        res_wprm = scrape_to_cook.scrape_recipe(generic_wprm_html, unsupported_url)
        self.assertIsNotNone(res_wprm)
        self.assertEqual(res_wprm["name"], "WPRM Fallback Recipe")
        self.assertEqual(res_wprm["ingredients"], ["2 tbsp olive oil"])

    def test_compile_cooklang_frontmatter_keys(self):
        data = {
            "servings": "6 servings",
            "prep_time": "10 minutes",
            "cook_time": "20 minutes",
            "total_time": "30 minutes",
            "ingredients": ["1 cup water"],
            "instructions": ["Boil water."],
        }
        out = scrape_to_cook.compile_cooklang(data, "https://example.com/r")
        self.assertIn("servings: 6\n", out)
        self.assertNotIn("serves:", out)
        self.assertIn("prep time: 10 minutes\n", out)
        self.assertIn("cook time: 20 minutes\n", out)
        self.assertIn("total time: 30 minutes\n", out)

    def test_clean_html_text(self):
        raw = (
            "Heat &lt;wprm-ingredient uid=&quot;0:1&quot; removed=&quot;0&quot;&gt;"
            "1 tablespoon &lt;strong&gt;extra virgin olive oil&lt;/strong&gt; "
            "so noodles don&#39;t break."
        )
        self.assertEqual(
            scrape_to_cook.clean_html_text(raw),
            "Heat 1 tablespoon extra virgin olive oil so noodles don't break.",
        )

    def test_parse_ingredient_notes_and_units(self):
        self.assertEqual(
            scrape_to_cook.parse_ingredient("1 large diced yellow onion ((about 2 cups))"),
            "@diced yellow onion{1%large} (about 2 cups)",
        )
        self.assertEqual(
            scrape_to_cook.parse_ingredient(
                "Parmesan cheese ((for garnish, see notes 3 and 4))"
            ),
            "@Parmesan cheese{} (for garnish, see notes 3 and 4)",
        )
        self.assertEqual(
            scrape_to_cook.parse_ingredient("3 tablespoons all-purpose flour"),
            "@all-purpose flour{3%Tbsp}",
        )
        self.assertEqual(
            scrape_to_cook.parse_ingredient("1/2 teaspoon fine sea salt"),
            "@fine sea salt{0.5%tsp}",
        )

    def test_format_time_range_multiple(self):
        text = "Cook 1 to 2 minutes. Simmer for 4 minutes, then about another 8 minutes."
        out = scrape_to_cook.format_time_range(text)
        self.assertIn("1 to ~{2%minutes}", out)
        self.assertIn("for ~{4%minutes}", out)
        self.assertIn("about another ~{8%minutes}", out)

    def test_tag_cookware_no_nesting(self):
        self.assertEqual(
            scrape_to_cook.tag_cookware("Heat a frying pan."),
            "Heat a #frying pan{}.",
        )

    def test_compile_cooklang_wprm_html_and_inlining(self):
        data = {
            "servings": "4",
            "prep_time": "5 minutes",
            "cook_time": "25 minutes",
            "total_time": "30 minutes",
            "ingredients": [
                "3 tablespoon extra virgin olive oil",
                "1 large diced yellow onion ((about 2 cups))",
                "1 lb sliced cremini mushrooms",
                "3 cloves minced garlic",
                "1 tablespoon fresh thyme leaves ((or 1 teaspoon dried))",
                "3 tablespoons all-purpose flour",
                "3½ cups vegetable broth ((see note 1))",
                "½ teaspoon fine sea salt",
                "¼ teaspoon freshly ground black pepper",
                "7 oz dried broad egg noodles ((see notes 2 and 3))",
                "½ cup milk ((see note 3))",
                "Parmesan cheese ((for garnish, see notes 3 and 4))",
                "Chopped flat-leaf parsley ((for garnish, optional))",
            ],
            "instructions": [
                "Sauté onion: Heat &lt;wprm-ingredient uid=&quot;0:1&quot; removed=&quot;0&quot;&gt;1 tablespoon &lt;strong&gt;extra virgin olive oil&lt;/strong&gt; in a large skillet (or pot) over medium-high heat. Add 1 large diced yellow onion and sauté until golden around the edges, about 5 minutes.",
                "Brown mushrooms: Add 1 tablespoon &lt;strong&gt;extra virgin olive oil&lt;/strong&gt; and 1 lb sliced cremini mushrooms. Cook, stirring occasionally, until the mushroom liquid has cooked off and the mushrooms are golden brown, about 8 minutes.",
                "Build sauce: Reduce heat to medium. Add the remaining 1 tablespoon &lt;strong&gt;extra virgin olive oil&lt;/strong&gt;, 3 cloves minced garlic, and 1 tablespoon fresh thyme leaves. Cook, stirring often, until fragrant 1 to 2 minutes. Sprinkle in 3 tablespoons all-purpose flour and stir to coat. Slowly pour in 3½ cups vegetable broth, stirring to prevent lumps. Add ½ teaspoon fine sea salt and ¼ teaspoon freshly ground black pepper, and scrape up any browned bits from the pan.",
                "Cook noodles: Bring to a boil, then add 7 oz dried broad egg noodles. Gently stir so the noodles are evenly covered with liquid. Cook for 4 minutes, stirring occasionally. Add ½ cup milk. Continue cooking until the noodles are al dente and the sauce is silky, about another 4 minutes. Stir gently so the noodles don&#39;t break. If the pan looks dry before the noodles are cooked, add a splash more vegetable broth.",
                "Season and serve: Taste and add more salt and pepper if needed. Garnish with Parmesan cheese and Chopped flat-leaf parsley, if desired. Serve immediately.",
            ],
        }
        out = scrape_to_cook.compile_cooklang(
            data, "https://evergreenkitchen.ca/mushroom-stroganoff/?hl=en-US"
        )
        for bad in (
            "&lt;", "&quot;", "&#39;", "#39", "<wprm-ingredient", "<strong>",
            "Gather and measure:",
        ):
            self.assertNotIn(bad, out)
        # Every @ and # tag in output must be a properly braced Cooklang tag.
        untagged = scrape_to_cook._COOKLANG_TAG_RE.sub("", out)
        self.assertNotIn("@", untagged)
        self.assertNotIn("#", untagged)
        self.assertIn("don't break", out)
        self.assertIn("for ~{4%minutes}", out)
        self.assertIn("about another ~{4%minutes}", out)
        self.assertIn("@extra virgin olive oil{3%Tbsp}", out)
        self.assertIn("@all-purpose flour{3%Tbsp}", out)
        self.assertIn("@fine sea salt{0.5%tsp}", out)
        self.assertIn("@dried broad egg noodles{7%oz}", out)
        self.assertIn("@Parmesan cheese{}", out)
        self.assertIn("@Chopped flat-leaf parsley{}", out)

    def test_compile_cooklang_unmatched_ingredients_fallback(self):
        data = {
            "ingredients": ["2 cups all-purpose flour", "1 tsp salt"],
            "instructions": ["Mix dry ingredients in a bowl."],
        }
        out = scrape_to_cook.compile_cooklang(data, "https://example.com/r")
        self.assertIn(
            "Gather and measure: @all-purpose flour{2%cups}, @salt{1%tsp}.",
            out,
        )
        self.assertNotIn("@all ", out)

if __name__ == "__main__":
    unittest.main()
