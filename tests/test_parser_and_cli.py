#!/usr/bin/env python3
"""Unit tests for the README parser, dataset validator, and CLI explorer."""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import build_data  # noqa: E402
import byox_cli  # noqa: E402


class TestBuildData(unittest.TestCase):
    def test_slugify_matches_github_anchors(self) -> None:
        self.assertEqual(
            build_data.slugify("Build your own Blockchain / Cryptocurrency"),
            "build-your-own-blockchain--cryptocurrency",
        )
        self.assertEqual(
            build_data.slugify("Build your own 3D Renderer"),
            "build-your-own-3d-renderer",
        )
        self.assertEqual(build_data.slugify("Uncategorized"), "uncategorized")

    def test_normalize_languages(self) -> None:
        self.assertEqual(
            build_data.normalize_languages("C# / TypeScript / JavaScript"),
            ["C#", "TypeScript", "JavaScript"],
        )
        self.assertEqual(build_data.normalize_languages("C/C++"), ["C", "C++"])
        self.assertEqual(build_data.normalize_languages("Python 3.5"), ["Python"])
        self.assertEqual(build_data.normalize_languages("(any)"), ["Language Agnostic"])

    def test_parse_readme_clean(self) -> None:
        dataset, errors, warnings = build_data.parse_readme(ROOT_DIR / "README.md")
        self.assertEqual(errors, [], f"Unexpected parse errors: {errors}")
        self.assertEqual(warnings, [], f"Unexpected parse warnings: {warnings}")

        stats = dataset["stats"]
        self.assertGreaterEqual(stats["total_tutorials"], 350)
        self.assertGreaterEqual(stats["total_categories"], 30)
        self.assertGreaterEqual(stats["total_languages"], 30)
        self.assertEqual(
            stats["article_count"] + stats["video_count"], stats["total_tutorials"]
        )

        # Ensure IDs are unique
        ids = [t["id"] for t in dataset["tutorials"]]
        self.assertEqual(len(ids), len(set(ids)), "Duplicate tutorial IDs found")

    def test_generated_json_is_in_sync(self) -> None:
        json_path = ROOT_DIR / "docs" / "data" / "tutorials.json"
        self.assertTrue(json_path.exists(), "docs/data/tutorials.json must exist")
        dataset, errors, _ = build_data.parse_readme(ROOT_DIR / "README.md")
        self.assertEqual(errors, [])
        expected = build_data.serialize_dataset(dataset)
        actual = json_path.read_text(encoding="utf-8")
        self.assertEqual(actual, expected, "docs/data/tutorials.json is out of sync with README.md")


class TestByoxCLI(unittest.TestCase):
    def _run_cli(self, argv: list[str]) -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = byox_cli.main(["--no-color", *argv])
        return code, buf.getvalue()

    def test_search_json(self) -> None:
        code, out = self._run_cli(["search", "ray", "--lang", "C++", "--json"])
        self.assertEqual(code, 0)
        items = json.loads(out)
        self.assertGreater(len(items), 0)
        for item in items:
            self.assertIn("C++", item["languages"])

    def test_random_seeded_json(self) -> None:
        code1, out1 = self._run_cli(["random", "--lang", "Rust", "--count", "2", "--seed", "42", "--json"])
        code2, out2 = self._run_cli(["random", "--lang", "Rust", "--count", "2", "--seed", "42", "--json"])
        self.assertEqual(code1, 0)
        self.assertEqual(code2, 0)
        self.assertEqual(out1, out2)
        items = json.loads(out1)
        self.assertEqual(len(items), 2)

    def test_stats_and_lists(self) -> None:
        for cmd in (["stats"], ["categories", "--sort", "count"], ["languages", "--top", "10"]):
            code, out = self._run_cli(cmd)
            self.assertEqual(code, 0)
            self.assertTrue(out.strip())


if __name__ == "__main__":
    unittest.main()
