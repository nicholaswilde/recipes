# Project Rules & Guidelines

<!-- rtk-begin -->
## RTK Command Guidelines

- **Git / GH:** `rtk git <cmd>`; `rtk gh <cmd> | cat` (bypass pagers).
- **Files / Search:** `rtk ls|tree|find|read`, `rtk rg` (or `rg`).
- **Tools:** `rtk typos --format brief`, `rtk lychee --no-progress [--offline] <target>`,
  `rtk taplo <fmt|lint|check>`, `rtk rumdl <check|fmt> .`, `rtk ripwire <dir> [flags]` (CLI only, no MCP).
- **Build / Test:** `rtk err` / `rtk test` (e.g. `rtk test task lint`).
- **Python / UV:** `rtk uv run <cmd|script>`, `rtk uv add|sync`. Never bare `python`, `python3`, `pip`, `uv`.
- **Exceptions:** Skip `rtk` inside `ctx_execute`/`ctx_batch`; drop `rtk` when raw bytes needed (`git diff`).
<!-- rtk-end -->

<!-- context-mode-begin -->
## Context-Mode Routing Guidelines

- **Derive, Do Not Dump:** Never dump whole files/configs via `ctx_execute`; print only needed values/matches/counts.
- **MCP:** `call_mcp_tool` (`ServerName: "context-mode_context-mode"` or `"context-mode"`):
  `ctx_execute`, `ctx_batch`, `ctx_index`, `ctx_search`, `ctx_resume`, `ctx_stats`, `ctx_doctor`.
  Keep plugin MCP server; do not duplicate in `mcp_config.json`.
- **Routing:** `ctx_execute` (`file` param for files; shell for large output), `ctx_batch` for multi-command recon,
  `ctx_index` (`url`) + `ctx_search` for web. Use `read_file` only for small ranges or exact-byte edits.
<!-- context-mode-end -->

<!-- ponytail-begin -->
## Ponytail (Lazy Senior Dev Mode) Guidelines

- **7 Rungs:** 1) YAGNI; 2) Reuse repo helpers; 3) Stdlib; 4) Native platform;
  5) Installed dep; 6) One-liner; 7) Minimum code.
- **Rules:** Fix root cause. No unrequested abstractions/deps. Deletion > addition; shortest diff wins.
  Mark corners `ponytail: <ceiling> -> <upgrade>`. Leave 1 runnable check (skip trivial one-liners).
<!-- ponytail-end -->

<!-- caveman-begin -->
## Caveman Guidelines

Terse replies: drop articles/filler/pleasantries/hedging; fragments OK; technical terms/code/paths exact.
Code/commits/PRs normal. Auto-clarity on warnings, irreversible actions, confusion.
Switch: `/caveman lite|full|ultra|wenyan`; stop: `stop caveman`.
<!-- caveman-end -->

<!-- codegraph-begin -->
## CodeGraph

If `.codegraph/` exists, use `codegraph_explore` MCP (or `codegraph explore "<query>"`) before
grep/find/read for definitions, call paths, blast radius. Skip if absent.
<!-- codegraph-end -->

<!-- serena-begin -->
## Serena Semantic Code Tools

`activate_project` if `No active project`. Inspect: `get_symbols_overview`, `find_symbol`,
`search_for_pattern`, `find_referencing_symbols`; refactor: `rename_symbol`, `safe_delete_symbol`,
`replace_symbol_body`; verify: `get_diagnostics_for_file`; memories: `read_memory`/`write_memory`/`list_memories`.
<!-- serena-end -->

<!-- headroom-begin -->
## Headroom MCP (Context Window Compression)

`headroom_compress` large payloads; `headroom_retrieve` by hash; `headroom_stats` for cache.
<!-- headroom-end -->

<!-- ripwire-begin -->
## Ripwire CLI Guidelines

`rtk ripwire <dir> [flags]` (no MCP): `--for="<task>"`, `--pack-task="<task>" --legend=compact`,
`--from-trace=FILE --legend=compact`, `--callers|callees|uses=SYM`, `--impact=SYM --legend=compact`,
`--quality-delta --legend=compact`, `--test-gate --legend=compact`, `--replace-symbol-body=SYM --edit-payload=FILE`.
<!-- ripwire-end -->

