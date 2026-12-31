#!/usr/bin/env python3
################################################################################
#
# sync_admonitions.py
# ----------------
# Audit cook-backed Markdown recipes for manual admonitions missing from .cook
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 31 Dec 2026
# @version 0.1.0
#
################################################################################

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_TYPES = frozenset(
    {"note", "tip", "warning", "info", "caution", "important"}
)
EXCLUDED_FILES = frozenset({"index.md", "README.md", "tags.md"})
EXCLUDED_DIRS = frozenset({"reference", "assets"})

ADMON_RE = re.compile(
    r'^( *)([!\?]{3})\s+([a-zA-Z0-9_-]+)(?:\s+"([^"]*)")?\s*$'
)
STEP_RE = re.compile(r"^#{3,4}\s+Step\s+(\d+)\b")
REF_DEF_RE = re.compile(r"^\[([^\]]+)\]:\s*<?([^>\s]+)>?")
INLINE_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
REF_LINK_RE = re.compile(r"\[([^\]]+)\]\[([^\]]*)\]")
CALLOUT_PREFIX_RE = re.compile(
    r"^\[![a-zA-Z0-9_-]+\](?:[ \t]+[^\n]*)?\n?", re.IGNORECASE
)
INSTRUCTIONS_PREFIX = "## :pencil: Instructions"


@dataclass
class Admonition:
    """Parsed Markdown admonition block with location metadata."""

    line: int
    indent: int
    marker: str
    admon_type: str
    title: str | None
    body: str
    h2_section: str
    position: str
    status: str = ""
    skip_reasons: list[str] = field(default_factory=list)


