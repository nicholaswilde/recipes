# Project Rules & Guidelines

<!-- rtk-begin -->
## RTK Command Guidelines
- **Git Operations**: Prefix `git` commands with `rtk` (e.g., `rtk git status`, `rtk git diff`, `rtk git log`, `rtk git commit`, `rtk git push`).
- **GitHub CLI**: Prefix `gh` commands with `rtk` and pipe to `cat` (e.g., `rtk gh issue list | cat`, `rtk gh pr status | cat`). Always pipe to bypass interactive pagers.
- **File & Directory Inspection**: Use `rtk ls`, `rtk tree`, `rtk find`, or `rtk read` when listing or reading files to get token-optimized output.
- **Searching**: Use `rtk rg` or `rg` (ripgrep) for line search pattern matching to save tokens.
- **Spellchecking**: Run `rtk typos --format brief`; `--format brief` strips visual code context blocks to conserve tokens.
- **Link Checking**: Run `rtk lychee --no-progress [optional: --offline] <target>`; always pass `--no-progress` to suppress terminal escape sequences, and `--offline` when validating local file links.
- **TOML Operations**: Prefix `taplo` commands with `rtk` (e.g., `rtk taplo fmt`, `rtk taplo lint`, `rtk taplo check`).
- **Markdown Operations**: Prefix `rumdl` commands with `rtk` (e.g., `rtk rumdl check .`, `rtk rumdl fmt .`).
- **Ripwire Operations**: Prefix `ripwire` commands with `rtk` (e.g., `rtk ripwire <dir> [flags]`). Always invoke via CLI, never register or use MCP.
- **Build & Test Outputs**: Use `rtk err` or `rtk test` when running build/test commands to filter output to errors/failures only (e.g., `rtk test task lint`).
- **Python & UV Operations**: Prefix Python scripts and commands with `uv run`, and prefix `uv` commands with `rtk` (e.g., `rtk uv run <script.py>`, `rtk uv run <command>`, `rtk uv add`, `rtk uv sync`). Never run bare `python` or bare `uv`.
- **Exceptions**: Inside `ctx_execute` / `ctx_batch` sandbox code, skip `rtk` (only printed output enters context). Drop `rtk` when exact raw bytes or patch required (`git diff` patch).
<!-- rtk-end -->

<!-- context-mode-begin -->
## Context-Mode Routing Guidelines

- **Derive, Do Not Dump**: Do NOT use `ctx_execute` (with or without `file`) to dump whole file or full config. Print only specific value, matches, count, or known line range needed.
- **Tool Call Surface**: When using MCP wrappers, call `call_mcp_tool` with `ServerName: "context-mode_context-mode"` (or `"context-mode"`) and `ToolName: "ctx_execute"`, `"ctx_batch"`, `"ctx_index"`, `"ctx_search"`, `"ctx_resume"`, `"ctx_stats"`, or `"ctx_doctor"`.
- **Plugin MCP Server**: Retain plugin MCP server; do not duplicate `context-mode` in `mcp_config.json`.
- **Mandatory Routing**:
  - For analyze/count/filter/compare/search/parse/transform tasks, write code with `ctx_execute` and print only final answer.
  - For analyzing/exploring inside file, use `ctx_execute` with `file` param (pass absolute path if MCP CWD differs from repo root). Use native `read_file` only when editing requires exact bytes or small known range.
  - Use `ctx_batch` for multi-command repository reconnaissance.
  - Use `ctx_execute` for shell commands whose output may exceed short fixed answer.
  - Use `ctx_index` (`url`) for web content, then `ctx_search` to query it.
  - Return only derived answers, concise summaries, selected snippets, or file paths.
<!-- context-mode-end -->

<!-- ponytail-begin -->
## Ponytail (Lazy Senior Dev Mode) Guidelines
- **Stop at the first rung that holds**:
  1. Does this need to be built at all? (YAGNI)
  2. Does it already exist in this codebase? Reuse existing helpers/utils/patterns.
  3. Does the standard library already do this?
  4. Does a native platform feature cover it?
  5. Does an already-installed dependency solve it?
  6. Can this be one line?
  7. Only then: write the minimum code that works.
