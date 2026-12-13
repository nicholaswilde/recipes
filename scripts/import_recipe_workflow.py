#!/usr/bin/env python3

################################################################################
#
# import_recipe_workflow.py
# ----------------
# Orchestrate the recipe import workflow
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 14 Jun 2026
# @version 0.2.0
#
################################################################################

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from recipe_import_helpers import (  # noqa: E402
    fetch_issue_metadata,
    normalize_cook_file,
    postprocess_markdown,
)


def find_newest_cook_file(category=None):
    """Return the most recently modified .cook file, optionally filtered."""
    pattern = "cook/**/*.cook"
    cook_files = glob.glob(pattern, recursive=True)
    if not cook_files:
        return None
    if category:
        cook_files = [
            f for f in cook_files if f.startswith(f"cook/{category}/")
        ]
    if not cook_files:
        return None
    return max(cook_files, key=os.path.getmtime)


def get_new_markdown_path(cook_path):
    """Map a .cook path under cook/ to its compiled docs/ markdown path."""
    parts = cook_path.split(os.sep)
    try:
        idx = parts.index("cook")
        category_parts = parts[idx + 1:-1]
        category = "/".join(category_parts)
    except ValueError:
        category = "main"
    filename = os.path.splitext(parts[-1])[0]
    lower = filename.replace(" ", "-").lower()
    return os.path.join("docs", category, f"{lower}.md")


def extract_recipe_url_from_issue(issue_number):
    """Extract a recipe URL or YouTube ID from a GitHub issue body."""
    meta = fetch_issue_metadata(issue_number)
    if not meta:
        return None
    print(f"Fetched issue #{meta['issue']}: {meta['title']}")
    return meta.get("recipe_url")


def run_command(cmd, shell=False, quiet=False):
    """Execute a subprocess command and print diagnostics on failure."""
    if not quiet:
        label = cmd if shell else " ".join(cmd)
        print(f"Running command: {label}")
    result = subprocess.run(cmd, shell=shell, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Command failed with exit code {result.returncode}")
        print(f"Stdout:\n{result.stdout}")
        print(f"Stderr:\n{result.stderr}")
    return result


def is_pdf_target(value: str) -> bool:
    """Return True if value points to a PDF URL or local PDF file path."""
    path = urllib.parse.urlparse(value).path.lower()
    return path.endswith(".pdf")


def is_import_target(value: str) -> bool:
    """Return True if value looks like an import target rather than category."""
    stripped = value.lstrip("#")
    if value.startswith(("http://", "https://")):
        return True
    if stripped and stripped.isdigit():
        return True
    if is_pdf_target(value) or os.path.isfile(value):
        return True
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return not os.path.isdir(os.path.join("cook", value))
    return False


def commit_imported_recipe(
    cook_file: str,
    md_path: str,
    issue_num: str | None = None,
    quiet: bool = False,
) -> bool:
    """Stage compiled recipe artifacts and create a conventional commit."""
    recipe_name = os.path.splitext(os.path.basename(cook_file))[0]
    cook_dir = os.path.dirname(cook_file)
    lower_name = recipe_name.replace(" ", "-").lower()

    candidates = [
        cook_file,
        md_path,
        "zensical.toml",
        "includes/emoji.yaml",
        "dictionary.txt",
        "_typos.toml",
    ]
    for ci in glob.glob(f"{cook_dir}/{recipe_name}.*"):
        if not ci.endswith(".cook"):
            candidates.append(ci)
    candidates.extend(glob.glob(f"docs/assets/images/{lower_name}.*"))

    files_to_add = []
    for path in candidates:
        if path and path not in files_to_add and os.path.exists(path):
            files_to_add.append(path)

    if not files_to_add:
        return True

    add_res = run_command(["git", "add", *files_to_add], quiet=quiet)
    if add_res.returncode != 0:
        return False

    diff_res = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        capture_output=True,
        text=True,
    )
    if diff_res.returncode == 0:
        if not quiet:
            print("No staged changes to commit.")
        return True

    commit_msg = f"feat: add {recipe_name}."
    if issue_num:
        commit_msg = f"feat: add {recipe_name}. Fixes #{issue_num}."
    if not quiet:
        print(f"Committing: {commit_msg}")
    commit_res = run_command(
        ["git", "commit", "-m", commit_msg], quiet=quiet
    )
    return commit_res.returncode == 0


