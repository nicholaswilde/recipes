################################################################################
#
# test_import_recipe_workflow.py
# ----------------
# Test the import recipe workflow
#
# @author nιcнolaѕ wιlde, 0x08b7d7a3
# @date 14 Jun 2026
# @version 0.2.0
#
################################################################################

import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "import_recipe_workflow", "scripts/import_recipe_workflow.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestImportRecipeWorkflow(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_import_recipe_workflow_module(self):
        spec = importlib.util.spec_from_file_location(
            "import_recipe_workflow", "scripts/import_recipe_workflow.py"
        )
        self.assertIsNotNone(spec, "import_recipe_workflow spec should exist")
        import_recipe_workflow = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(import_recipe_workflow)
        self.assertIsNotNone(import_recipe_workflow)

    @patch("subprocess.run")
    @patch("sys.exit")
    @patch("os.path.exists")
    def test_workflow_url(self, mock_exists, mock_exit, mock_run):
        import_recipe_workflow = _load_module()
        import_recipe_workflow.find_newest_cook_file = MagicMock(
            return_value="cook/main/DummyRecipe.cook"
        )
        mock_exists.return_value = True

        mock_res = MagicMock()
        mock_res.returncode = 0
        mock_res.stdout = ""
        mock_res.stderr = ""
        mock_run.return_value = mock_res

        test_argv = [
            "scripts/import_recipe_workflow.py",
            "http://example.com/recipe",
            "main",
        ]
        with patch.object(sys, "argv", test_argv):
            import_recipe_workflow.main()

        self.assertTrue(mock_run.called)
        mock_exit.assert_not_called()

    @patch("subprocess.run")
    @patch("sys.exit")
    @patch("os.path.exists")
    def test_workflow_issue(self, mock_exists, mock_exit, mock_run):
        import_recipe_workflow = _load_module()
        import_recipe_workflow.find_newest_cook_file = MagicMock(
            return_value="cook/main/DummyRecipe.cook"
        )
        mock_exists.return_value = True

        def run_side_effect(cmd, *args, **kwargs):
            res = MagicMock()
            res.returncode = 0
            if "gh" in cmd:
                res.stdout = (
                    '{"title": "Dummy Issue", '
                    '"body": "Check this recipe: '
                    'http://example.com/recipe-from-issue"}'
                )
            else:
                res.stdout = ""
            res.stderr = ""
            return res

        mock_run.side_effect = run_side_effect

        test_argv = ["scripts/import_recipe_workflow.py", "123", "main"]
        with patch.object(sys, "argv", test_argv):
            import_recipe_workflow.main()

        self.assertTrue(mock_run.called)
        mock_exit.assert_not_called()

    @patch("subprocess.run")
    @patch("sys.exit")
    @patch("os.path.exists")
    def test_batch_multiple_issues_with_commit(
        self, mock_exists, mock_exit, mock_run
    ):
        import_recipe_workflow = _load_module()
        import_recipe_workflow.find_newest_cook_file = MagicMock(
            side_effect=[
                "cook/main/First Recipe.cook",
                "cook/breads/Second Recipe.cook",
            ]
        )
        mock_exists.return_value = True

        commit_msgs = []

        def run_side_effect(cmd, *args, **kwargs):
            res = MagicMock()
            res.returncode = 0
            res.stderr = ""
            if "gh" in cmd:
                issue = cmd[3]
                res.stdout = (
                    f'{{"title": "Issue {issue}", '
                    f'"body": "https://example.com/{issue}"}}'
                )
            elif cmd[:2] == ["git", "diff"]:
                res.returncode = 1
                res.stdout = ""
            elif cmd[:2] == ["git", "commit"]:
                commit_msgs.append(cmd[3])
                res.stdout = ""
            else:
                res.stdout = ""
            return res

        mock_run.side_effect = run_side_effect

        test_argv = [
            "scripts/import_recipe_workflow.py",
            "123",
            "456",
            "--commit",
            "--quiet",
        ]
        with patch.object(sys, "argv", test_argv):
            import_recipe_workflow.main()

        self.assertEqual(
            commit_msgs,
            [
                "feat: add First Recipe. Fixes #123.",
                "feat: add Second Recipe. Fixes #456.",
            ],
        )
        mock_exit.assert_not_called()

    @patch("subprocess.run")
    @patch("sys.exit")
    @patch("os.path.exists")
    def test_batch_partial_failure_continues_and_exits_nonzero(
        self, mock_exists, mock_exit, mock_run
    ):
        import_recipe_workflow = _load_module()
        import_recipe_workflow.find_newest_cook_file = MagicMock(
            return_value="cook/main/Second Recipe.cook"
        )
        mock_exists.return_value = True

        scraped_urls = []

        def run_side_effect(cmd, *args, **kwargs):
            res = MagicMock()
            res.returncode = 0
            res.stderr = ""
            if "gh" in cmd:
                issue = cmd[3]
                if issue == "111":
                    res.stdout = '{"title": "No URL", "body": "Only image"}'
                else:
                    res.stdout = (
                        '{"title": "Valid", '
                        '"body": "https://example.com/ok"}'
                    )
            else:
                if "scripts/scrape_to_cook.py" in cmd:
                    scraped_urls.append(cmd[3])
                res.stdout = ""
            return res

        mock_run.side_effect = run_side_effect

        test_argv = [
            "scripts/import_recipe_workflow.py",
            "111",
            "222",
            "--quiet",
        ]
        with patch.object(sys, "argv", test_argv):
            import_recipe_workflow.main()

        self.assertEqual(scraped_urls, ["https://example.com/ok"])
        mock_exit.assert_called_once_with(1)

    @patch("subprocess.run")
    @patch("sys.exit")
    def test_pdf_url_routes_to_pdf_workflow(self, mock_exit, mock_run):
        import_recipe_workflow = _load_module()

        mock_res = MagicMock()
        mock_res.returncode = 0
        mock_res.stdout = ""
        mock_res.stderr = ""
        mock_run.return_value = mock_res

        test_argv = [
            "scripts/import_recipe_workflow.py",
            "https://example.com/bread.pdf",
            "-c",
            "breads",
            "--commit",
        ]
        with patch.object(sys, "argv", test_argv):
            import_recipe_workflow.main()

        cmds = [call.args[0] for call in mock_run.call_args_list]
        self.assertEqual(
            cmds,
            [
                [
                    "uv",
                    "run",
                    "scripts/import_pdf_workflow.py",
                    "https://example.com/bread.pdf",
                    "-c",
                    "breads",
                    "--commit",
                ]
            ],
        )
        mock_exit.assert_not_called()

    @patch("shutil.which", return_value=None)
    @patch("subprocess.run")
    @patch("sys.exit")
    @patch("os.path.exists")
    def test_missing_typos_skips_spellcheck_gracefully(
        self, mock_exists, mock_exit, mock_run, mock_which
    ):
        import_recipe_workflow = _load_module()
        import_recipe_workflow.find_newest_cook_file = MagicMock(
            return_value="cook/main/DummyRecipe.cook"
        )
        mock_exists.return_value = True

        mock_res = MagicMock()
        mock_res.returncode = 0
        mock_res.stdout = ""
        mock_res.stderr = ""
        mock_run.return_value = mock_res

        test_argv = [
            "scripts/import_recipe_workflow.py",
            "https://example.com/recipe",
        ]
        with patch.object(sys, "argv", test_argv):
            import_recipe_workflow.main()

        cmds = [call.args[0] for call in mock_run.call_args_list]
        self.assertFalse(any(cmd[0] == "typos" for cmd in cmds))
        mock_exit.assert_not_called()

    @patch("subprocess.run")
    @patch("sys.exit")
    def test_image_issue_routes_to_manual_scaffold(self, mock_exit, mock_run):
        import_recipe_workflow = _load_module()

        def run_side_effect(cmd, *args, **kwargs):
            res = MagicMock()
            res.returncode = 0
            res.stderr = ""
            if "gh" in cmd:
                res.stdout = (
                    '{"title": "[Recipe]: Cream Cheese Spritz Cookies", '
                    '"body": "![img](https://github.com/user-attachments/'
                    'assets/abc-123)\\n- [x] Generate hero image", '
                    '"labels": []}'
                )
            else:
                res.stdout = "Scaffolded draft: cook/cookies-and-bars/test.cook"
            return res

        mock_run.side_effect = run_side_effect

        test_argv = [
            "scripts/import_recipe_workflow.py",
            "1514",
            "cookies-and-bars",
        ]
        with patch.object(sys, "argv", test_argv):
            import_recipe_workflow.main()

        cmds = [call.args[0] for call in mock_run.call_args_list]
        self.assertIn(
            [
                "uv",
                "run",
                "scripts/import_manual_recipe.py",
                "--from-issue",
                "1514",
                "-c",
                "cookies-and-bars",
            ],
            cmds,
        )
        mock_exit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