- **Bug fix = root cause, not symptom**: Fix the shared function/path rather than individual callers.
- **Rules**:
  - No unrequested abstractions, boilerplate, or avoidable dependencies.
  - Deletion over addition. Boring over clever. Fewest files possible.
  - Shortest working diff wins, once the problem is understood.
  - Mark deliberate simplifications cutting a real corner with a `ponytail:` comment naming the ceiling and upgrade path.
  - Ensure logic leaves behind ONE runnable check (assert-based demo/self-check or small test file; no frameworks/fixtures). Trivial one-liners need no test.
<!-- ponytail-end -->

<!-- caveman-begin -->
## Caveman Guidelines
Respond terse like smart caveman. All technical substance stay. Only fluff die.

Rules:
- Drop: articles (a/an/the), filler (just/really/basically), pleasantries, hedging
- Fragments OK. Short synonyms. Technical terms exact. Code unchanged.
- Pattern: [thing] [action] [reason]. [next step].
- Not: "Sure! I'd be happy to help you with that."
- Yes: "Bug in auth middleware. Fix:"

Switch level: /caveman lite|full|ultra|wenyan
Stop: "stop caveman" or "normal mode"

Auto-Clarity: drop caveman for security warnings, irreversible actions, user confused. Resume after.

Boundaries: code/commits/PRs written normal.
<!-- caveman-end -->

<!-- codegraph-begin -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tool** (when available): `codegraph_explore` answers most code questions in one call — the relevant symbols' verbatim source plus the call paths between them, including dynamic-dispatch hops grep can't follow. Name a file or symbol in the query to read its current line-numbered source. If it's listed but deferred, load it by name via tool search.
- **Shell** (always works): `codegraph explore "<symbol names or question>"` prints the same output.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
<!-- codegraph-end -->

<!-- serena-begin -->
## Serena Semantic Code Tools

Serena MCP provides Language Server Protocol (LSP) backed semantic coding tools, token-efficient AST symbol search, reference-aware refactoring, and persistent project memories.

- **Project Activation**: When Serena is available, ensure the workspace is active before querying code. If Serena returns `No active project`, call `activate_project` with the project root directory.
- **Symbol Inspection Over File Dumps**: Do not dump entire source code files into context. Use `get_symbols_overview` for a high-level view of symbols in a file, or `find_symbol` to retrieve specific classes, functions, or methods with their bodies.
- **Pattern & Reference Search**: Use `search_for_pattern` to locate symbols when the exact path is unknown, and `find_referencing_symbols` to analyze blast radius and callers.
- **Atomic Refactoring**: Prefer Serena's reference-aware editing tools (`rename_symbol`, `safe_delete_symbol`, `replace_symbol_body`) over manual regex or line-based text edits when refactoring existing symbols.
- **Persistent Memory**: Use `read_memory`, `write_memory`, and `list_memories` to retrieve or store durable project facts and conventions across agent sessions.
- **Diagnostics**: Use `get_diagnostics_for_file` to inspect LSP compiler/linter warnings and errors on modified files.
<!-- serena-end -->

<!-- headroom-begin -->
## Headroom MCP (Context Window Compression)
Use Headroom (`headroom`) MCP tools to manage context window consumption on large payloads:
- `headroom_compress`: Shrink large tool outputs or raw data.
- `headroom_retrieve`: Retrieve original content by hash if specific details needed.
- `headroom_stats`: Monitor headroom cache usage.
<!-- headroom-end -->

<!-- ripwire-begin -->
## Ripwire CLI Guidelines

Use `ripwire` CLI (prefixed with `rtk ripwire`) for AST codebase mapping, call graphs, blast radius, and structural queries:

- **CLI First**: Always invoke `rtk ripwire <dir> [flags]` via CLI; do NOT use MCP server.
- **Task Orientation**: `rtk ripwire <dir> --for="<task>"` for ranked signatures and bodies.
- **Task Bundle**: `rtk ripwire <dir> --pack-task="<task>" --legend=compact`.
- **Stack Trace / Error**: `rtk ripwire <dir> --from-trace=FILE --legend=compact` (`-` for stdin).
- **Call Graph**: `rtk ripwire <dir> --callers=SYM`, `--callees=SYM`, `--uses=SYM`.
- **Blast Radius**: `rtk ripwire <dir> --impact=SYM --legend=compact` before changing shared code.
- **Quality Delta & Gate**: `rtk ripwire <dir> --quality-delta --legend=compact` and `--test-gate --legend=compact`.
- **Atomic Edits**: `rtk ripwire <dir> --replace-symbol-body=SYM --edit-payload=FILE` without whole-file re-reading.
<!-- ripwire-end -->