def _spellcheck_and_whitelist(md_path: str, quiet: bool = False) -> None:
    """Run typos on md_path and auto-whitelist proper nouns non-interactively."""
    if not shutil.which("typos"):
        print("Warning: 'typos' binary not found, skipping spellcheck.")
        return

    spellcheck_cmd = ["typos", md_path]
    is_interactive = sys.stdin.isatty() and not os.environ.get("CI")

    for _ in range(5):
        res = subprocess.run(spellcheck_cmd, capture_output=True, text=True)
        if res.returncode == 0:
            if not quiet:
                print("Spellcheck passed successfully with 0 errors.")
            break

        output = res.stderr + "\n" + res.stdout
        flagged_words = list(
            set(re.findall(r"`([^`]+)` is misspelled", output))
        )
        if not flagged_words:
            print("Spellcheck failed with unparsed output:")
            print(output)
            break

        if not quiet:
            print(f"Flagged misspelled words: {flagged_words}")

        words_to_whitelist = []
        for word in flagged_words:
            if is_interactive:
                try:
                    ans = input(
                        f"Word '{word}' flagged. Whitelist it? [y/N]: "
                    ).strip().lower()
                    if ans in ("y", "yes"):
                        words_to_whitelist.append(word)
                except (KeyboardInterrupt, EOFError):
                    print("\nInput cancelled.")
                    break
            elif word[0].isupper() or len(word) <= 2:
                if not quiet:
                    print(f"Auto-whitelisting proper noun/acronym: {word}")
                words_to_whitelist.append(word)
            elif not quiet:
                print(f"Skipping auto-whitelist for lowercase word: {word}")

        if not words_to_whitelist:
            if not quiet:
                print("No words whitelisted; manual spell fix may be needed.")
            break

        wl_cmd = ["uv", "run", "scripts/whitelist_typos.py", *words_to_whitelist]
        res_wl = subprocess.run(wl_cmd, capture_output=True, text=True)
        if res_wl.returncode != 0:
            print("Failed to run whitelist_typos.py:")
            print(res_wl.stderr)
            break
        if not quiet:
            print(f"Successfully whitelisted: {words_to_whitelist}")


