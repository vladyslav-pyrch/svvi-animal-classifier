"""Exercise the workspace routes and the CLI without modifying an active run."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent


def invoke(script: Path, *args: str, expected: int = 0) -> str:
    """Run the same isolated command used by contributors and include diagnostics."""
    result = subprocess.run(
        [sys.executable, "-I", str(script), *args],
        capture_output=True, encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode != expected:
        raise AssertionError(f"{result.args}: {result.stdout}{result.stderr}")
    return result.stdout


class WorkspaceTests(unittest.TestCase):
    def test_contracts_are_reachable_in_two_hops_and_have_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            graph = Path(temp) / "routes.jsonl"
            invoke(TOOLS / "links.py", "--graph", str(graph))
            rows = [json.loads(line) for line in graph.read_text(encoding="utf-8").splitlines()]
        edges = [row["edge"] for row in rows if "edge" in row]
        reached = {"AGENTS.md"}
        for _ in range(2):
            reached |= {target for source, target in edges if source in reached}
        contracts = {row["node"] for row in rows if row.get("node", "").endswith("CONTEXT.md")}
        self.assertIn("CONTEXT.md", contracts)
        self.assertLessEqual(len((ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()), 60)
        for file in sorted(contracts):
            with self.subTest(file=file):
                self.assertIn(file, reached)
                content = (ROOT / file).read_text(encoding="utf-8")
                sections = re.findall(r"^## (Inputs|Process|Outputs|Check)$", content, re.M)
                self.assertEqual(sections, ["Inputs", "Process", "Outputs", "Check"])
                self.assertIn("Reference", content.split("## Process")[0])

    def test_visible_rubric_covers_tasks_one_to_ten_and_twenty_points(self):
        rubric = (ROOT / "task-2/rubric.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| (\d+)[a-z]?\..*?\| ([0-9.]+) \|", rubric, re.M)
        self.assertEqual({int(task) for task, _ in rows}, set(range(1, 11)))
        self.assertEqual(sum(Decimal(points) for _, points in rows), 20)

    def test_exam_and_assignment_have_distinct_training_and_submission_routes(self):
        """Keep Animals-10 evidence within the exam and Task 2 independently reproducible."""
        routes = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for destination in ("task-2/CONTEXT.md", "submission/report/CONTEXT.md"):
            self.assertIn(f"]({destination})", routes)
        plan = (ROOT / "task-2/README.md").read_text(encoding="utf-8")
        self.assertIn("https://www.kaggle.com/datasets/smeschke/four-shapes", plan)
        self.assertIn("sumbition-requirements.md", plan)
        rubric = (ROOT / "task-2/rubric.md").read_text(encoding="utf-8")
        self.assertNotRegex(rubric, r"deep160|Animals-10|Zadanie-2-CNN")
        for template in ("exam-report.md", "exam-talk.md"):
            with self.subTest(template=template):
                content = (ROOT / "_templates" / template).read_text(encoding="utf-8")
                self.assertIn("Animals-10", content)
                self.assertNotRegex(content, r"(?i)zadani[ae] č\\. 2|Four Shapes|task-2")

    def test_missing_reference_with_spaces_fails_even_if_parent_exists(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "CONTEXT.md").write_text(
                "## Inputs\n- Reference `Zadanie č.2 1.pdf`\n", encoding="utf-8"
            )
            self.assertIn("Zadanie č.2 1.pdf", invoke(TOOLS / "links.py", temp, expected=1))
            (folder / "Zadanie č.2 1.pdf").touch()
            invoke(TOOLS / "links.py", temp)


class ChangeTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.cli = self.root / "_tools" / "work.py"
        self.cli.parent.mkdir()
        shutil.copyfile(TOOLS / "work.py", self.cli)
        shutil.copytree(ROOT / "_templates", self.root / "_templates")
        self.scope = self.root / "workflow/01_scope/output/sample/scope.md"
        self.change = self.root / "workflow/02_change/output/sample/change.md"
        self.verify = self.root / "workflow/03_verify/output/sample/verification.md"
        invoke(self.cli, "start", "sample")

    def sign(self, record: Path):
        """Stand in for an evidenced review in this disposable workspace only."""
        record.write_text("# Fixture\nReviewed sample behavior.\n", encoding="utf-8")
        record.with_name("check.md").write_text("pass\nObserved fixture.\n", encoding="utf-8")

    def test_rejects_reuse_and_outside_paths(self):
        original = self.scope.read_bytes()
        for name in ("sample", "../outside", "aux", "a/b"):
            invoke(self.cli, "start", name, expected=2)
        self.assertEqual(self.scope.read_bytes(), original)

    def test_missing_failed_empty_and_unfilled_records_cannot_advance(self):
        invoke(self.cli, "next", "sample", expected=1)
        for verdict in ("fail: fixture drift", "pass", "pass\nClaim without editing the template"):
            self.scope.with_name("check.md").write_text(verdict, encoding="utf-8")
            invoke(self.cli, "next", "sample", expected=1)
        self.assertFalse(self.change.exists())

    def test_all_steps_required_and_upstream_edit_invalidates_pass(self):
        for record in (self.scope, self.change, self.verify):
            self.assertTrue(record.is_file())
            invoke(self.cli, "status", "sample", expected=1)
            self.sign(record)
            invoke(self.cli, "next", "sample")
        self.assertIn("complete", invoke(self.cli, "status", "sample"))
        later = self.verify.with_name("check.md").stat().st_mtime + 10
        os.utime(self.scope, (later, later))
        self.assertIn("stale", invoke(self.cli, "status", "sample", expected=1))
        os.utime(self.scope.with_name("check.md"), (later, later))
        self.assertIn("stale", invoke(self.cli, "next", "sample", expected=1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
