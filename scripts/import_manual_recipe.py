#!/usr/bin/env python3

################################################################################
#
# import_manual_recipe.py
# ----------------
# Orchestrate the manual recipe import workflow
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 25 Jun 2026
# @version 0.1.0
#
################################################################################

import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from recipe_import_helpers import (  # noqa: E402
    extract_issue_section,
    extract_recipe_name_from_issue,
    fetch_issue_metadata,
    normalize_cook_file,
    postprocess_markdown,
)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_SPINNER_RE = re.compile(r"^[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏\s]*(?:Parsing\.{0,3})?$")


def check_hero_image_requested(issue_number):
    meta = fetch_issue_metadata(issue_number)
    return bool(meta and meta.get("hero_image_requested"))

def find_categories():
    cook_dir = "cook"
    if not os.path.exists(cook_dir):
        return []
    categories = []
    for root, dirs, files in os.walk(cook_dir):
        # Skip hidden folders or config
        dirs[:] = [d for d in dirs if not d.startswith('.') and d != 'config']
        for d in dirs:
            rel = os.path.relpath(os.path.join(root, d), cook_dir)
            categories.append(rel)
    return sorted(categories)

def get_new_markdown_path(cook_path):
    parts = cook_path.split(os.sep)
    try:
        idx = parts.index("cook")
        category_parts = parts[idx+1:-1]
        category = "/".join(category_parts)
    except ValueError:
        category = "main"
    filename = os.path.splitext(parts[-1])[0]
    lower = filename.replace(" ", "-").lower()
    return os.path.join("docs", category, f"{lower}.md")