def import_single(
    target: str,
    category: str | None = None,
    commit: bool = False,
    quiet: bool = False,
) -> tuple[bool, str]:
    """Import a single URL, YouTube ID, PDF, or GitHub issue target."""
    url = target
    issue_num: str | None = None
    pancake_princess_url: str | None = None
    is_applied_kitchen = False
    stripped = target.lstrip("#")
    if target.isdigit() or (target.startswith("#") and stripped.isdigit()):
        issue_num = stripped
        if not quiet:
            print(f"Input is detected as a GitHub issue number: {issue_num}")
        meta = fetch_issue_metadata(issue_num)
        extracted_url = meta.get("recipe_url") if meta else None
        if meta:
            print(f"Fetched issue #{meta['issue']}: {meta['title']}")
            pancake_princess_url = meta.get("pancake_princess_url")
            is_applied_kitchen = bool(meta.get("is_applied_kitchen"))
        if not extracted_url:
            attachments = meta.get("attachments") if meta else None
            if attachments:
                manual_cmd = [
                    "uv",
                    "run",
                    "scripts/import_manual_recipe.py",
                    "--from-issue",
                    issue_num,
                ]
                if category:
                    manual_cmd.extend(["-c", category])
                if not quiet:
                    print(
                        "\n--- Routing image issue to "
                        "import_manual_recipe.py --from-issue ---"
                    )
                res = run_command(manual_cmd, quiet=quiet)
                if res.returncode != 0:
                    return (
                        False,
                        f"Manual scaffold failed for issue #{issue_num}",
                    )
                if not quiet and res.stdout:
                    print(res.stdout.rstrip())
                return True, f"scaffolded:issue#{issue_num}"
            msg = (
                "No external recipe URL or YouTube ID found in "
                f"issue #{issue_num}"
            )
            print(f"Error: {msg}.")
            return False, msg
        url = extracted_url
        if not quiet:
            print(f"Extracted recipe URL from issue: {url}")

    if is_pdf_target(url):
        pdf_cmd = ["uv", "run", "scripts/import_pdf_workflow.py", url]
        if category:
            pdf_cmd.extend(["-c", category])
        if issue_num:
            pdf_cmd.extend(["-n", issue_num])
        if commit:
            pdf_cmd.append("--commit")
        if not quiet:
            print("\n--- Routing PDF target to import_pdf_workflow.py ---")
        res = run_command(pdf_cmd, quiet=quiet)
        if res.returncode != 0:
            return False, f"PDF workflow failed for {target}"
        return True, url

    scrape_cmd = ["uv", "run", "scripts/scrape_to_cook.py", url]
    if category:
        scrape_cmd.extend(["--category", category])

    if not quiet:
        print("\n--- Step 1: Scraping recipe to CookLang ---")
    res = run_command(scrape_cmd, quiet=quiet)
    if res.returncode != 0:
        print("Scraping failed.")
        return False, f"Scraping failed for {target}"

    cook_file = find_newest_cook_file(category)
    if not cook_file:
        msg = f"Could not locate newly created .cook file for {target}"
        print(f"Error: {msg}.")
        return False, msg
    if not quiet:
        print(f"Located new .cook file: {cook_file}")

    cook_changes = normalize_cook_file(
        cook_file, is_applied_kitchen=is_applied_kitchen
    )
    if cook_changes and not quiet:
        print(f"Normalized .cook ({', '.join(cook_changes)})")

    if not quiet:
        print("\n--- Step 2: Verifying and auto-fixing recipe emojis ---")
    run_command(
        ["uv", "run", "scripts/check_recipe_emojis.py", "--fix", cook_file],
        quiet=quiet,
    )

    if not quiet:
        print("\n--- Step 3: Running move script to compile and organize ---")
    run_command(["bash", "scripts/move.sh", cook_file], quiet=quiet)

    md_path = get_new_markdown_path(cook_path=cook_file)
    if not os.path.exists(md_path):
        msg = f"Target markdown file was not created at {md_path}"
        print(f"Error: {msg}")
        return False, msg
    if not quiet:
        print(f"Target markdown file successfully created at: {md_path}")

    md_changes = postprocess_markdown(
        md_path,
        pancake_princess_url=pancake_princess_url,
        is_applied_kitchen=is_applied_kitchen,
    )
    if md_changes and not quiet:
        print(f"Post-processed markdown ({', '.join(md_changes)})")

    if not quiet:
        print("\n--- Step 4: Running spellchecker and auto-whitelisting ---")
    _spellcheck_and_whitelist(md_path, quiet=quiet)

    if commit and not commit_imported_recipe(
        cook_file, md_path, issue_num=issue_num, quiet=quiet
    ):
        return False, f"Git commit failed for {cook_file}"

    if not quiet:
        print("\nWorkflow orchestration complete!")
    return True, md_path


def main():
    """CLI entrypoint for single or batch scrapable recipe imports."""
    parser = argparse.ArgumentParser(
        description=(
            "Orchestrate single or batch scrapable recipe imports "
            "without AI."
        )
    )
    parser.add_argument(
        "targets",
        nargs="+",
        help=(
            "One or more recipe URLs, PDF URLs, YouTube IDs, or "
            "GitHub issue numbers"
        ),
    )
    parser.add_argument(
        "-c", "--category", default=None, help="Target category override"
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Stage and commit each imported recipe automatically",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Print concise per-target status and final summary only",
    )

    args = parser.parse_args()
    targets = args.targets
    category = args.category

    # Backwards compat: `import_recipe_workflow.py <url_or_issue> [category]`
    if (
        category is None
        and len(targets) == 2
        and not is_import_target(targets[1])
    ):
        category = targets[1]
        targets = [targets[0]]

    results = []
    for target in targets:
        ok, detail = import_single(
            target, category=category, commit=args.commit, quiet=args.quiet
        )
        results.append((target, ok, detail))
        if args.quiet or len(targets) > 1:
            status = "OK" if ok else "FAIL"
            print(f"[{status}] {target} -> {detail}")

    succeeded = sum(1 for _, ok, _ in results if ok)
    if len(targets) > 1 or args.quiet:
        print(f"Batch complete: {succeeded}/{len(results)} succeeded.")

    if succeeded != len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
