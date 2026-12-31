---
name: import-recipe
description: >-
  Import a recipe from a URL, GitHub issue, image, PDF, or YouTube video into the
  collection: scrape or OCR, draft CookLang, handle hero images, compile, validate,
  and commit. Trigger: /import-recipe, "import recipe", "import issue #<num>".
---

# /import-recipe `args`

Import recipe from URL or GitHub issue.

## Token Efficiency

- Never read `zensical.toml`, `includes/emoji.yaml`, `includes/weights.yaml`, or `dictionary.txt` whole
  into context; let `cook-docs` / `check_recipe_emojis.py` manage them or query via `ctx_execute` / `rtk rg`.
- Fetch GitHub issue metadata in one `ctx_execute` call:
  `uv run scripts/recipe_import_helpers.py --issue <num>` (returns `recipe_url`, `pancake_princess_url`,
  `attachments`, `hero_image_requested`, `is_applied_kitchen`, `labels`).
- `applied-kitchen` tagging, `terasi` / `sambal oelek` / `cashew cream` link substitutions, and Pancake Princess source links
  are applied automatically by `import_recipe_workflow.py` and `import_manual_recipe.py`.
- Run `lit parse` inside `ctx_execute` and print only extracted recipe text.
- For scrapable URLs/issues/YouTube, prefer single-command `rtk uv run scripts/import_recipe_workflow.py`
  (0 extra LLM turns). When batching manual OCR->CookLang drafting, delegate to `flash` subagents.

## Protocol

1. **Auto Import (URL / Issue / YouTube — 0 AI Tokens):**

    ```bash
    rtk uv run scripts/import_recipe_workflow.py <target...> [-c <category>] [--commit] [--quiet]
    # or via Taskfile:
    task import-batch -- <target...> [--commit] [--quiet]
    ```

    - Accepts multiple URLs, PDFs, YouTube IDs, or GitHub issue numbers in one shell run (backwards-compatible with
      `<URL_or_issue_number> [category]`).
    - Scrapes (via local Browserless Chromium at `http://localhost:3000` for Cloudflare/anti-bot sites),
      parses YouTube (`scripts/youtube_recipe.py` + captions), routes `.pdf` URLs to `import_pdf_workflow.py`,
      runs `check_recipe_emojis.py --fix`, compiles via `scripts/move.sh`, spellchecks, and commits (`--commit`).
      If scraping hits HTTP 403, an anti-bot challenge, or missing JSON-LD, ensure Browserless is running
      before retrying or falling back to manual OCR:

      ```bash
      curl -sf --max-time 2 http://localhost:3000/json/version >/dev/null || \
        docker start browserless 2>/dev/null || \
        docker run -d --name browserless -p 3000:3000 \
          -e CONCURRENT=5 -e DEFAULT_BLOCK_ADS=true ghcr.io/browserless/chromium
      ```

      Wait until `http://localhost:3000/json/version` responds, retry, then run
      `docker stop browserless` after scraping finishes.
    - **GitHub Actions Zero-AI Import:** Apply the `auto-import` label to a scrapable recipe issue (or run the
      `Auto Import Recipe` workflow manually) to import and open a PR automatically with 0 AI tokens.

2. **Manual Exceptions (Image / PDF / Unscrapable):**

    - Extract text (`lit parse` via `liteparse` skill inside `ctx_execute`).

    - Draft `.cook` file (YAML frontmatter + inline ingredients).

    - Check issue `Hero Image` checkbox (`- [X]` / `- [x] Generate hero image`):
        - **Checked:** Generate hero image via `generate-hero-image` skill (`generate_image`);
          do NOT reuse issue image.
        - **Unchecked:** Skip AI image; use source dish photo only if usable.

    - Run manual orchestrator:

        ```bash
        rtk uv run scripts/import_manual_recipe.py <cook_file> [-i <image_path>] [-c <category>] [-n <issue_number>] [--commit]
        ```

3. **PDF Automation:**

    ```bash
    rtk uv run python3 scripts/import_pdf_workflow.py <PDF_URL_or_path> [-c <category>] [-n <issue_number>] [--commit]
    ```

    - If issue `Hero Image` checkbox is checked, generate hero image via `generate-hero-image`
      and pass `-i <generated_image_path>`.

4. **Validation (On Error or Manual Edits Only):**
    - `import_recipe_workflow.py` and `import_manual_recipe.py` already run `check_recipe_emojis.py --fix`,
      `move.sh` (`cook-docs`, `rumdl`, `mdfm`, `typos`, `lychee`), and spellcheck.
      Only run below on errors or manual edits outside orchestrator:
    - Spellcheck: `task spellcheck-file FILE="docs/{category}/{recipe-name}.md"`
    - Cooklang syntax/ignored: `task validate-cook FILE="cook/{category}/{Recipe Name}.cook"` (`--ignore-rule deprecated_metadata_syntax --strict-only ignored`)
    - Companion image & emoji check: `cook-docs doctor --only images,emojis "cook/{category}/{Recipe Name}.cook"`
    - Navigation audit: `task doctor:nav` (`cook-docs nav audit --ignore-rule nav_missing --strict-only nav_duplicate`)
    - Auto-map missing emojis: `rtk uv run scripts/check_recipe_emojis.py --fix "cook/{category}/{Recipe Name}.cook"`
      then re-run `cook-docs "cook/{category}/{Recipe Name}.cook"`.

5. **Commit (If Manual):**

    ```bash
    task commit FILES="cook/{category}/{Recipe Name}.cook"
    ```

## RTK & GitHub CLI

- Prefix `gh` with `rtk` and pipe to `cat` (`rtk gh issue view <num> | cat`); prefix `git` with `rtk`.
