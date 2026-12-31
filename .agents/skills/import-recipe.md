---
name: import-recipe
description: >-
  Import a recipe from a URL, GitHub issue, image, PDF, or YouTube video into the
  collection: scrape or OCR, draft CookLang, handle hero images, compile, validate,
  and commit. Trigger: /import-recipe, "import recipe", "import issue #<num>".
---

# /import-recipe `args`

Import recipe from URL or GitHub issue.

## Protocol

1. **Auto Import:**

   ```bash
   uv run scripts/import_recipe_workflow.py <URL_or_issue_number> [category]
   ```

   (Scrapes, compiles, formats, spellchecks, commits automatically)
   - **Headless Scraping via Browserless:** Sites with anti-bot or Cloudflare protection (e.g. Allrecipes, NYT Cooking)
     are automatically rendered via a local Browserless Chromium container (`http://localhost:3000`).
     Ensure Browserless is running (`docker run -d --name browserless -p 3000:3000 ghcr.io/browserless/chromium`).
     The scraper extracts the rendered JSON-LD schema without manual PDF export.
   - **YouTube Videos in Issues:** If a GitHub issue contains a YouTube URL (or YouTube video ID, e.g. Issue #1444),
     the workflow automatically routes to the YouTube parse workflow (`scripts/youtube_recipe.py` via `scripts/scrape_to_cook.py`).
     It extracts ingredients from the video description, reads video captions using `youtube-transcript-api` to determine steps,
     and downloads the highest-resolution YouTube thumbnail.

2. **Manual Exceptions (Image/PDF/Unscrapable):**
   - Extract text (`lit parse` via `liteparse` skill).
   - Draft `.cook` file (use YAML frontmatter to pass strict validation).
   - Check the issue for the **Hero Image** checkbox (`- [X] Generate hero image` / `- [x] Generate hero image`):
     - **If checked**: Generate a hero image using the `generate-hero-image` skill (`generate_image` tool).
       Do NOT reuse the original issue image.
     - **If unchecked**: Do not generate an AI image; only include an image if the source provides a usable
       photograph of the prepared dish.
   - Run manual orchestrator:

     ```bash
     uv run scripts/import_manual_recipe.py <cook_file> [-i <image_path>] [-c <category>] [-n <issue_number>] [--commit]
     ```

3. **PDF Automation:**

   ```bash
   uv run python3 scripts/import_pdf_workflow.py <PDF_URL_or_path> [-c <category>] [-n <issue_number>] [--commit]
   ```

   - If the issue's **Hero Image** checkbox is checked (`- [X] Generate hero image`), generate a hero image using
     the `generate-hero-image` skill and supply it with `-i <generated_image_path>` instead of auto-cropping from
     the PDF.

4. **Validation:**
   - Prefer file-specific spellcheck: `task spellcheck-file FILE="docs/{category}/{recipe-name}.md"`
   - Validate CookLang syntax, ignored ingredients, and references: `task validate-cook FILE="cook/{category}/{Recipe Name}.cook"` (`--only syntax,ignored,references --ignore-rule deprecated_metadata_syntax --strict-only ignored`)
   - Check companion image and emoji coverage via `cook-docs doctor`:
     `cook-docs doctor --only images,emojis "cook/{category}/{Recipe Name}.cook"` (or `task doctor -- "cook/{category}/{Recipe Name}.cook"`)
   - Audit navigation entries: `task doctor:nav` (`cook-docs nav audit --strict`)
   - Auto-map missing ingredient/cookware emojis if flagged by `cook-docs doctor --only emojis`:
     `uv run scripts/check_recipe_emojis.py --fix "cook/{category}/{Recipe Name}.cook"` (then re-run `cook-docs "cook/{category}/{Recipe Name}.cook"` to merge updated emojis; H1 title emojis are populated automatically by `cook-docs` `titleEmoji`)

5. **Commit (If manual):**

   ```bash
   task commit FILES="cook/{category}/{Recipe Name}.cook"
   ```

## RTK & GitHub CLI Guidelines

- Prefix `gh` commands with `rtk` and pipe to `cat` (e.g., `rtk gh issue view <num> | cat`).
- Prefix git commands with `rtk` (e.g., `rtk git status`).
- Prevents interactive pager hangs and saves tokens.