def run_command(cmd, shell=False):
    print(f"Running command: {' '.join(cmd) if not shell else cmd}")
    result = subprocess.run(cmd, shell=shell, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Command failed with exit code {result.returncode}")
        print(f"Stdout:\n{result.stdout}")
        print(f"Stderr:\n{result.stderr}")
    return result

def _is_interactive() -> bool:
    """Return True when stdin/stdout are interactive TTYs outside CI."""
    return (
        sys.stdin.isatty()
        and sys.stdout.isatty()
        and not os.environ.get("CI")
    )


def find_lit_binary() -> str | None:
    """Locate the liteparse (`lit`) binary on PATH or ~/.local/bin."""
    found = shutil.which("lit")
    if found:
        return found
    local_lit = os.path.expanduser("~/.local/bin/lit")
    return local_lit if os.path.isfile(local_lit) else None


def download_attachment(url: str, dest_dir: str, index: int) -> str:
    """Download an issue attachment URL into dest_dir.

    Args:
        url: Attachment URL.
        dest_dir: Target directory path.
        index: 1-based attachment index.

    Returns:
        Path to the saved local image file.
    """
    os.makedirs(dest_dir, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        data = resp.read()

    if "png" in ctype:
        ext = ".png"
    elif "webp" in ctype:
        ext = ".webp"
    else:
        ext = ".jpg"

    dest_path = os.path.join(dest_dir, f"attachment-{index}{ext}")
    with open(dest_path, "wb") as f:
        f.write(data)
    return dest_path


def ocr_image(image_path: str, lit_bin: str | None) -> str:
    """Run local `lit parse` OCR on an image and return cleaned text.

    Args:
        image_path: Local path to the image file.
        lit_bin: Resolved path to `lit` binary, or None.

    Returns:
        Cleaned OCR text, or empty string if unavailable/failed.
    """
    if not lit_bin or not os.path.isfile(image_path):
        return ""
    res = subprocess.run(
        [lit_bin, "parse", image_path], capture_output=True, text=True
    )
    if res.returncode != 0:
        return ""
    raw = _ANSI_RE.sub("", res.stdout)
    lines: list[str] = []
    for line in raw.splitlines():
        if "\r" in line:
            line = line.rsplit("\r", 1)[-1]
        stripped = line.strip()
        if not stripped or _SPINNER_RE.fullmatch(stripped):
            continue
        lines.append(line.rstrip())
    return "\n".join(lines).strip()


def _clean_issue_notes(body: str) -> list[str]:
    """Strip form boilerplate and image tags from issue body for comments."""
    cleaned = re.sub(r"<img\b[^>]*>", "", body or "", flags=re.IGNORECASE)
    cleaned = re.sub(
        r"!\[[^\]]*\]\([^)]+\)", "", cleaned, flags=re.IGNORECASE
    )
    skip_headings = {
        "### hero image",
        "### recipe name",
        "### source url (optional)",
        "### source url",
    }
    notes: list[str] = []
    skip_section = False
    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        lower = line.lower()
        if lower.startswith("### "):
            skip_section = lower in skip_headings
            if not skip_section and lower not in (
                "### recipe image",
                "### transcription / notes (optional)",
                "### transcription / notes",
            ):
                notes.append(line)
            continue
        if skip_section:
            continue
        if not line or line == "_No response_":
            continue
        if re.match(r"^-\s*\[[xX ]\]\s*Generate hero image$", line):
            continue
        notes.append(line)
    return notes


def _select_category(category: str | None, *, allow_empty: bool = False) -> str:
    """Resolve category from argument or interactive prompt."""
    if category:
        return category
    categories = find_categories()
    if _is_interactive() and categories:
        print("\nAvailable categories:")
        for idx, cat in enumerate(categories, 1):
            print(f"  {idx:2d}. {cat}")
        prompt = f"\nSelect a category number (1-{len(categories)}) or name"
        if allow_empty:
            prompt += " (leave blank for cook/)"
        prompt += ": "
        try:
            ans = input(prompt).strip()
            if ans.isdigit():
                idx = int(ans) - 1
                if 0 <= idx < len(categories):
                    return categories[idx]
            elif ans:
                return ans
            elif allow_empty:
                return ""
        except (KeyboardInterrupt, EOFError):
            print("\nOperation cancelled.")
            sys.exit(1)
    if allow_empty:
        return ""
    print(
        "Error: Category is required. "
        "Please specify with --category or run interactively."
    )
    sys.exit(1)


def scaffold_from_issue(
    issue_number: str,
    category: str | None = None,
    *,
    open_editor: bool = False,
    force: bool = False,
) -> str:
    """Scaffold a CookLang draft from a GitHub issue with image attachments.

    Args:
        issue_number: GitHub issue number.
        category: Optional target category under `cook/`.
        open_editor: Open the created draft in `$EDITOR` when interactive.
        force: Overwrite an existing draft `.cook` file if present.

    Returns:
        Path to the created `.cook` draft file.
    """
    meta = fetch_issue_metadata(issue_number, include_body=True)
    if not meta:
        sys.exit(1)

    issue_str = meta["issue"]
    title = meta.get("title", "")
    body = meta.get("body", "")
    attachments = meta.get("attachments") or []
    is_applied_kitchen = bool(meta.get("is_applied_kitchen"))
    hero_requested = bool(
        meta.get("hero_image_requested") or is_applied_kitchen
    )

    recipe_name = extract_recipe_name_from_issue(title, body, issue_str)
    source_hint = extract_issue_section(
        body, r"Source URL(?:\s*\(Optional\))?"
    )
    if not source_hint and is_applied_kitchen:
        source_hint = "Applied Kitchen"

    resolved_cat = _select_category(category, allow_empty=True)
    target_dir = (
        os.path.join("cook", resolved_cat) if resolved_cat else "cook"
    )
    os.makedirs(target_dir, exist_ok=True)
    draft_path = os.path.join(target_dir, f"{recipe_name}.cook")

    if os.path.exists(draft_path) and not force:
        print(
            f"Error: Draft file already exists at '{draft_path}'. "
            "Pass --force to overwrite."
        )
        sys.exit(1)

    dl_dir = os.path.join(tempfile.gettempdir(), f"recipe-issue-{issue_str}")
    lit_bin = find_lit_binary()
    downloaded_imgs: list[str] = []
    ocr_blocks: list[tuple[str, str]] = []

    for idx, url in enumerate(attachments, 1):
        try:
            img_path = download_attachment(url, dl_dir, idx)
            downloaded_imgs.append(img_path)
            ocr_text = ocr_image(img_path, lit_bin)
            if ocr_text:
                ocr_blocks.append((img_path, ocr_text))
        except Exception as exc:
            print(f"Warning: Failed to download attachment {idx} ({url}): {exc}")

    notes = _clean_issue_notes(body)
    lines = ["---"]
    lines.append(f"source: {source_hint}" if source_hint else "source: ")
    lines.extend([
        "servings: ",
        "prep time: ",
        "cook time: ",
        "total time: ",
    ])
    if is_applied_kitchen:
        lines.extend(["tags:", "  - applied-kitchen"])
    else:
        lines.append("tags: []")
    lines.extend([
        "---",
        "",
        f"-- TODO: Draft CookLang steps for '{recipe_name}' (Issue #{issue_str}).",
        f"-- Issue: {title}",
        (
            "-- Hero image: requested (generate 1:1 hero; do not reuse attachment)"
            if hero_requested
            else "-- Hero image: not requested (reuse dish photo with -i if usable)"
        ),
    ])
    for img_path in downloaded_imgs:
        lines.append(f"-- Attachment: {img_path}")
    if notes:
        lines.append("--")
        lines.append("-- Issue Notes:")
        for note in notes:
            lines.append(f"-- {note}")
    if ocr_blocks:
        for img_path, ocr_text in ocr_blocks:
            lines.append("--")
            lines.append(f"-- OCR ({os.path.basename(img_path)}):")
            for ocr_line in ocr_text.splitlines():
                lines.append(f"-- {ocr_line}")
    lines.append("")

    with open(draft_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    if open_editor and _is_interactive():
        editor = os.environ.get("EDITOR", "vi")
        subprocess.run([editor, draft_path])

    print(f"\nScaffolded draft: {draft_path}")
    if downloaded_imgs:
        print(f"Downloaded image(s): {', '.join(downloaded_imgs)}")
    if hero_requested:
        print("Hero image status: Hero image requested (generate custom 1:1 hero)")
    else:
        print("Hero image status: No AI hero requested")

    cat_flag = f" -c {resolved_cat}" if resolved_cat else ""
    img_flag = (
        f' -i "{downloaded_imgs[0]}"'
        if downloaded_imgs and not hero_requested
        else ""
    )
    print("\nNext step (local compile):")
    print(
        f'  task import-manual -- "{draft_path}"{img_flag}'
        f"{cat_flag} -n {issue_str} --commit"
    )
    hero_hint = ", generate hero image" if hero_requested else ""
    print("\nOr hand off to AI:")
    print(
        f'  Finish importing "{draft_path}" for issue #{issue_str}{hero_hint}'
    )
    return draft_path


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import a manual/image-based recipe (.cook file + optional image) "
            "or scaffold a draft from a GitHub issue."
        )
    )
    parser.add_argument(
        "cook_file",
        nargs="?",
        default=None,
        help="Path to the input .cook file",
    )
    parser.add_argument("-i", "--image", help="Path to the recipe hero image (optional)")
    parser.add_argument("-c", "--category", help="Target category (e.g. breakfast, breads, desserts, etc.)")
    parser.add_argument("-n", "--issue", help="GitHub issue number to close/link (optional)")
    parser.add_argument("--commit", action="store_true", help="Automatically commit the imported recipe")
    parser.add_argument(
        "--from-issue",
        metavar="ISSUE",
        help="Scaffold a CookLang draft from a GitHub issue with image attachments",
    )
    parser.add_argument(
        "--edit",
        action="store_true",
        help="Open the scaffolded draft in $EDITOR (with --from-issue)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing draft .cook file (with --from-issue)",
    )

    args = parser.parse_args()

    if args.from_issue:
        scaffold_from_issue(
            args.from_issue,
            args.category,
            open_editor=args.edit,
            force=args.force,
        )
        return

    if not args.cook_file:
        parser.error("either cook_file or --from-issue is required")

    issue_meta = fetch_issue_metadata(args.issue) if args.issue else None
    is_applied_kitchen = bool(
        issue_meta and issue_meta.get("is_applied_kitchen")
    )
    pancake_princess_url = (
        issue_meta.get("pancake_princess_url") if issue_meta else None
    )
    hero_requested = bool(
        issue_meta
        and (issue_meta.get("hero_image_requested") or is_applied_kitchen)
    )

    if args.issue and not args.image and hero_requested:
        print(
            f"\nWarning: Issue #{args.issue} requires a generated hero image, "
            "but no image was supplied with -i."
        )
        print(
            "Please generate a hero image using the generate-hero-image "
            "skill first.\n"
        )
    
    cook_file = args.cook_file
    if not os.path.exists(cook_file):
        print(f"Error: cook file '{cook_file}' not found.")
        sys.exit(1)
        
    recipe_filename = os.path.basename(cook_file)
    recipe_name = os.path.splitext(recipe_filename)[0]
    
    # Infer/prompt category
    category = args.category
    abs_cook_file = os.path.abspath(cook_file)
    abs_repo_root = os.path.abspath(os.getcwd())
    cook_dir = os.path.join(abs_repo_root, "cook")
    
    if not category:
        if abs_cook_file.startswith(cook_dir):
            rel_path = os.path.relpath(abs_cook_file, cook_dir)
            parts = rel_path.split(os.sep)
            if len(parts) > 1:
                category = "/".join(parts[:-1])
                print(f"Inferred category '{category}' from file location.")
                
    if not category:
        category = _select_category(None, allow_empty=False)
        
    target_cook_dir = os.path.join("cook", category)
    os.makedirs(target_cook_dir, exist_ok=True)
    target_cook_path = os.path.join(target_cook_dir, recipe_filename)
    
    # Copy/move .cook file if it's not already there
    if os.path.abspath(cook_file) != os.path.abspath(target_cook_path):
        print(f"Copying '{cook_file}' to '{target_cook_path}'")
        shutil.copy2(cook_file, target_cook_path)
        
    # If image is specified, copy it to cook/category/{recipe_name}.jpg or .png
    if args.image:
        img_src = args.image
        if not os.path.exists(img_src):
            print(f"Warning: Image file '{img_src}' not found. Skipping image.")
        else:
            _, img_ext = os.path.splitext(img_src.lower())
            if img_ext in ['.jpeg', '.jpg']:
                img_ext = '.jpg'
            elif img_ext not in ['.png', '.webp']:
                print(f"Warning: Image extension '{img_ext}' is not .jpg, .png, or .webp. Using .jpg extension.")
                img_ext = '.jpg'
            target_img_path = os.path.join(target_cook_dir, f"{recipe_name}{img_ext}")
            if os.path.abspath(img_src) != os.path.abspath(target_img_path):
                print(f"Copying image '{img_src}' to '{target_img_path}'")
                shutil.copy2(img_src, target_img_path)
            else:
                print(f"Image already at '{target_img_path}'")

    cook_changes = normalize_cook_file(
        target_cook_path, is_applied_kitchen=is_applied_kitchen
    )
    if cook_changes:
        print(f"Normalized .cook ({', '.join(cook_changes)})")

    # Step 2: Ensure recipe emojis are mapped before cook-docs compiles
    print("\n--- Step 2: Verifying and auto-fixing recipe emojis ---")
    emoji_cmd = ["uv", "run", "scripts/check_recipe_emojis.py", "--fix", target_cook_path]
    run_command(emoji_cmd)

    # Step 3: Run move.sh (cook-docs compile, emojis, weights, links, merge, header emoji, nav)
    print("\n--- Step 3: Running move script to compile and organize ---")
    res = run_command(["bash", "scripts/move.sh", target_cook_path])
    if res.returncode != 0:
        print("move.sh failed.")
        sys.exit(1)

    md_path = get_new_markdown_path(cook_path=target_cook_path)
    if not os.path.exists(md_path):
        print(f"Error: Target markdown file was not created at {md_path}")
        sys.exit(1)
    print(f"Target markdown file successfully created at: {md_path}")

    md_changes = postprocess_markdown(
        md_path,
        pancake_princess_url=pancake_princess_url,
        is_applied_kitchen=is_applied_kitchen,
    )
    if md_changes:
        print(f"Post-processed markdown ({', '.join(md_changes)})")

    # Step 4: Run spellcheck & whitelist
    print("\n--- Step 4: Running spellchecker and auto-whitelisting proper nouns ---")
    run_command(["uv", "run", "scripts/generate_typos_config.py"])
    spellcheck_cmd = ["typos", md_path]
    
    max_iterations = 5
    for iteration in range(max_iterations):
        res = subprocess.run(spellcheck_cmd, capture_output=True, text=True)
        if res.returncode == 0:
            print("Spellcheck passed successfully with 0 errors.")
            break
            
        # Parse output for misspelled words
        output = res.stderr + "\n" + res.stdout
        flagged_words = re.findall(r"`([^`]+)` is misspelled", output)
        flagged_words = list(set(flagged_words))
        
        if not flagged_words:
            print("Spellcheck failed, but no specific misspelled words could be parsed from output:")
            print(output)
            break
            
        print(f"Flagged misspelled words: {flagged_words}")
        
        words_to_whitelist = []
        is_interactive = _is_interactive()
        
        for word in flagged_words:
            if is_interactive:
                try:
                    ans = input(f"Word '{word}' flagged. Whitelist it? [y/N]: ").strip().lower()
                    if ans in ('y', 'yes'):
                        words_to_whitelist.append(word)
                except (KeyboardInterrupt, EOFError):
                    print("\nInput cancelled.")
                    break
            else:
                if word[0].isupper() or len(word) <= 2:
                    print(f"Auto-whitelisting detected proper noun/acronym: {word}")
                    words_to_whitelist.append(word)
                else:
                    print(f"Skipping auto-whitelist for lowercase word: {word}")
                    
        if not words_to_whitelist:
            print("No words selected for whitelisting. Spelling check needs manual fixing.")
            break
            
        whitelist_cmd = ["uv", "run", "scripts/whitelist_typos.py"] + words_to_whitelist
        res_wl = subprocess.run(whitelist_cmd, capture_output=True, text=True)
        if res_wl.returncode != 0:
            print("Failed to run whitelist_typos.py:")
            print(res_wl.stderr)
            break
        print(f"Successfully whitelisted: {words_to_whitelist}")

    print("\nImport orchestration complete!")
    
    # Step 6: Git commit options
    should_commit = args.commit
    is_interactive = _is_interactive()
    if not should_commit and is_interactive:
        try:
            ans = input("Would you like to commit the imported recipe changes now? [y/N]: ").strip().lower()
            if ans in ('y', 'yes'):
                should_commit = True
        except (KeyboardInterrupt, EOFError):
            pass
            
    if should_commit:
        issue_num = args.issue
        if not issue_num and is_interactive:
            gh_available = shutil.which("gh") is not None
            if gh_available:
                first_word = recipe_name.split()[0] if recipe_name else ""
                if first_word:
                    print(f"Searching GitHub issues for '{first_word}'...")
                    subprocess.run(["gh", "issue", "list", "-S", first_word])
            try:
                ans_issue = input("Enter the issue number that corresponds to the commit (leave blank to skip): ").strip()
                if ans_issue:
                    ans_issue = ans_issue.lstrip("#")
                    if ans_issue.isdigit():
                        issue_num = ans_issue
            except (KeyboardInterrupt, EOFError):
                pass
                
        lower_name = recipe_name.replace(" ", "-").lower()
        image_files = glob.glob(f"docs/assets/images/{lower_name}.*")
        
        files_to_add = [
            target_cook_path,
            md_path,
            "zensical.toml",
            "includes/emoji.yaml",
            "dictionary.txt",
            "_typos.toml"
        ]
        
        cook_images = glob.glob(f"{target_cook_dir}/{recipe_name}.*")
        for ci in cook_images:
            if not ci.endswith(".cook"):
                files_to_add.append(ci)
                
        for img in image_files:
            files_to_add.append(img)
            
        add_cmds = ["git", "add"]
        for f in files_to_add:
            if os.path.exists(f):
                add_cmds.append(f)
                
        run_command(add_cmds)
        
        commit_msg = f"feat: add {recipe_name}"
        if issue_num:
            commit_msg += f". Fixes #{issue_num}."
        else:
            commit_msg += "."
            
        print(f"Committing with message: {commit_msg}")
        run_command(["git", "commit", "-m", commit_msg])
        print("Successfully committed!")

if __name__ == "__main__":
    main()