<!-- ripgrep-guidelines-begin -->
## Ripgrep Guidelines

Use `rg` / `rtk rg` instead of `grep` (`-t py`, `-l`, `-C 1`).
<!-- ripgrep-guidelines-end -->

<!-- taplo-rules-begin -->
## Taplo TOML Rules

`rtk taplo fmt` to format, `rtk taplo lint` to validate (`zensical.toml`, `.cookdocs.toml`).
<!-- taplo-rules-end -->

<!-- mdfm-rules-begin -->
## Markdown Frontmatter (`mdfm`) Rules

Run `mdfm` directly (no `rtk`). See [.agents/rules/mdfm-rules.md](.agents/rules/mdfm-rules.md).
Use `--output plain` or `-l`/`--files-only`, `--where`. Validate: `mdfm check docs/ cook/`,
`mdfm fmt --check --files-only docs/ cook/`.
<!-- mdfm-rules-end -->

<!-- uv-rules-begin -->
## Python Tooling & Execution with `uv`

Run Python via `rtk uv run <script|tool>`; never bare `python`, `python3`, `pip`, `uv`.
Sync `uv.lock` + `pyproject.toml` via `rtk uv lock|sync`; commit `uv.lock`.
<!-- uv-rules-end -->

<!-- sensitive-information-protection-begin -->
## Sensitive Information & Secret Protection

Never commit/stage `.env`, API keys, bearer tokens, passwords, private keys (`*.pem`, `*.key`).
Never `git add .` when untracked secrets exist; stage explicitly.
<!-- sensitive-information-protection-end -->

## Project Overview & Tech Stack

Recipe site built with [Zensical](zensical.toml) (MkDocs). Cooklang (`cook/**/*.cook`) compiles to
`docs/**/*.md` and deploys to GitHub Pages. Design tokens: [.agents/design.md](.agents/design.md).
Stack: [Taskfile.yaml](Taskfile.yaml), [ci.yaml](.github/workflows/ci.yaml), Docker, `uv`, `cwebp`,
`oxipng`, `rumdl`, `yamllint-rs`, `mdfm`, `shuck`, `typos`, `lychee`.

## Development Commands

- **Serve / Deps:** `task docs:deps`, `task docs:update`, `task serve` (`http://127.0.0.1:8000`), `task server`.
- **Helpers:** `task emoji-search`, `task list-ingredients` (`--json-array`), `task sync-weights`
  (`docs/reference/measuring.md` -> `includes/weights.yaml`), `task validate`,
  `task validate-cook FILE="path/to/recipe.cook"` (`--only syntax,ignored,references --ignore-rule deprecated_metadata_syntax --strict-only ignored`),
  `task doctor`, `task doctor:nav` (`cook-docs nav audit --strict`),
  `task dedupe-zensical` (`cook-docs nav dedupe`), `cook-docs nav <audit|dedupe|prune|sync>`,
  `task watch` (images, enrichment, config reload).
- **Spellcheck:** `task spellcheck-file FILE=path/to/file` (uses `dictionary.txt`; prefer over `task spellcheck`).
- **Lint:** `task lint` (`rumdl`, `yamllint`, `shuck`, `lint:frontmatter`), `task rumdl`, `task yamllint`,
  `task lint:frontmatter` (`mdfm` via `.mdfm.toml` + `.mdfm-schema.json`, `.mdfm-reference-schema.json`,
  `.mdfm-cook-schema.json`).
- **Frontmatter:** Use `mdfm` (`get|set|del|mv|fmt|keys|values|check`) or `task add-comments -- <paths>`,
  `task add-tag -- <tag> <paths>`, `task remove-tag -- <tag> <paths>` (never `yq --front-matter`).
- **Compile & Move:** `FILES=<path/to/cookfile> task move` (single-file `cook-docs` via `.cookdocs.toml` +
  `cook/recipe.md.gotmpl` -> frontmatter, `[category_tags]`, `titleEmoji`, emojis, gram weights,
  cross-links + `[ingredient_aliases]` / `canonical_alias_text`, inline-admonition notes
  (`note_style = "inline-admonition"`), WebP with native truncated JPEG recovery, PNG optimization via
  `optimize_png` / `optimize_png_level`, merge, `zensical.toml` nav sync, spell/link checks).
