#!/usr/bin/env python3

################################################################################
#
# recipe_import_helpers.py
# ----------------
# Shared deterministic helpers for recipe import orchestrators
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 13 Dec 2026
# @version 0.1.0
#
################################################################################

import argparse
import json
import os
import re
import subprocess
import sys

VEGETARIAN_TERASI_DOC = "docs/ingredients/vegetarian-terasi.md"
SAMBAL_OELEK_DOC = (
    "docs/sauces-and-dressings/gravy-and-savory-sauces/sambal-oelek.md"
)
CASHEW_CREMA_DOC = (
    "docs/sauces-and-dressings/dips-and-spreads/cashew-crema.md"
)

_PROTECTED_SPAN_RE = re.compile(
    r"```[\s\S]*?```"
    r"|`[^`\n]+`"
    r"|^\[[^\]]+\]:.*$"
    r"|!?\[[^\]\n]*\]\([^)\n]*\)"
    r"|^#{1,6}\s+.*$"
    r"|https?://\S+",
    re.MULTILINE,
)

_TERASI_COOK_RE = re.compile(
    r"@(?:terasi|shrimp\s+paste|belacan|trassi)\{", re.IGNORECASE
)
_SAMBAL_COOK_RE = re.compile(r"@sambal\s+ulek\{", re.IGNORECASE)
_TERASI_MD_RE = re.compile(
    r"\b(?:vegetarian\s+terasi|terasi|shrimp\s+paste|belacan|trassi)\b",
    re.IGNORECASE,
)
_SAMBAL_MD_RE = re.compile(r"\bsambal\s+(?:oelek|ulek)\b", re.IGNORECASE)
_CASHEW_CREAM_COOK_RE = re.compile(r"@cashew\s+cream\{", re.IGNORECASE)
_CASHEW_CREAM_MD_RE = re.compile(r"\bcashew\s+cre(?:am|ma)\b", re.IGNORECASE)
_INLINE_CASHEW_CREAM_NUT_RE = re.compile(r"\bcashews\b", re.IGNORECASE)
_INLINE_CASHEW_CREAM_TOOL_RE = re.compile(
    r"\b(?:blender|food\s+processor)\b", re.IGNORECASE
)


_YOUTUBE_ID_RE = re.compile(
    r"(?<![A-Za-z0-9_-])([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])"
)
_NON_YT_TOKEN_RE = re.compile(
    r"[A-Za-z][a-z]*(?:-[a-z]+)*|[A-Z]+(?:-[A-Z]+)*|[-_\d]+"
)


def _extract_youtube_id(body: str) -> str | None:
    """Extract a bare 11-char YouTube video ID from issue body text."""
    stripped = re.sub(r"https?://\S+|<[^>]+>", " ", body)
    for match in _YOUTUBE_ID_RE.finditer(stripped):
        token = match.group(1)
        if _NON_YT_TOKEN_RE.fullmatch(token):
            continue
        return token
    return None


