#!/usr/bin/env python3
################################################################################
#
# test_sync_admonitions.py
# ----------------
# Unit tests for scripts/sync_admonitions.py (audit-only mode)
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 31 Dec 2026
# @version 0.1.0
#
################################################################################

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


def _load_module(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sync_admon = _load_module("sync_admonitions", "scripts/sync_admonitions.py")


class TestSyncAdmonitions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.docs_dir = self.root / "docs"
        self.cook_dir = self.root / "cook"
        self.docs_dir.mkdir()
        self.cook_dir.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, base: Path, rel: str, text: str) -> Path:
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_pairing_accented_and_markdown_only(self):
        self._write(
            self.cook_dir,
            "desserts/Chocolate Soufflé.cook",
            "Bake @chocolate{100%g}.\n",
        )
        self._write(
            self.docs_dir,
            "desserts/chocolate-souffle.md",
            (
                "# Souffle\n\n## :pencil: Instructions\n\n### Step 1\n\n"
                "Bake.\n\n!!! tip\n\n    Serve immediately.\n"
            ),
        )
        self._write(
            self.docs_dir,
            "breads/markdown-only.md",
            (
                "# Only MD\n\n## :pencil: Instructions\n\n### Step 1\n\n"
                "Bake.\n\n!!! note\n\n    No cook file.\n"
            ),
        )

        report = sync_admon.audit_admonitions(self.docs_dir, self.cook_dir, [])
        summary = report["summary"]
        self.assertEqual(summary["cook_backed_files_with_admonitions"], 1)
        self.assertEqual(summary["markdown_only_files_with_admonitions"], 1)
        self.assertEqual(summary["missing_migratable"], 1)
        self.assertEqual(summary["missing_skipped"], 0)

    def test_positions_before_inline_and_after_last_step(self):
        self._write(self.cook_dir, "main/Demo.cook", "Mix @salt{1%tsp}.\n")
        self._write(
            self.docs_dir,
            "main/demo.md",
            (
                "# Demo\n\n"
                "## :pencil: Instructions\n\n"
                "!!! note\n\n"
                "    Before step 1.\n\n"
                "### Step 1\n\n"
                "Mix.\n\n"
                '!!! tip "Mid"\n\n'
                "    Between steps.\n\n"
                "### Step 2\n\n"
                "Serve.\n\n"
                "!!! warning\n\n"
                "    After last step.\n"
            ),
        )

        report = sync_admon.audit_admonitions(self.docs_dir, self.cook_dir, [])
        admons = report["files"][0]["admonitions"]
        self.assertEqual(
            [a["position"] for a in admons],
            ["before_step_1", "after_step_1", "after_last_step"],
        )
        self.assertTrue(all(a["status"] == "migratable" for a in admons))
        self.assertEqual(admons[1]["title"], "Mid")

    def test_present_detection_normalizes_links_and_callout_prefix(self):
        self._write(
            self.cook_dir,
            "sauces/Mayonnaise.cook",
            (
                "> See [Tofu Mayonnaise](tofu-mayonnaise.md) for a vegan "
                "alternative.\n\n"
                "> [!tip] Storage\n"
                "> Keeps 5 days chilled.\n\n"
                "Blend @egg{1}.\n"
            ),
        )
        self._write(
            self.docs_dir,
            "sauces/mayonnaise.md",
            (
                "# Mayo\n\n"
                "## :pencil: Instructions\n\n"
                "!!! note\n\n"
                "    See [Tofu Mayonnaise][2] for a vegan alternative.\n\n"
                '!!! tip "Storage"\n\n'
                "    Keeps 5 days chilled.\n\n"
                "### Step 1\n\n"
                "Blend.\n\n"
                "[2]: <tofu-mayonnaise.md>\n"
            ),
        )

        report = sync_admon.audit_admonitions(self.docs_dir, self.cook_dir, [])
        summary = report["summary"]
        self.assertEqual(summary["present_in_cook"], 2)
        self.assertEqual(summary["missing_migratable"], 0)
        self.assertEqual(summary["missing_skipped"], 0)

    def test_skip_reasons_cover_all_edge_cases(self):
        self._write(self.cook_dir, "main/Edges.cook", "Mix @salt{1%tsp}.\n")
        self._write(
            self.docs_dir,
            "main/edges.md",
            (
                "# Edges\n\n"
                "!!! note\n\n"
                "    Top of page.\n\n"
                "## :pencil: Instructions - Part 1\n\n"
                "!!! tip\n\n"
                "    Multipart heading.\n\n"
                "## :pencil: Instructions\n\n"
                "### Step 1\n\n"
                "Mix.\n\n"
                '=== "Batch"\n\n'
                "    !!! tip\n\n"
                "        Indented inside tab.\n\n"
                "??? note\n\n"
                "    Collapsible.\n\n"
                "!!! danger\n\n"
                "    Unsupported type.\n\n"
                "!!! info\n\n"
                "    Paragraph one.\n\n"
                "    Paragraph two.\n\n"
                "!!! tip\n\n"
                "    Inline [Sauce](../sauces/pesto.md) link.\n\n"
                "!!! tip\n\n"
                "    Ref [Mayo][1] link.\n\n"
                "!!! tip\n\n"
                "    External [Site][2] link.\n\n"
                "[1]: <../sauces/mayo.md>\n"
                "[2]: <https://example.com>\n"
            ),
        )

        report = sync_admon.audit_admonitions(self.docs_dir, self.cook_dir, [])
        admons = report["files"][0]["admonitions"]
        reasons = {
            reason
            for admon in admons
            for reason in admon["skip_reasons"]
        }
        self.assertEqual(
            reasons,
            {
                "outside_instructions",
                "multipart_instructions",
                "indented_in_tab_or_list",
                "collapsible_marker",
                "unsupported_type:danger",
                "multi_paragraph",
                "relative_md_link",
                "reference_link",
            },
        )
        self.assertEqual(report["summary"]["missing_migratable"], 0)
        self.assertEqual(report["summary"]["skip_reasons"]["relative_md_link"], 2)
        self.assertEqual(report["summary"]["skip_reasons"]["reference_link"], 1)

    def test_cli_json_and_fail_on_missing(self):
        self._write(self.cook_dir, "main/One.cook", "Mix @salt{1%tsp}.\n")
        self._write(
            self.docs_dir,
            "main/one.md",
            (
                "# One\n\n## :pencil: Instructions\n\n### Step 1\n\n"
                "Mix.\n\n!!! tip\n\n    Missing in cook.\n"
            ),
        )

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = sync_admon.main(
                [
                    "--docs-dir",
                    str(self.docs_dir),
                    "--cook-dir",
                    str(self.cook_dir),
                    "--json",
                    "--fail-on-missing",
                ]
            )
        self.assertEqual(rc, 1)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["summary"]["missing_migratable"], 1)

        buf_ok = io.StringIO()
        with redirect_stdout(buf_ok):
            rc_ok = sync_admon.main(
                [
                    "--docs-dir",
                    str(self.docs_dir),
                    "--cook-dir",
                    str(self.cook_dir),
                ]
            )
        self.assertEqual(rc_ok, 0)
        self.assertIn("1 missing (migratable)", buf_ok.getvalue())

        # When cook note is added, --fail-on-missing returns 0
        self._write(
            self.cook_dir,
            "main/One.cook",
            "> [!tip]\n> Missing in cook.\n\nMix @salt{1%tsp}.\n",
        )
        buf_clean = io.StringIO()
        with redirect_stdout(buf_clean):
            rc_clean = sync_admon.main(
                [
                    "--docs-dir",
                    str(self.docs_dir),
                    "--cook-dir",
                    str(self.cook_dir),
                    "--fail-on-missing",
                ]
            )
        self.assertEqual(rc_clean, 0)


if __name__ == "__main__":
    unittest.main()