- **Linkcheck / CI:** Never run `task linkcheck` project-wide (too slow). Debug CI via `rtk gh ... | cat`.

## Recipe Content & Formatting Guidelines

- **Tone & Personal:** Casual prose. Keep personal/family recipes without URLs (`Recipe Box`, `Tante Myrna Seccia`);
  check `.agents/author_whitelist.txt`.
- **Visuals & Emojis:** Finished dish WebP/PNG (`loading="lazy"`) or placeholder/generated hero.
  Prefix titles, ingredients (`:bread: 1/2 cup (60 g) all-purpose flour`), cookware with shortcodes from
  [includes/emoji.yaml](includes/emoji.yaml). Always text shortcodes (`:bread:`), never raw Unicode.
- **Measurements:** Units `Tbsp`, `tsp`, `cup`, `fl oz`, `oz`, `lbs`. Grams in `()` for major ingredients
  from [docs/reference/measuring.md](docs/reference/measuring.md) or King Arthur chart;
  omit grams for small spice/herb `tsp`/`Tbsp` amounts.
- **Structure & Diet:** Numbered steps, `!!! tip` callouts, `## :link: Source` at end
  (include Pancake Princess bake-off link if in issue). Lacto-ovo vegetarian, scratch-made
  (avoid commercial mixes/packets/instant pudding). Rank via `scripts/rank_recipes_bayesian.py`.
- **Substitutions:**
    - `terasi` (shrimp paste/belacan) -> `[Vegetarian Terasi](../ingredients/vegetarian-terasi.md)`
      (adjust relative path) in ingredients & instructions; never plain ingredient.
    - `sambal oelek` / `sambal ulek` -> `[Sambal Oelek](../sauces-and-dressings/gravy-and-savory-sauces/sambal-oelek.md)`
      (adjust relative path) in ingredients & instructions; never plain ingredient.
    - `cashew cream` (alias for `Cashew Crema`) -> `[Cashew Crema](../sauces-and-dressings/dips-and-spreads/cashew-crema.md)`
      (adjust relative path) in ingredients & instructions when used as a standalone ingredient/topping
      (skip when recipe makes cashew cream inline).
- **Tags (`must-try` vs `favorite`):** Never add `must-try` if `favorite` exists. When asked what to try next,
  query `must-try` excluding `favorite` (filter by category if requested).
- **Special Blocks & Nav:** Charts use `<div class="grid cards" markdown>` + `---`. Baking schedules use Mermaid
  `timeline` (not `::timeline::`), escaping timestamp colons as `#58;` (`9#58;00 a.m. : Mix`).
  Confirm with user before removing entries from `zensical.toml`.

## Cooklang Authoring Guidelines

- **Metadata:** Top `>> key: value` (`source`, `serves`, `total time`, `image`, `tags`) or YAML frontmatter.
- **Ingredients & Prep:** Inline in steps (`@ingredient{qty%unit}`), never separate list at top.
  Group prep in name (`@pickling cucumbers sliced 1/4-inch thick{1.5%lbs}`).
  Check [cook/config/ignored_ingredients.yaml](cook/config/ignored_ingredients.yaml) before `@`-tagging.
- **Cookware & Timers:** `#cookware{}`; `~{duration%unit}`; `~{7-8%minutes}` / `~{7—8%minutes}` ranges supported natively by
  `cook-docs` v0.10.4 (`sumTimers` uses the upper bound for timer ranges and formats hour totals as
  `X hours Y minutes`, and `toGrams` converts both bounds for quantity ranges).
  Optional items (`@?`, `#?`), fixed unscaled quantities (`=`), cookware notes/aliases (`#bowl|mixing bowl{}(chilled)`),
  file-based recipe references (`@./`, `@../`), sections (`== Section ==`), standalone notes (`> note` and
  `[!tip]`/`[!warning]`/`[!note]` callouts rendered inline via `note_style = "inline-admonition"`, Proposal 0022 `.cook`
  note links), and prep notes (`@ingredient{qty%unit}(prep note)`) supported. Use decimals/fractions (`1.5`, `1/8`),
  no HTML entities (`&amp;`).
