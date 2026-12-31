---
name: dedupe-zensical
description: >-
  Remove duplicate array entries in the zensical.toml configuration file. Trigger: /dedupe-zensical, 'dedupe zensical', 'remove duplicate zensical entries'.
---

# Dedupe Zensical Skill

This skill removes duplicate array entries in `zensical.toml` (such as duplicate recipe links under menu categories like `Sides = [...]`).

## Usage

When a user requests to deduplicate or remove duplicates from `zensical.toml`, you should simply run the following task:

```bash
task dedupe-zensical
```

This task runs `cook-docs nav dedupe`, which removes duplicate path and title entries within each section of `zensical.toml` while preserving comments and formatting. Pass `-- --dry-run` to preview changes (`task dedupe-zensical -- --dry-run`).

To audit `zensical.toml` for broken and duplicate entries (ignoring legacy missing entries by default), run:

```bash
task doctor:nav
# equivalent: cook-docs nav audit --ignore-rule nav_missing --strict-only nav_duplicate
```

For a standalone summary (including missing entries or unbacked docs), run:

```bash
cook-docs nav audit
cook-docs nav audit --include-unbacked-docs
```

To preview syncing rendered recipes into `zensical.toml` or removing broken local Markdown entries before confirming changes, run:

```bash
cook-docs nav sync --dry-run
cook-docs nav prune --dry-run
```