def normalize_slug(name: str) -> str:
    """Fold diacritics and non-alphanumerics into a lowercase hyphenated slug.

    Args:
        name: Raw recipe filename stem.

    Returns:
        Normalized slug string.
    """
    folded = (
        unicodedata.normalize("NFKD", name)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return re.sub(r"[^a-zA-Z0-9]+", "-", folded.lower()).strip("-")


def build_cook_index(
    cook_dir: Path,
) -> tuple[dict[tuple[str, str], Path], dict[tuple[str, str], Path]]:
    """Build exact and normalized lookup maps for `.cook` files.

    Args:
        cook_dir: Root directory containing `.cook` recipes.

    Returns:
        Tuple of `(exact_map, normalized_map)` keyed by `(rel_dir, slug)`.
    """
    exact_map: dict[tuple[str, str], Path] = {}
    norm_map: dict[tuple[str, str], Path] = {}
    if not cook_dir.is_dir():
        return exact_map, norm_map
    for path in sorted(cook_dir.rglob("*.cook")):
        rel = path.relative_to(cook_dir)
        rel_dir = str(rel.parent).replace("\\", "/")
        exact_slug = rel.stem.lower().replace(" ", "-")
        exact_map[(rel_dir, exact_slug)] = path
        norm_map[(rel_dir, normalize_slug(rel.stem))] = path
    return exact_map, norm_map


def find_matching_cook(
    md_path: Path,
    docs_dir: Path,
    exact_map: dict[tuple[str, str], Path],
    norm_map: dict[tuple[str, str], Path],
) -> Path | None:
    """Find the `.cook` file paired with a Markdown recipe path.

    Args:
        md_path: Path to the Markdown recipe file.
        docs_dir: Root docs directory.
        exact_map: Exact `(rel_dir, slug)` lookup map.
        norm_map: ASCII-folded `(rel_dir, slug)` fallback map.

    Returns:
        Matching `.cook` path, or `None` if Markdown-only.
    """
    try:
        rel = md_path.resolve().relative_to(docs_dir.resolve())
    except ValueError:
        return None
    rel_dir = str(rel.parent).replace("\\", "/")
    stem = rel.stem
    return exact_map.get((rel_dir, stem)) or norm_map.get(
        (rel_dir, normalize_slug(stem))
    )


def parse_reference_defs(lines: list[str]) -> dict[str, str]:
    """Parse Markdown reference link definitions from file lines.

    Args:
        lines: Lines of a Markdown file.

    Returns:
        Mapping of lowercased reference id to target destination.
    """
    defs: dict[str, str] = {}
    for line in lines:
        match = REF_DEF_RE.match(line.strip())
        if match:
            defs[match.group(1).strip().lower()] = match.group(2).strip()
    return defs


def _compute_position(
    h2_section: str,
    last_step: int,
    has_later_step: bool,
) -> str:
    """Determine admonition placement relative to Instructions steps."""
    if not h2_section.startswith(INSTRUCTIONS_PREFIX):
        return "outside_instructions"
    if last_step == 0:
        return "before_step_1"
    if has_later_step:
        return f"after_step_{last_step}"
    return "after_last_step"


def parse_admonitions(md_path: Path) -> tuple[list[Admonition], dict[str, str]]:
    """Parse all admonition blocks and reference link definitions in a file.

    Args:
        md_path: Markdown recipe file to inspect.

    Returns:
        Tuple of `(admonitions, reference_defs)`.
    """
    text = md_path.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()
    ref_defs = parse_reference_defs(lines)
    admonitions: list[Admonition] = []

    cur_h2 = "(top)"
    last_step = 0
    idx = 0
    total = len(lines)
    while idx < total:
        line = lines[idx]
        if line.startswith("## "):
            cur_h2 = line.strip()
            last_step = 0
            idx += 1
            continue

        step_match = STEP_RE.match(line)
        if step_match:
            last_step = int(step_match.group(1))
            idx += 1
            continue

        match = ADMON_RE.match(line)
        if not match:
            idx += 1
            continue

        indent_str, marker, admon_type, title = match.groups()
        base_indent = len(indent_str)
        body_lines: list[str] = []
        end_idx = idx + 1
        while end_idx < total:
            next_line = lines[end_idx]
            if next_line.strip() == "":
                body_lines.append("")
                end_idx += 1
            elif len(next_line) - len(next_line.lstrip(" ")) >= base_indent + 4:
                body_lines.append(next_line[base_indent + 4 :])
                end_idx += 1
            else:
                break

        while body_lines and body_lines[0] == "":
            body_lines.pop(0)
        while body_lines and body_lines[-1] == "":
            body_lines.pop()

        has_later_step = False
        if cur_h2.startswith(INSTRUCTIONS_PREFIX):
            for scan in lines[end_idx:]:
                if scan.startswith("## "):
                    break
                if STEP_RE.match(scan):
                    has_later_step = True
                    break

        admonitions.append(
            Admonition(
                line=idx + 1,
                indent=base_indent,
                marker=marker,
                admon_type=admon_type,
                title=title,
                body="\n".join(body_lines),
                h2_section=cur_h2,
                position=_compute_position(cur_h2, last_step, has_later_step),
            )
        )
        idx = end_idx

    return admonitions, ref_defs


def extract_cook_notes(cook_path: Path) -> list[str]:
    """Extract standalone Cooklang `>` note blocks from a `.cook` file.

    Consecutive lines starting with `>` (excluding `>>` metadata) are grouped
    into a single note block.

    Args:
        cook_path: Path to a `.cook` recipe file.

    Returns:
        List of extracted note block texts.
    """
    notes: list[str] = []
    current: list[str] = []
    text = cook_path.read_text(encoding="utf-8", errors="ignore")
    for line in text.splitlines():
        if line.startswith(">") and not line.startswith(">>"):
            content = line[1:]
            if content.startswith(" "):
                content = content[1:]
            current.append(content)
        elif current:
            notes.append("\n".join(current).strip())
            current = []
    if current:
        notes.append("\n".join(current).strip())
    return notes


def normalize_note_text(text: str) -> str:
    """Normalize note or admonition text for duplicate detection.

    Strips leading `[!type] [Title]` callout headers, unwraps inline and
    reference Markdown links to their label text, collapses whitespace, and
    lowercases.

    Args:
        text: Raw admonition body or Cooklang note block.

    Returns:
        Normalized comparison string.
    """
    cleaned = text.strip()
    cleaned = CALLOUT_PREFIX_RE.sub("", cleaned, count=1)
    cleaned = INLINE_LINK_RE.sub(r"\1", cleaned)
    cleaned = REF_LINK_RE.sub(r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip().lower()


def _is_relative_md_target(dest: str) -> bool:
    """Return True if a link destination points to a relative `.md` file."""
    target = dest.strip().strip("<>")
    lower = target.lower()
    if lower.startswith(("http://", "https://", "mailto:", "#")):
        return False
    path_part = target.split("#", 1)[0].split("?", 1)[0]
    return path_part.lower().endswith(".md")


def classify_admonition(
    admon: Admonition,
    ref_defs: dict[str, str],
    cook_notes_norm: list[str],
) -> tuple[str, list[str]]:
    """Classify an admonition as `present`, `migratable`, or `skipped`.

    Args:
        admon: Parsed admonition block.
        ref_defs: Reference link definitions from the same Markdown file.
        cook_notes_norm: Normalized note texts already in the paired `.cook`.

    Returns:
        Tuple of `(status, skip_reasons)`.
    """
    norm_body = normalize_note_text(admon.body)
    if norm_body and any(
        norm_body == note or norm_body in note for note in cook_notes_norm
    ):
        return "present", []

    reasons: list[str] = []
    if admon.marker != "!!!":
        reasons.append("collapsible_marker")
    if admon.indent > 0:
        reasons.append("indented_in_tab_or_list")
    if not admon.h2_section.startswith(INSTRUCTIONS_PREFIX):
        reasons.append("outside_instructions")
    elif admon.h2_section != INSTRUCTIONS_PREFIX:
        reasons.append("multipart_instructions")
    admon_type_lc = admon.admon_type.lower()
    if admon_type_lc not in SUPPORTED_TYPES:
        reasons.append(f"unsupported_type:{admon_type_lc}")
    if "\n\n" in admon.body:
        reasons.append("multi_paragraph")

    has_rel_md = False
    has_other_ref = False
    for inline_match in INLINE_LINK_RE.finditer(admon.body):
        if _is_relative_md_target(inline_match.group(2)):
            has_rel_md = True
            break

    for ref_match in REF_LINK_RE.finditer(admon.body):
        ref_id = (ref_match.group(2) or ref_match.group(1)).strip().lower()
        target = ref_defs.get(ref_id)
        if target and _is_relative_md_target(target):
            has_rel_md = True
        else:
            has_other_ref = True

    if has_rel_md:
        reasons.append("relative_md_link")
    if has_other_ref:
        reasons.append("reference_link")

    if reasons:
        return "skipped", reasons
    return "migratable", []


def collect_markdown_files(docs_dir: Path, paths: list[str]) -> list[Path]:
    """Collect candidate recipe Markdown files to audit.

    Args:
        docs_dir: Root docs directory used for exclusions.
        paths: Optional explicit file or directory paths.

    Returns:
        Sorted list of Markdown file paths.
    """
    candidates: list[Path] = []
    roots = [Path(p) for p in paths] if paths else [docs_dir]
    docs_resolved = docs_dir.resolve()

    for root in roots:
        if root.is_file():
            if root.suffix.lower() == ".md":
                candidates.append(root)
            continue
        if not root.is_dir():
            continue
        for md_path in sorted(root.rglob("*.md")):
            if md_path.name in EXCLUDED_FILES:
                continue
            try:
                rel_parts = md_path.resolve().relative_to(docs_resolved).parts
            except ValueError:
                rel_parts = md_path.parts
            if rel_parts and rel_parts[0] in EXCLUDED_DIRS:
                continue
            candidates.append(md_path)

    return sorted(set(candidates))


def audit_admonitions(
    docs_dir: Path,
    cook_dir: Path,
    paths: list[str],
) -> dict[str, object]:
    """Audit Markdown recipes for manual admonitions missing from `.cook`.

    Args:
        docs_dir: Root directory containing Markdown recipes.
        cook_dir: Root directory containing Cooklang `.cook` recipes.
        paths: Optional subset of files or directories to scan.

    Returns:
        Structured audit report dictionary with `summary` and `files`.
    """
    exact_map, norm_map = build_cook_index(cook_dir)
    md_files = collect_markdown_files(docs_dir, paths)

    skip_reason_counts: Counter[str] = Counter()
    file_entries: list[dict[str, object]] = []
    cook_backed_files = 0
    md_only_files = 0
    total_admonitions = 0
    present_in_cook = 0
    missing_migratable = 0
    missing_skipped = 0

    for md_path in md_files:
        admonitions, ref_defs = parse_admonitions(md_path)
        if not admonitions:
            continue

        cook_path = find_matching_cook(md_path, docs_dir, exact_map, norm_map)
        if not cook_path:
            md_only_files += 1
            continue

        cook_backed_files += 1
        cook_notes_norm = [
            normalize_note_text(note) for note in extract_cook_notes(cook_path)
        ]
        entries: list[dict[str, object]] = []
        for admon in admonitions:
            status, reasons = classify_admonition(
                admon, ref_defs, cook_notes_norm
            )
            admon.status = status
            admon.skip_reasons = reasons
            total_admonitions += 1
            if status == "present":
                present_in_cook += 1
            elif status == "migratable":
                missing_migratable += 1
            else:
                missing_skipped += 1
                for reason in reasons:
                    skip_reason_counts[reason] += 1

            entries.append(
                {
                    "line": admon.line,
                    "type": admon.admon_type,
                    "title": admon.title,
                    "position": admon.position,
                    "h2_section": admon.h2_section,
                    "status": admon.status,
                    "skip_reasons": admon.skip_reasons,
                }
            )

        file_entries.append(
            {
                "markdown": str(md_path).replace("\\", "/"),
                "cook": str(cook_path).replace("\\", "/"),
                "admonitions": entries,
            }
        )

    return {
        "summary": {
            "files_scanned": len(md_files),
            "cook_backed_files_with_admonitions": cook_backed_files,
            "markdown_only_files_with_admonitions": md_only_files,
            "total_admonitions": total_admonitions,
            "present_in_cook": present_in_cook,
            "missing_migratable": missing_migratable,
            "missing_skipped": missing_skipped,
            "skip_reasons": dict(sorted(skip_reason_counts.items())),
        },
        "files": file_entries,
    }


def _print_text_report(
    report: dict[str, object], show_skipped: bool
) -> None:
    """Print a compact human-readable audit summary."""
    summary = report["summary"]
    assert isinstance(summary, dict)
    print(f"Scanned {summary['files_scanned']} Markdown file(s).")
    print(
        f"Cook-backed files with admonitions: "
        f"{summary['cook_backed_files_with_admonitions']} "
        f"(Markdown-only skipped: "
        f"{summary['markdown_only_files_with_admonitions']})"
    )
    print(
        f"Admonitions: {summary['total_admonitions']} total | "
        f"{summary['present_in_cook']} present in .cook | "
        f"{summary['missing_migratable']} missing (migratable) | "
        f"{summary['missing_skipped']} missing (skipped)"
    )
    skip_reasons = summary["skip_reasons"]
    if isinstance(skip_reasons, dict) and skip_reasons:
        parts = [f"{k}={v}" for k, v in skip_reasons.items()]
        print(f"Skip reasons: {', '.join(parts)}")

    files = report["files"]
    assert isinstance(files, list)
    for item in files:
        assert isinstance(item, dict)
        admons = item["admonitions"]
        assert isinstance(admons, list)
        shown = [
            a
            for a in admons
            if isinstance(a, dict)
            and (
                a["status"] == "migratable"
                or (show_skipped and a["status"] == "skipped")
            )
        ]
        if not shown:
            continue
        print(f"\n{item['markdown']} -> {item['cook']}")
        for admon in shown:
            title_part = f' "{admon["title"]}"' if admon["title"] else ""
            reasons_part = (
                f" ({', '.join(admon['skip_reasons'])})"
                if admon["skip_reasons"]
                else ""
            )
            print(
                f"  L{admon['line']} [{admon['status']}] "
                f"!!! {admon['type']}{title_part} @ {admon['position']}"
                f"{reasons_part}"
            )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments.

    Args:
        argv: Optional argument list (defaults to `sys.argv[1:]`).

    Returns:
        Parsed namespace.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Audit cook-backed Markdown recipes for manual admonitions "
            "missing from paired .cook files (audit-only)."
        )
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Optional Markdown files or directories to audit.",
    )
    parser.add_argument(
        "--docs-dir",
        default="docs",
        help="Root Markdown docs directory (default: docs).",
    )
    parser.add_argument(
        "--cook-dir",
        default="cook",
        help="Root Cooklang directory (default: cook).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON report to stdout.",
    )
    parser.add_argument(
        "--show-skipped",
        action="store_true",
        help="Include skipped admonitions in text output.",
    )
    parser.add_argument(
        "--fail-on-missing",
        action="store_true",
        help="Exit with status 1 if any migratable admonition is missing.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the admonition audit CLI.

    Args:
        argv: Optional argument list.

    Returns:
        Process exit code (`0` on success, `1` with `--fail-on-missing`).
    """
    args = parse_args(argv)
    report = audit_admonitions(
        docs_dir=Path(args.docs_dir),
        cook_dir=Path(args.cook_dir),
        paths=args.paths,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_text_report(report, show_skipped=args.show_skipped)

    summary = report["summary"]
    assert isinstance(summary, dict)
    if args.fail_on_missing and summary["missing_migratable"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