<!-- ripgrep-guidelines-begin -->
## Ripgrep Guidelines
- **Pattern Searching**: Always use `rg` (ripgrep) or `rtk rg` instead of standard `grep` to search text inside files quickly and save token output.
- **Scope**: Use `-t py` for Python files, `-l` for file listing, keep context small (`-C 1`).
<!-- ripgrep-guidelines-end -->

<!-- taplo-rules-begin -->
## Taplo TOML Rules
- **Format**: Run `taplo fmt` to format TOML files in-place (`zensical.toml`).
- **Validation**: Run `taplo lint` to validate TOML syntax and schema.
<!-- taplo-rules-end -->

<!-- mdfm-rules-begin -->
## Markdown Frontmatter (`mdfm`) Rules
- **No `rtk`**: Run `mdfm` directly (no `rtk` filter; `rtk mdfm` saves 0%). See [.agents/rules/mdfm-rules.md](.agents/rules/mdfm-rules.md).
- **Compact Output**: Pass `--output plain` (TSV, ~90% smaller than default `table`) or `-l`/`--files-only` (~93% smaller). Use `--where` to filter early and `ctx_execute` for bulk scans.
- **Validation**: `mdfm check docs/ cook/` (`errors_only = true` in `.mdfm.toml`) and `mdfm fmt --check --files-only docs/ cook/`.
<!-- mdfm-rules-end -->

<!-- uv-rules-begin -->
## Python Tooling & Execution with `uv`
- **Prefix Python Commands**: Always run Python scripts and tools via `rtk uv run <script>` or `rtk uv run <tool>`. Never invoke bare `python`, `python3`, `pip`, or `uv`.
- **Lockfile Synchronization**: Keep `uv.lock` and `pyproject.toml` in sync. Run `rtk uv lock` or `rtk uv sync` whenever dependencies are modified, and commit `uv.lock`.
<!-- uv-rules-end -->

<!-- sensitive-information-protection-begin -->
## Sensitive Information & Secret Protection
NEVER commit or stage sensitive personal, financial, or security data to repository:
1. **Secrets & Credentials**: Never commit `.env` files, API keys, bearer tokens, passwords, or private encryption keys.
2. **Explicit Staging**: Never use `git add .` when untracked secret files exist; stage explicitly by name.
<!-- sensitive-information-protection-end -->

## Project Overview & Tech Stack