def extract_issue_section(body: str, heading_pattern: str) -> str:
    """Extract content under a Markdown H3 section in a GitHub issue body.

    Args:
        body: Raw issue body Markdown.
        heading_pattern: Regex matching the H3 heading text.

    Returns:
        Trimmed section body, or empty string if missing or '_No response_'.
    """
    pat = re.compile(
        rf"^###\s+{heading_pattern}\s*$\n(.*?)(?=^###\s+|\Z)",
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    match = pat.search(body or "")
    if not match:
        return ""
    content = match.group(1).strip()
    if content == "_No response_":
        return ""
    return content


def extract_recipe_name_from_issue(
    title: str, body: str, issue_str: str
) -> str:
    """Derive a sanitized recipe filename stem from issue body or title.

    Args:
        title: GitHub issue title.
        body: GitHub issue body.
        issue_str: Issue number string used as fallback.

    Returns:
        Sanitized recipe name suitable for a `.cook` filename.
    """
    section = extract_issue_section(body, r"Recipe Name")
    raw_name = ""
    for line in section.splitlines():
        if line.strip():
            raw_name = line.strip()
            break
    if not raw_name:
        raw_name = re.sub(
            r"^\[?Recipe\]?\s*:?\s*", "", title or "", flags=re.IGNORECASE
        ).strip()
    sanitized = raw_name.replace("/", "-")
    sanitized = re.sub(r'[:*?"<>|\\]', "", sanitized)
    sanitized = re.sub(r"\s+", " ", sanitized).strip()
    return sanitized or f"Issue {issue_str} Recipe"


def fetch_issue_metadata(
    issue_number: str | int, *, include_body: bool = False
) -> dict | None:
    """Fetch and parse GitHub issue metadata in a single gh CLI call.

    Args:
        issue_number: Issue number (with or without leading '#').
        include_body: Include raw issue body in returned dict when True.

    Returns:
        Compact dict with extracted URLs, flags, and labels, or None on error.
    """
    issue_str = str(issue_number).lstrip("#")
    try:
        cmd = [
            "gh",
            "issue",
            "view",
            issue_str,
            "--json",
            "title,body,labels",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
    except Exception as exc:
        print(f"Error fetching/parsing GitHub issue #{issue_str}: {exc}")
        return None

    title = data.get("title", "") or ""
    body = data.get("body", "") or ""
    raw_urls = re.findall(r"https?://[^\s)\]\"'>]+", body)
    urls = [u.rstrip(".,;:") for u in raw_urls]

    attachments = [u for u in urls if "github.com/user-attachments" in u]
    external_urls = [u for u in urls if "github.com/" not in u]
    pp_urls = [u for u in external_urls if "thepancakeprincess.com" in u.lower()]
    non_pp_urls = [u for u in external_urls if u not in pp_urls]

    recipe_url: str | None = None
    if non_pp_urls:
        recipe_url = non_pp_urls[0]
    elif pp_urls:
        recipe_url = pp_urls[0]
    else:
        recipe_url = _extract_youtube_id(body)

    pancake_princess_url = (
        pp_urls[0] if pp_urls and pp_urls[0] != recipe_url else None
    )
    hero_requested = bool(
        re.search(r"-\s*\[[xX]\]\s*Generate hero image", body)
    )
    is_applied = bool(
        re.search(r"applied\s+kitchen", f"{title}\n{body}", re.IGNORECASE)
    )
    labels = [
        lbl["name"]
        for lbl in data.get("labels", [])
        if isinstance(lbl, dict) and lbl.get("name")
    ]

    meta = {
        "issue": issue_str,
        "title": title,
        "recipe_url": recipe_url,
        "pancake_princess_url": pancake_princess_url,
        "attachments": attachments,
        "hero_image_requested": hero_requested,
        "is_applied_kitchen": is_applied,
        "labels": labels,
    }
    if include_body:
        meta["body"] = body
    return meta


def _ensure_yaml_tag(frontmatter: str, tag: str) -> tuple[str, bool]:
    """Ensure tag exists in YAML frontmatter block without duplicating it."""
    bullet_pat = re.compile(
        rf"^\s*-\s*['\"]?{re.escape(tag)}['\"]?\s*$", re.MULTILINE
    )
    inline_pat = re.compile(
        rf"^tags:\s*\[[^\]]*\b{re.escape(tag)}\b[^\]]*\]", re.MULTILINE
    )
    if bullet_pat.search(frontmatter) or inline_pat.search(frontmatter):
        return frontmatter, False

    lines = frontmatter.splitlines()
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith("tags:"):
            continue
        rest = stripped[len("tags:"):].strip()
        if rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            items = [x.strip() for x in inner.split(",") if x.strip()]
            items.append(tag)
            lines[idx] = f"tags: [{', '.join(items)}]"
            return "\n".join(lines), True

        end = idx + 1
        while end < len(lines) and re.match(r"^\s+-\s+", lines[end]):
            end += 1
        existing = [
            re.sub(r"^\s+-\s+", "", lines[i]).strip().strip("'\"")
            for i in range(idx + 1, end)
        ]
        insert_at = end
        for offset, val in enumerate(existing):
            if tag.lower() < val.lower():
                insert_at = idx + 1 + offset
                break
        lines.insert(insert_at, f"  - {tag}")
        return "\n".join(lines), True

    lines.extend(["tags:", f"  - {tag}"])
    return "\n".join(lines), True


def normalize_cook_file(
    cook_path: str, *, is_applied_kitchen: bool = False
) -> list[str]:
    """Normalize .cook ingredients and Applied Kitchen metadata tag.

    Args:
        cook_path: Path to the .cook file.
        is_applied_kitchen: Whether issue/source indicates Applied Kitchen.

    Returns:
        List of applied change identifiers.
    """
    if not os.path.isfile(cook_path):
        return []

    with open(cook_path, "r", encoding="utf-8") as f:
        text = f.read()

    changes: list[str] = []
    base = os.path.basename(cook_path).lower()

    if base != "vegetarian terasi.cook":
        updated = _TERASI_COOK_RE.sub("@vegetarian terasi{", text)
        if updated != text:
            text = updated
            changes.append("terasi->vegetarian terasi")

    if base != "sambal oelek.cook":
        updated = _SAMBAL_COOK_RE.sub("@sambal oelek{", text)
        if updated != text:
            text = updated
            changes.append("sambal ulek->sambal oelek")

    if base != "cashew crema.cook":
        updated = _CASHEW_CREAM_COOK_RE.sub("@cashew crema{", text)
        if updated != text:
            text = updated
            changes.append("cashew cream->cashew crema")

    applied = is_applied_kitchen or bool(
        re.search(
            r"^(?:>>\s*)?source\s*:.*applied\s+kitchen",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
    )
    if applied:
        if text.startswith("---\n") and "\n---" in text[4:]:
            end_idx = text.index("\n---", 4)
            fm = text[4:end_idx]
            rest = text[end_idx:]
            new_fm, added = _ensure_yaml_tag(fm, "applied-kitchen")
            if added:
                text = f"---\n{new_fm}{rest}"
                changes.append("tag:applied-kitchen")
        else:
            tags_re = re.compile(
                r"^(>>\s*tags\s*:)(.*)$", re.IGNORECASE | re.MULTILINE
            )
            match = tags_re.search(text)
            if match:
                val = match.group(2).strip()
                existing_tags = {
                    t.strip().lower() for t in val.split(",") if t.strip()
                }
                if "applied-kitchen" not in existing_tags:
                    new_val = (
                        f" {val}, applied-kitchen"
                        if val
                        else " applied-kitchen"
                    )
                    text = (
                        text[: match.start()]
                        + f"{match.group(1)}{new_val}"
                        + text[match.end():]
                    )
                    changes.append("tag:applied-kitchen")
            else:
                text = f">> tags: applied-kitchen\n{text}"
                changes.append("tag:applied-kitchen")

    if changes:
        with open(cook_path, "w", encoding="utf-8") as f:
            f.write(text)
    return changes


def _replace_outside_links(
    body: str, pattern: re.Pattern[str], replacement: str
) -> str:
    """Replace pattern in body outside links, code, headings, and URLs."""
    parts: list[str] = []
    last = 0
    for match in _PROTECTED_SPAN_RE.finditer(body):
        if match.start() > last:
            parts.append(pattern.sub(replacement, body[last:match.start()]))
        parts.append(match.group(0))
        last = match.end()
    if last < len(body):
        parts.append(pattern.sub(replacement, body[last:]))
    return "".join(parts)


def _inject_pancake_princess_source(body: str, pp_url: str) -> str:
    """Append Pancake Princess reference link under Source section."""
    pp_line = f"- [The Pancake Princess]({pp_url})"
    source_re = re.compile(r"^##\s+:link:\s+Source\s*$", re.MULTILINE)
    src_match = source_re.search(body)

    if src_match:
        lines = body.splitlines()
        src_idx = body[: src_match.start()].count("\n")
        end_idx = len(lines)
        for i in range(src_idx + 1, len(lines)):
            if re.match(r"^##\s+", lines[i]) or re.match(
                r"^\[\d+\]:\s", lines[i]
            ):
                end_idx = i
                break
        insert_at = src_idx + 1
        for i in range(end_idx - 1, src_idx, -1):
            if lines[i].strip():
                insert_at = i + 1
                break
        lines.insert(insert_at, pp_line)
        trailing = "\n" if body.endswith("\n") else ""
        return "\n".join(lines) + trailing

    ref_match = re.search(r"\n+(?:\[\d+\]:.*\n?)+\s*$", body)
    if ref_match:
        prefix = body[: ref_match.start()].rstrip("\n")
        refs = body[ref_match.start():].lstrip("\n")
        return (
            f"{prefix}\n\n## :link: Source\n\n{pp_line}\n\n{refs}"
        )

    return (
        body.rstrip("\n") + f"\n\n## :link: Source\n\n{pp_line}\n"
    )


def postprocess_markdown(
    md_path: str,
    *,
    pancake_princess_url: str | None = None,
    is_applied_kitchen: bool = False,
) -> list[str]:
    """Post-process compiled recipe Markdown for links, tags, and sources.

    Args:
        md_path: Path to compiled Markdown file under docs/.
        pancake_princess_url: Optional Pancake Princess bake-off URL.
        is_applied_kitchen: Whether issue/source indicates Applied Kitchen.

    Returns:
        List of applied change identifiers.
    """
    if not os.path.isfile(md_path):
        return []

    with open(md_path, "r", encoding="utf-8") as f:
        text = f.read()

    fm: str | None = None
    body = text
    if text.startswith("---\n") and "\n---\n" in text[4:]:
        end_idx = text.index("\n---\n", 4)
        fm = text[4:end_idx]
        body = text[end_idx + len("\n---\n"):]

    changes: list[str] = []
    norm = os.path.normpath(md_path).replace("\\", "/")
    md_dir = os.path.dirname(md_path) or "."

    if not norm.endswith("ingredients/vegetarian-terasi.md"):
        rel_terasi = os.path.relpath(VEGETARIAN_TERASI_DOC, md_dir).replace(
            os.sep, "/"
        )
        new_body = _replace_outside_links(
            body, _TERASI_MD_RE, f"[Vegetarian Terasi]({rel_terasi})"
        )
        if new_body != body:
            body = new_body
            changes.append("link:vegetarian-terasi")

    if not norm.endswith("sambal-oelek.md"):
        rel_sambal = os.path.relpath(SAMBAL_OELEK_DOC, md_dir).replace(
            os.sep, "/"
        )
        new_body = _replace_outside_links(
            body, _SAMBAL_MD_RE, f"[Sambal Oelek]({rel_sambal})"
        )
        if new_body != body:
            body = new_body
            changes.append("link:sambal-oelek")

    makes_inline_cashew_cream = bool(
        _INLINE_CASHEW_CREAM_NUT_RE.search(body)
        and _INLINE_CASHEW_CREAM_TOOL_RE.search(body)
    )
    if not norm.endswith("cashew-crema.md") and not makes_inline_cashew_cream:
        rel_cashew = os.path.relpath(CASHEW_CREMA_DOC, md_dir).replace(
            os.sep, "/"
        )
        new_body = _replace_outside_links(
            body, _CASHEW_CREAM_MD_RE, f"[Cashew Crema]({rel_cashew})"
        )
        if new_body != body:
            body = new_body
            changes.append("link:cashew-crema")

    if pancake_princess_url and pancake_princess_url not in body:
        body = _inject_pancake_princess_source(body, pancake_princess_url)
        changes.append("source:pancake-princess")

    if fm is not None:
        applied = is_applied_kitchen or bool(
            re.search(r"applied\s+kitchen", f"{fm}\n{body}", re.IGNORECASE)
        )
        if applied:
            new_fm, added = _ensure_yaml_tag(fm, "applied-kitchen")
            if added:
                fm = new_fm
                changes.append("tag:applied-kitchen")

    if changes:
        out = f"---\n{fm}\n---\n{body}" if fm is not None else body
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(out)
    return changes


def main() -> None:
    """CLI entrypoint for issue metadata extraction and import helpers."""
    parser = argparse.ArgumentParser(
        description="Deterministic recipe import metadata and post-processing."
    )
    parser.add_argument(
        "--issue", help="Fetch GitHub issue metadata as compact JSON"
    )
    parser.add_argument(
        "--normalize-cook", help="Normalize .cook file in place"
    )
    parser.add_argument(
        "--postprocess-md", help="Post-process compiled .md file in place"
    )
    parser.add_argument(
        "--applied-kitchen",
        action="store_true",
        help="Force adding applied-kitchen tag",
    )
    parser.add_argument(
        "--pancake-princess",
        default=None,
        help="Pancake Princess bake-off URL to append under Source",
    )

    args = parser.parse_args()
    if args.issue:
        meta = fetch_issue_metadata(args.issue)
        if not meta:
            sys.exit(1)
        print(json.dumps(meta, indent=2))
        return

    if args.normalize_cook:
        res = normalize_cook_file(
            args.normalize_cook, is_applied_kitchen=args.applied_kitchen
        )
        print(f"Normalized {args.normalize_cook}: {res}")
        return

    if args.postprocess_md:
        res = postprocess_markdown(
            args.postprocess_md,
            pancake_princess_url=args.pancake_princess,
            is_applied_kitchen=args.applied_kitchen,
        )
        print(f"Post-processed {args.postprocess_md}: {res}")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
