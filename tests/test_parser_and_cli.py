#!/usr/bin/env python3
"""Unit tests for the README parser, dataset validator, and CLI explorer."""

from __future__ import annotations

import io
import json
import sys
import tempfile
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

    def _parse_markdown(self, content: str) -> tuple[dict, list[str], list[str]]:
        with tempfile.TemporaryDirectory() as tmpdir:
            readme = Path(tmpdir) / "README.md"
            readme.write_text(content, encoding="utf-8")
            return build_data.parse_readme(readme)

    def test_category_descriptions_and_defaults(self) -> None:
        md = """
* [3D Renderer](#build-your-own-3d-renderer)
* [Database](#build-your-own-database)
* [Uncategorized](#uncategorized)

## Tutorials

#### Build your own `3D Renderer`
> Learn rasterization, ray tracing, and 3D projection matrices from first principles.

* [**C++**: _TinyRenderer_](https://example.com/tinyrenderer)

#### Build your own `Database`

* [**C**: _Let's Build a Simple Database_](https://example.com/simpledb)

#### Uncategorized

> Assorted deep dives into systems and tools that span multiple domains.

* [**Python**: _Build a Tool_](https://example.com/tool)
"""
        dataset, errors, warnings = self._parse_markdown(md)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        by_name = {c["name"]: c for c in dataset["categories"]}
        self.assertEqual(
            by_name["3D Renderer"]["description"],
            "Learn rasterization, ray tracing, and 3D projection matrices from first principles.",
        )
        self.assertEqual(by_name["Database"]["description"], "")
        self.assertEqual(
            by_name["Uncategorized"]["description"],
            "Assorted deep dives into systems and tools that span multiple domains.",
        )

        # Strictness: blockquote after tutorials must fail as unrecognized
        bad_md = """
* [Database](#build-your-own-database)

## Tutorials

#### Build your own `Database`
* [**C**: _Let's Build a Simple Database_](https://example.com/simpledb)
> Stray quote after tutorials
"""
        _, bad_errors, _ = self._parse_markdown(bad_md)
        self.assertEqual(len(bad_errors), 1)
        self.assertIn("Unrecognized line", bad_errors[0])

    def test_navigation_lines_and_horizontal_rules_ignored(self) -> None:
        md = """
* [Database](#build-your-own-database)
* [Uncategorized](#uncategorized)

## Tutorials

#### Build your own `Database`
> Build B-trees and storage engines from scratch.

* [**C**: _Let's Build a Simple Database_](https://example.com/simpledb)

[↑ Back to Top](#top)

---

#### Uncategorized

* [**Python**: _Build a Tool_](https://example.com/tool)

<p align="right"><a href="#top">↑ Back to Top</a></p>
<p align="right">(<a href="#readme-top">back to top</a>)</p>
**[↑ Back to Top](#table-of-contents)**
"""
        dataset, errors, warnings = self._parse_markdown(md)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(dataset["stats"]["total_tutorials"], 2)

        # Strictness: non-anchor link or stray text still fails
        bad_md = """
* [Database](#build-your-own-database)

## Tutorials

#### Build your own `Database`
* [**C**: _Let's Build a Simple Database_](https://example.com/simpledb)
[External Link](https://example.com/not-a-nav-link)
"""
        _, bad_errors, _ = self._parse_markdown(bad_md)
        self.assertEqual(len(bad_errors), 1)
        self.assertIn("Unrecognized line", bad_errors[0])

    def test_toc_ignores_non_category_nav_anchors_and_validates_category_anchors(self) -> None:
        md = """
* [Ecosystem & Tools](#ecosystem--tools)
* [Learning Paths](#learning-paths)
* [Stats & Languages](#stats--languages)
* [Tutorials](#tutorials)
* [Contribute](#contribute)
* [Origins & License](#origins--license)
* [FAQ](#faq)
* [Back to Top](#top)

### Graphics & Games
<details open>
<summary>Categories</summary>

  * [3D Renderer](#build-your-own-3d-renderer)
  * [Uncategorized](#uncategorized)

</details>

## Tutorials

#### Build your own `3D Renderer`
* [**C++**: _TinyRenderer_](https://example.com/tinyrenderer)

#### Uncategorized
* [**Python**: _Build a Tool_](https://example.com/tool)
"""
        dataset, errors, warnings = self._parse_markdown(md)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(dataset["stats"]["total_categories"], 2)

        # Strictness: broken category anchor in TOC must still error
        bad_md = """
* [Ecosystem & Tools](#ecosystem--tools)
* [Missing Cat](#build-your-own-missing)
* [3D Renderer](#build-your-own-3d-renderer)

## Tutorials

#### Build your own `3D Renderer`
* [**C++**: _TinyRenderer_](https://example.com/tinyrenderer)
"""
        _, bad_errors, _ = self._parse_markdown(bad_md)
        self.assertEqual(len(bad_errors), 1)
        self.assertIn("#build-your-own-missing", bad_errors[0])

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
