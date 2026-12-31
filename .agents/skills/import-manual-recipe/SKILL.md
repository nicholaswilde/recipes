---
name: import-manual-recipe
description: >-
  Import recipes from manual sources, images, PDFs, or unscrapable websites into
  CookLang format with strict validation. Trigger: /import-manual-recipe, 'import manual recipe'.
---

# Import Manual Recipe

Import manual, image, PDF, or unscrapable-site recipes (e.g. Serious Eats) via single-pass orchestrator.

## Token Efficiency

- Never read `zensical.toml`, `includes/emoji.yaml`, `includes/weights.yaml`, or `dictionary.txt`
  into context; let `import_manual_recipe.py` / `cook-docs` handle them.
- Fetch issue metadata in one `ctx_execute` call (`uv run scripts/recipe_import_helpers.py --issue <num>`);
  run `lit parse` inside `ctx_execute` and print only extracted recipe text.
- `applied-kitchen` tagging, `terasi` / `sambal oelek` / `cashew cream` link substitutions, and Pancake Princess source links
  are applied automatically by `import_manual_recipe.py`.

## Protocol

1. **Extract & Draft (or Scaffold via Taskfile):**
    - Image issue scaffold (downloads attachments, runs `lit parse`, writes `.cook` draft with frontmatter + notes/OCR):

        ```bash
        task import-manual -- --from-issue <issue_number> -c <category> [--edit]
        ```

    - Or manually: extract text via `lit parse` (`liteparse` skill) in `ctx_execute` and draft `.cook` file
      (YAML frontmatter + inline ingredients).

    - Check issue `Hero Image` checkbox (`- [X]` / `- [x] Generate hero image`):
        - **Checked:** Generate hero image via `generate-hero-image` (`generate_image`);
          do NOT reuse issue/source image.
        - **Unchecked:** Skip AI image; include source photo only if usable dish photo.

2. **Run Single-Pass Orchestrator:**

    ```bash
    task import-manual -- <cook_file> [-i <image_path>] [-c <category>] [-n <issue_number>] [--commit]
    # or directly:
    rtk uv run scripts/import_manual_recipe.py <cook_file> [-i <image_path>] [-c <category>] [-n <issue_number>] [--commit]
    ```

   *Example:*

    ```bash
    task import-manual -- "Rolls.cook" -i "rolls.jpg" -c breads --commit
    ```

3. **Auto Pipeline (No Extra Validation Needed Unless Error):**
    - Copies `.cook` + image to `cook/<category>/`.
    - Runs `check_recipe_emojis.py --fix` -> updates `includes/emoji.yaml`.
    - Runs `move.sh` (`cook-docs doctor --only syntax,ignored,references --ignore-rule deprecated_metadata_syntax --strict-only ignored`,
      single-file `cook-docs` compile with `[ingredient_aliases]` / `canonical_alias_text`, recipe references,
      `note_style = "inline-admonition"`, WebP conversion with native truncated JPEG recovery,
      PNG optimization via `optimize_png` / `optimize_png_level`, `zensical.toml` nav sync, `rumdl fmt`, `mdfm fmt/check`,
      `typos --format brief`, `lychee --no-progress`).
    - Runs `generate_typos_config.py` + `typos` spellcheck and commits via `gh` CLI when `--commit` passed.