This project is a personal recipe collection managed as a documentation site using [Zensical](file:///home/nicholas/git/nicholaswilde/recipes/zensical.toml) ([MkDocs](file:///home/nicholas/git/nicholaswilde/recipes/mkdocs.yml)). Recipes are authored in [Cooklang](https://cooklang.org/docs/spec/) format (`.cook`), converted to Markdown (`.md`), and served by Zensical. The site is deployed to GitHub Pages via automated CI/CD workflows.

- **Static Site Generator:** Zensical / MkDocs with custom CSS/JS and MathJax support.
- **Design System:** [.agents/design.md](file:///home/nicholas/git/nicholaswilde/recipes/.agents/design.md) (Zensical Material `indigo` palette, typography, spacing, and component tokens).
- **Recipe Source:** Cooklang (`cook/**/*.cook`) organized by category subdirectories (e.g., `cook/breakfast/`, `cook/desserts/`).
- **Intermediate Docs:** Markdown (`docs/**/*.md`) served by Zensical.
- **Automation & Tools:** Taskfile ([Taskfile.yml](file:///home/nicholas/git/nicholaswilde/recipes/Taskfile.yml)), GitHub Actions ([ci.yaml](file:///home/nicholas/git/nicholaswilde/recipes/.github/workflows/ci.yaml)), Docker, `uv` / `pip` for Python dependency management, `cwebp` for WebP conversion, `oxipng` for PNG optimization.
- **Quality Assurance:** `rumdl`, `yamllint-rs`, `mdfm`, `shuck`, `typos`, `lychee`.

## Development Commands

### Building & Serving

- **Install Zensical Dependencies:** `task docs:deps` (uses `uv` and `pip`).
- **Update Zensical:** `task docs:update`.
- **Start Development Server:** `task serve` (serves site locally at `http://127.0.0.1:8000`).
- **Start Cooklang Server:** `task server`.

### Helper Tasks

- **Search Emojis:** `task emoji-search` (queries [includes/emoji.yaml](file:///home/nicholas/git/nicholaswilde/recipes/includes/emoji.yaml)).
- **List Ingredients:** `task list-ingredients` (lists all used ingredients for consistency).
- **Sync Weights:** `task sync-weights` (regenerates [includes/weights.yaml](file:///home/nicholas/git/nicholaswilde/recipes/includes/weights.yaml) from [docs/reference/measuring.md](file:///home/nicholas/git/nicholaswilde/recipes/docs/reference/measuring.md) for `cook-docs`).
- **Validate Config:** `task validate` (validates [zensical.toml](file:///home/nicholas/git/nicholaswilde/recipes/zensical.toml) syntax).
- **Validate Cooklang File:** `task validate-cook FILE="path/to/recipe.cook"` (runs `cook-docs doctor --only syntax,ignored` for syntax and ignored ingredients).
- **Doctor Diagnostics:** `task doctor` (validates [.cookdocs.toml](file:///home/nicholas/git/nicholaswilde/recipes/.cookdocs.toml), [cook/recipe.md.gotmpl](file:///home/nicholas/git/nicholaswilde/recipes/cook/recipe.md.gotmpl), emojis, weights, ignored ingredients, `zensical.toml`, and recipes; supports `--only` and `--strict`).
- **Watch & Live Re-render:** `task watch` (runs `cook-docs watch` with non-destructive `--merge` enabled in `.cookdocs.toml`).
- **Spellcheck File:** `task spellcheck-file FILE=path/to/file` (targeted spellcheck using [dictionary.txt](file:///home/nicholas/git/nicholaswilde/recipes/dictionary.txt)). When importing a recipe, always use this instead of the general `task spellcheck`.
- **Lint Files:** `task lint` (runs `rumdl`, `yamllint`, `shuck`, and `lint:frontmatter`). Specific linters: `task rumdl`, `task yamllint`, `task lint:frontmatter` (`mdfm check docs/ cook/` and `mdfm fmt --check --files-only docs/ cook/` via `extensions` and per-glob `[[schemas]]` in [.mdfm.toml](file:///home/nicholas/git/nicholaswilde/recipes/.mdfm.toml): [.mdfm-schema.json](file:///home/nicholas/git/nicholaswilde/recipes/.mdfm-schema.json), [.mdfm-reference-schema.json](file:///home/nicholas/git/nicholaswilde/recipes/.mdfm-reference-schema.json), [.mdfm-cook-schema.json](file:///home/nicholas/git/nicholaswilde/recipes/.mdfm-cook-schema.json)).
- **Query & Edit Frontmatter:** Use `mdfm` (`mdfm get [-l]`, `mdfm set [--diff]`, `mdfm del`, `mdfm mv`, `mdfm fmt`, `mdfm keys`, `mdfm values`, `mdfm check [--syntax-only]`) or Taskfile shortcuts (`task add-comments -- <paths>`, `task add-tag -- <tag> <paths>`, `task remove-tag -- <tag> <paths>`) instead of `yq --front-matter` or ad-hoc YAML scripts.
- **Compile & Move Recipe:** `FILES=<path/to/cookfile> task move` (runs single-file `cook-docs` with `.cookdocs.toml` for frontmatter, `[category_tags]`, H1 `titleEmoji`, ingredient/cookware emojis, gram weights, ingredient & step cross-links, JPEG-to-WebP conversion, non-destructive merge, and `zensical.toml` nav sync, plus Pillow/PNG post-processing and spell/link checks).
- **Link Checking Note:** DO NOT run `task linkcheck` project-wide as it is excessively slow. Only use targeted link checks when necessary.

## Recipe Content & Formatting Guidelines

- **Prose Style & Tone:** Casual, friendly, encouraging, and unambiguous. Brief anecdotes or personal context in front matter or comments are welcome.
- **Personal Recipes:** Retain personal or family recipes without URLs (e.g., `Recipe Box`, `Tante Myrna Seccia`). Do not remove or deprecate them during cleanup or duplicate audits. Always consult [.agents/author_whitelist.txt](file:///home/nicholas/git/nicholaswilde/recipes/.agents/author_whitelist.txt).
- **Visual Identity:** Every recipe should feature a high-quality finished dish photograph (WebP or PNG) with `loading="lazy"`. Placeholders or generated hero images are used when source photos are unavailable.
- **Titles:** Prefix each recipe title with its corresponding emoji shortcode from [includes/emoji.yaml](file:///home/nicholas/git/nicholaswilde/recipes/includes/emoji.yaml). Always use text shortcodes (e.g. `:bread:`), never paste raw Unicode emoji characters.
- **Ingredients:** Prefix each ingredient with its corresponding emoji shortcode from `includes/emoji.yaml`. The emoji must precede the measurement (e.g., `:bread: 1/2 cup (60 g) all-purpose flour`).
- **Cookware:** Prefix each cookware item with its corresponding emoji shortcode from `includes/emoji.yaml`.
- **Measurements & Gram Conversions:**
    - Standard unit abbreviations: `Tbsp`, `tsp`, `cup`, `fl oz`, `oz`, `lbs`.
    - Volumetric to weight conversions: Provide gram conversions in parentheses for major ingredients (e.g., `2 cups (240 g) all-purpose flour`). Reference [docs/reference/measuring.md](file:///home/nicholas/git/nicholaswilde/recipes/docs/reference/measuring.md) or the King Arthur Baking Ingredient Weight Chart.
    - Exceptions: Omit gram conversions for small amounts (teaspoons/tablespoons) of spices, herbs, and seasonings.
- **Instructions:** Numbered steps focusing on concise, actionable tasks.
- **Callouts:** Use `!!! tip` for variations, suggestions, or pro-tips.
- **Sources:** All recipes must include a `## :link: Source` section at the end of the Markdown file. If a "Pancake Princess" bake-off link is provided in the source issue, include it as an additional reference.
- **Dietary Restrictions & Selection:** Recipes must be lacto-ovo vegetarian (no meat, poultry, fish, or seafood; dairy and eggs allowed). Rank candidates using a Bayesian average rating formula ([scripts/rank_recipes_bayesian.py](file:///home/nicholas/git/nicholaswilde/recipes/scripts/rank_recipes_bayesian.py)).
- **Reference Charts:** Use the Grid Cards layout (`<div class="grid cards" markdown>`) with horizontal rules (`---`) separating card titles from content.
- **Baking & Preparation Schedules:** Use Mermaid diagrams (e.g. ```` ``` mermaid \n timeline \n ... \n ``` ````) for schedules. Do NOT use `::timeline::` syntax (`neoteroi.timeline`); Zensical lacks support. In Mermaid timelines, escape colons in timestamps using `#58;` (e.g. `9#58;00 a.m. : Mix`) to avoid delimiter collision.
- **Navigation Safety:** Any removal of entries from [zensical.toml](file:///home/nicholas/git/nicholaswilde/recipes/zensical.toml) must be confirmed by the user.

## Cooklang Authoring Guidelines

Recipes are authored in `.cook` files following the Cooklang specification and project conventions:

- **Metadata:** Defined at the top with `>> key: value` (`source`, `serves`, `total time`, `image`, `tags`).
- **Inline Ingredients:** Embedded directly into the instruction steps where first used (`@ingredient{quantity%unit}`). Do NOT list ingredients separately at the top.
- **Ignored Ingredients:** Check [cook/config/ignored_ingredients.yaml](file:///home/nicholas/git/nicholaswilde/recipes/cook/config/ignored_ingredients.yaml) before tagging an item with `@`. If listed, do not tag it as an ingredient.
- **Cookware:** Use `#cookware{}` syntax (e.g., `#frying pan{}`).
- **Timers & Time Ranges:** Use `~{duration%unit}`. For time ranges, place the longest duration inside the timer block and the shortest outside using `to` (e.g., `7 to ~{8%minutes}`, never `~{7-8%minutes}`).
- **Clean Formatting:** Use standard decimals or fractions (`1.5`, `1/8`); avoid HTML entities like `&amp; 1/2`.
- **Ounces vs. Fluid Ounces (`%oz` vs. `%fl oz`):** `cook-docs` v0.9.8+ treats `%oz` as avoirdupois weight (converting directly to grams) and `%fl oz` as volume (looking up density in `includes/weights.yaml`). Use `%fl oz` for volume-measured liquids (oils, syrups, vinegars, wine, stock, juices, spirits, coffee, extracts); reserve `%oz` for solids and weight-measured baking liquids.
- **Validation:** Always validate `.cook` files with `task validate-cook FILE="path/to/recipe.cook"`.

## Markdown & Content Tabs Style Guide

For multi-serving, multi-variation, or batch recipes, use `pymdownx.tabbed` content tabs:

- **Syntax & Indentation:** Use `=== "Tab Label"` syntax. All content within the tab block must be indented with **4 spaces**.
- **Separation:** A blank line must separate the tab definition from its content, as well as successive tab blocks.
- **Naming Conventions:** Short, descriptive Title Case labels (e.g., `"9 Inch"`, `"10 Inch"`).
- **Header Nesting:** If a tab contains subsections, use indented H3 (`###`) or H4 (`####`) headers (indented 4 spaces).
- **Multi-Section Alignment:** When both ingredients and instructions have variations, use separate tab blocks under `## :salt: Ingredients` and `## :pencil: Instructions` with matching tab labels.

## Code Style Guides

### General Principles

- **Readability & Consistency:** Simple, readable code that matches existing codebase patterns.
- **Documentation:** Document *why* something is done, not just *what*. Update [scripts-registry.md](file:///.agents/skills/scripts-registry.md) for any new helper or automation script in `scripts/`.

### Python (Google Style Summary)

- **Line Length & Indentation:** 80 characters maximum line length; 4 spaces indentation (no tabs).
- **Naming:** `snake_case` for modules, functions, methods, and variables; `PascalCase` for classes; `ALL_CAPS_WITH_UNDERSCORES` for constants.
- **Docstrings:** `"""triple double quotes"""` with one-line summary and `Args:`, `Returns:`, `Raises:` sections for all public modules, functions, classes, and methods.
- **Type Annotations:** Encouraged for all public functions/APIs.
- **Executable Scripts:** Include a `main()` function called within an `if __name__ == '__main__':` block.

### JavaScript (Google Style Summary)

- **Modules & Exports:** ES modules (`import`/`export`) with named exports only (no default exports). Mandatory `.js` extensions in imports.
- **Formatting:** 2 spaces indentation; semicolons required; 80 character limit; single quotes (`'`) for string literals.
- **Variables:** Use `const` by default, `let` if reassignment needed; `var` is forbidden.
- **Equality:** Always use strict equality (`===` / `!==`).

### HTML / CSS (Google Style Summary)

- **General:** HTTPS for embedded resources; 2 spaces indentation; lowercase element names, attributes, and selectors.
- **Quotes:** Double quotes (`""`) for HTML attribute values; single quotes (`''`) for CSS attribute selectors and properties.
- **CSS Selectors & Units:** Meaningful kebab-case class names; avoid ID selectors and `!important`; omit units for `0` values (e.g., `margin: 0;`).

## Recipe Import & Issue Triage Workflow

### Recipe Import Steps

1. **Find / Scrape:** Find a high-quality lacto-ovo vegetarian source with a high Bayesian rating. For OCR sources (images/PDFs), extract text using `tesseract` or `liteparse`.
2. **Naming & Duplicates:** Use the base recipe name only. If a recipe with the same name already exists, prompt the user to choose between replacing the existing recipe or appending the author/source to the title.
3. **Draft Cooklang:** Format as `.cook` with inline ingredients, correct unit abbreviations (`Tbsp`, `tsp`), time ranges, and ignored ingredients verified.
4. **Hero Image:** Place corresponding image alongside the `.cook` file. Generate custom hero image if requested.
5. **Compile & Move:** Run `FILES=<path/to/cookfile> task move` (invokes `cook-docs` via [.cookdocs.toml](file:///home/nicholas/git/nicholaswilde/recipes/.cookdocs.toml) and [cook/recipe.md.gotmpl](file:///home/nicholas/git/nicholaswilde/recipes/cook/recipe.md.gotmpl) to emit frontmatter, `[category_tags]`, H1 `titleEmoji`, emojis from `includes/emoji.yaml`, gram weights from `includes/weights.yaml`, ingredient & step cross-links, JPEG-to-WebP conversion, non-destructive merge, and `zensical.toml` nav sync).
6. **Review Emojis & Conversions:** If new ingredients lack emoji mappings or weights, update `includes/emoji.yaml` (`task emoji-sort`) or `docs/reference/measuring.md` (`task sync-weights`) and re-run `cook-docs <path/to/cookfile>`.
7. **Verify Build:** Run `task validate` and `zensical build` to ensure error-free compilation.

### Issue Triage

- **Duplicate:** Label as `duplicate` with a link to existing `.cook` file.
- **New Recipe:** Label as `new recipe` when valid.
- **Enhancement:** Label as `enhancement` for general improvements, charts, or reference guides.
- **Commit Closing:** GitHub issues only close automatically when commits containing `Fixes #<number>` are pushed to remote repository.
