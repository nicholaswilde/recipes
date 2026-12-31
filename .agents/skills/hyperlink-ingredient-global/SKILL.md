---
name: hyperlink-ingredient-global
description: >-
  Globally find and add relative markdown hyperlinks to a specific ingredient in all recipe files that mention it. Trigger: /hyperlink-ingredient-global, 'link ingredient globally'.
---

# /hyperlink-ingredient-global

Globally find and add relative markdown hyperlinks to a specific ingredient in all recipe files
that mention it.

## Description

This skill automates the process of identifying all recipe files in `docs/` that use a specific
ingredient, and updating them with relative hyperlinks pointing to the ingredient's own recipe file.

> **Note (`cook-docs`):** New or re-compiled `.cook` recipes automatically cross-link ingredients
> from `ingredients/`, `sauces-and-dressings/`, and `breads/` in both ingredient lists and steps
> (`link_dirs` + `link_in_steps = true` in `.cookdocs.toml`), plus `[ingredient_aliases]`
> (`terasi`/`shrimp paste`/`belacan`/`trassi`, `sambal ulek`, and `cashew cream` on `@ingredient{}` spans),
> with `canonical_alias_text = true` rendering canonical recipe titles (`[Vegetarian Terasi]`,
> `[Sambal Oelek]`, `[Cashew Crema]`) and inheriting canonical recipe emojis.
> Use this task to backfill existing `docs/**/*.md` files (including Markdown-only and tabbed recipes)
> without a full repo re-render.

## Protocol

1. **Verify the Ingredient Exists in Collection**:
   - Verify that the ingredient you want to link has its own recipe file in the repository
     (e.g. `docs/ingredients/vegetarian-terasi.md` or similar).

2. **Run the Global Hyperlink Task**:
   - Run the task runner command, specifying the exact name of the ingredient:

     ```bash
     task hyperlink-ingredient-global INGREDIENT="Sambal Oelek"
     ```

   - The script will search for the corresponding ingredient file, scan all recipes in `docs/`
     (excluding reference guides and the ingredient file itself), calculate the correct relative
     path for each file, and replace raw instances of the ingredient with the markdown link.
   - **Success**: Output lists each updated recipe with the number of occurrences replaced.

3. **Validate the Workspace**:
   - Lint the updated files and check the build:

     ```bash
     task lint-changed
     task build
     ```

4. **Commit Changes**:
   - Stage and commit the modified recipe files and push to origin:

     ```bash
     rtk git add -A
     rtk git commit -m "docs(recipes): Globally hyperlink '<Ingredient Name>'"
     rtk git push
     ```