- **Ounces:** `%oz` = avoirdupois weight -> grams; `%fl oz` = volume -> `includes/weights.yaml` lookup
  (`%fl oz` for volume-measured liquids; `%oz` for solids/weight-measured baking liquids).
- **Validate:** Run `task validate-cook FILE="path/to/recipe.cook"` before compiling/committing manual edits.

## Markdown & Content Tabs Style Guide

Use `pymdownx.tabbed` (`=== "Tab Label"`), 4-space indented content, blank line before content and between tab
blocks, Title Case labels (`"9 Inch"`), indented H3/H4, matching labels in Ingredients & Instructions.

## Code Style Guides

- **General:** Simple code; comment *why*. Update `.agents/skills/scripts-registry/SKILL.md` for new `scripts/`.
- **Python:** 80-char, 4-space, `snake_case`/`PascalCase`/`ALL_CAPS`, Google docstrings (`Args:`, `Returns:`,
  `Raises:`), type annotations, `main()` under `if __name__ == '__main__':`.
- **JS:** ES modules (named exports, `.js` ext), 2-space, `;`, 80-char, `'`, `const`/`let` (no `var`), `===`/`!==`.
- **HTML / CSS:** HTTPS embeds, 2-space, lowercase, `""` HTML / `''` CSS, kebab-case, no IDs/`!important`, unitless `0`.

## Recipe Import & Issue Triage Workflow

### Recipe Import Steps

1. **Find / Scrape:** Prefer `rtk uv run scripts/import_recipe_workflow.py <URL_or_issue> [category]` or
   `import_pdf_workflow.py`. On HTTP 403, anti-bot challenge, or empty JSON-LD during scraping/ranking, start
   or spin up local Browserless Chromium on `:3000`:
   `curl -sf --max-time 2 http://localhost:3000/json/version >/dev/null || docker start browserless 2>/dev/null || docker run -d --name browserless -p 3000:3000 -e CONCURRENT=5 -e DEFAULT_BLOCK_ADS=true ghcr.io/browserless/chromium`
   Wait for `/json/version`, retry (`scrape_to_cook.py`, `rank_recipe_urls.py`, `import_recipe_workflow.py`
   auto-use `BROWSERLESS_URL=http://localhost:3000`), then run `docker stop browserless` when scraping finishes.
   For OCR/images/truly unscrapable sites, run `lit parse` inside `ctx_execute`.
2. **Naming & Duplicates:** Base recipe name only; if duplicate exists, ask user to replace or append author/source.
3. **Draft & Validate:** Draft `.cook`; validate with `task validate-cook`.
4. **Hero Image & Applied Kitchen:**
    - Issue `Hero Image` checkbox (`- [X]`/`- [x] Generate hero image`): generate custom hero image when checked;
      skip AI image when unchecked unless requested.
    - `Applied Kitchen` source: add `applied-kitchen` tag; when imported from issue image, always generate
      custom hero image instead of reusing issue image.
5. **Compile & Move:** `FILES=<path/to/cookfile> task move` (or `import_manual_recipe.py` / `import_recipe_workflow.py`).
6. **Emojis, Weights & Build:** Only on error/warning, update `includes/emoji.yaml` (`check_recipe_emojis.py --fix` /
   `task emoji-sort`) or `docs/reference/measuring.md` (`task sync-weights`), re-run `cook-docs`,
   verify `task validate` + `zensical build`.
7. **Token Discipline:** Never read `zensical.toml`, `includes/emoji.yaml`, `includes/weights.yaml`, or
   `dictionary.txt` whole into context; let `cook-docs`/`check_recipe_emojis.py` handle or query via
   `ctx_execute`/`rtk rg`.

### Issue Triage

- Labels: `duplicate` (link existing `.cook`), `new recipe`, `enhancement`.
  Issues auto-close only when commits with `Fixes #<number>` are pushed to remote.
