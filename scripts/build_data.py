#!/usr/bin/env python3
"""
Parse README.md into structured JSON for the Build Your Own X web explorer & CLI,
and validate README formatting and structural integrity.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
README_PATH = ROOT_DIR / "README.md"
OUTPUT_JSON_PATH = ROOT_DIR / "docs" / "data" / "tutorials.json"

HEADING_RE = re.compile(r"^####\s+(?:Build your own\s+`([^`]+)`|(Uncategorized))\s*$")
TOC_RE = re.compile(r"^\*\s+\[([^\]]+)\]\(#([^)]+)\)\s*$")
TUTORIAL_RE = re.compile(
    r"^\*\s+\[\*\*([^*]+)\*\*:\s*(.+?)\]\((https?://[^)\s]+)\)(.*)$"
)
HORIZONTAL_RULE_RE = re.compile(r"^(?:-{3,}|\*{3,}|_{3,}|<hr\s*/?>)$", re.IGNORECASE)
NAV_LINE_RE = re.compile(
    r"^(?:"
    r"(?:\*\*|<sub>)?\[[^\]]+\]\(#[^)\s]+\)(?:\*\*|</sub>)?"
    r"|<p\s+align=[\"']right[\"']>\s*\(?<a\s+href=[\"']#[^\"'\s]+[\"']>.*?</a>\)?\s*</p>"
    r")$",
    re.IGNORECASE,
)

LANGUAGE_ALIASES: dict[str, str] = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "py": "Python",
    "python": "Python",
    "python 3": "Python",
    "python 3.5": "Python",
    "node": "Node.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "golang": "Go",
    "go": "Go",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "c": "C",
    "rust": "Rust",
    "java": "Java",
    "ruby": "Ruby",
    "php": "PHP",
    "kotlin": "Kotlin",
    "swift": "Swift",
    "haskell": "Haskell",
    "clojure": "Clojure",
    "elixir": "Elixir",
    "erlang": "Erlang",
    "scala": "Scala",
    "nim": "Nim",
    "lua": "Lua",
    "ocaml": "OCaml",
    "f#": "F#",
    "racket": "Racket",
    "scheme": "Scheme",
    "lisp": "Lisp",
    "common lisp": "Common Lisp",
    "crystal": "Crystal",
    "d": "D",
    "zig": "Zig",
    "assembly": "Assembly",
    "x86 assembly": "Assembly",
    "bash": "Shell",
    "shell": "Shell",
    "sh": "Shell",
    "perl": "Perl",
    "r": "R",
    "dart": "Dart",
    "elm": "Elm",
    "verilog": "Verilog",
    "vhdl": "VHDL",
    "webgl": "WebGL",
    "glsl": "GLSL",
    "html": "HTML/CSS",
    "css": "HTML/CSS",
    "pseudocode": "Pseudocode",
    "any": "Language Agnostic",
    "(any)": "Language Agnostic",
    "ats": "ATS",
}


def slugify(text: str) -> str:
    """Create a GitHub-compatible anchor slug from a heading."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def normalize_languages(raw_lang: str) -> list[str]:
    """Split and normalize a raw language string like 'C# / TypeScript / JavaScript'."""
    parts = re.split(r"\s*(?:/|,|&|\band\b|\+)\s*", raw_lang)
    # Handle C++ carefully so we don't split 'C++' on '+'
    if "+" in raw_lang:
        protected = raw_lang.replace("C++", "__CPP__").replace("c++", "__CPP__")
        parts = re.split(r"\s*(?:/|,|&|\band\b|\+)\s*", protected)
        parts = [p.replace("__CPP__", "C++") for p in parts]

    normalized: list[str] = []
    seen: set[str] = set()
    for part in parts:
        cleaned = part.strip()
        if not cleaned:
            continue
        mapped = LANGUAGE_ALIASES.get(cleaned.lower(), cleaned)
        if mapped not in seen:
            seen.add(mapped)
            normalized.append(mapped)
    return normalized or [raw_lang.strip()]


def clean_title(raw_title: str) -> str:
    """Strip surrounding markdown emphasis underscores/asterisks and excess whitespace."""
    title = raw_title.strip()
    if (title.startswith("_") and title.endswith("_")) or (
        title.startswith("*") and title.endswith("*")
    ):
        title = title[1:-1].strip()
    return re.sub(r"\s+", " ", title)


def make_tutorial_id(category_slug: str, url: str, title: str) -> str:
    """Create a short, deterministic unique ID for a tutorial."""
    digest = hashlib.sha1(f"{category_slug}|{url}|{title}".encode("utf-8")).hexdigest()
    return digest[:10]


def is_category_toc_anchor(anchor: str) -> bool:
    """Return True if a TOC anchor (without leading '#') targets a tutorial category."""
    normalized = anchor.lstrip("#").lower()
    return normalized.startswith("build-your-own-") or normalized == "uncategorized"


def parse_readme(readme_path: Path = README_PATH) -> tuple[dict[str, Any], list[str], list[str]]:
    """
    Parse README.md and return (dataset, errors, warnings).
    """
    content = readme_path.read_text(encoding="utf-8")
    lines = content.splitlines()

    errors: list[str] = []
    warnings: list[str] = []

    toc_entries: list[tuple[str, str]] = []
    categories: list[dict[str, Any]] = []
    tutorials: list[dict[str, Any]] = []

    in_tutorials = False
    seen_tutorials_section = False
    expecting_category_description = False
    current_category: str | None = None
    current_category_slug: str | None = None
    seen_urls: dict[str, int] = {}

    for idx, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()

        if line == "## Tutorials":
            in_tutorials = True
            seen_tutorials_section = True
            expecting_category_description = False
            continue
        if in_tutorials and line.startswith("## ") and line != "## Tutorials":
            in_tutorials = False
            expecting_category_description = False
            continue

        if not in_tutorials:
            if not seen_tutorials_section:
                toc_match = TOC_RE.match(line)
                if toc_match:
                    anchor = toc_match.group(2).strip()
                    if is_category_toc_anchor(anchor):
                        toc_entries.append((toc_match.group(1).strip(), anchor))
            continue

        if not line:
            continue

        heading_match = HEADING_RE.match(line)
        if heading_match:
            cat_name = heading_match.group(1) or heading_match.group(2)
            full_heading = f"Build your own {cat_name}" if heading_match.group(1) else cat_name
            cat_slug = slugify(full_heading)
            current_category = cat_name
            current_category_slug = cat_slug
            expecting_category_description = True
            categories.append(
                {
                    "name": cat_name,
                    "slug": cat_slug,
                    "anchor": f"#{cat_slug}",
                    "description": "",
                    "count": 0,
                }
            )
            continue

        # Optional single-line category description right after a category heading
        if expecting_category_description and line.startswith("> ") and categories:
            categories[-1]["description"] = line[2:].strip()
            expecting_category_description = False
            continue

        # Ignore clean navigation links and horizontal rules inside ## Tutorials
        if HORIZONTAL_RULE_RE.match(line) or NAV_LINE_RE.match(line):
            expecting_category_description = False
            continue

        # Handle wrapped "[video]" line after a tutorial bullet
        if line.lower() == "[video]" and tutorials:
            tutorials[-1]["is_video"] = True
            warnings.append(
                f"Line {idx}: Standalone '[video]' tag attached to previous tutorial; consider placing on same line."
            )
            continue

        tut_match = TUTORIAL_RE.match(line)
        if tut_match:
            if current_category is None or current_category_slug is None:
                errors.append(f"Line {idx}: Tutorial found before any category heading.")
                continue

            expecting_category_description = False
            raw_lang = tut_match.group(1).strip()
            raw_title = tut_match.group(2).strip()
            url = tut_match.group(3).strip()
            trailing = tut_match.group(4).strip()

            title = clean_title(raw_title)
            languages = normalize_languages(raw_lang)
            parsed_url = urlparse(url)
            domain = parsed_url.netloc.lower().removeprefix("www.")
            is_video = (
                "[video]" in trailing.lower()
                or "youtube.com" in domain
                or "youtu.be" in domain
                or "vimeo.com" in domain
            )

            if url in seen_urls:
                warnings.append(
                    f"Line {idx}: Duplicate URL also seen on line {seen_urls[url]}: {url}"
                )
            else:
                seen_urls[url] = idx

            entry = {
                "id": make_tutorial_id(current_category_slug, url, title),
                "category": current_category,
                "category_slug": current_category_slug,
                "title": title,
                "raw_language": raw_lang,
                "languages": languages,
                "url": url,
                "domain": domain,
                "is_video": is_video,
                "line": idx,
            }
            tutorials.append(entry)
            categories[-1]["count"] += 1
        else:
            errors.append(f"Line {idx}: Unrecognized line in Tutorials section: {line}")

    # Validate TOC matches section headings
    section_slugs = {c["slug"] for c in categories}
    toc_slugs = {anchor for _, anchor in toc_entries}

    for name, anchor in toc_entries:
        if anchor not in section_slugs:
            errors.append(f"TOC entry '{name}' points to missing anchor '#{anchor}'.")

    for cat in categories:
        if cat["slug"] not in toc_slugs:
            warnings.append(f"Category '{cat['name']}' is missing from the Table of Contents.")

    # Compute language counts
    lang_counter: Counter[str] = Counter()
    for t in tutorials:
        for lang in t["languages"]:
            lang_counter[lang] += 1

    languages_list = [
        {"name": lang, "count": count}
        for lang, count in sorted(lang_counter.items(), key=lambda x: (-x[1], x[0].lower()))
    ]

    video_count = sum(1 for t in tutorials if t["is_video"])
    dataset = {
        "schema_version": 1,
        "stats": {
            "total_tutorials": len(tutorials),
            "total_categories": len(categories),
            "total_languages": len(languages_list),
            "video_count": video_count,
            "article_count": len(tutorials) - video_count,
        },
        "categories": categories,
        "languages": languages_list,
        "tutorials": tutorials,
    }
    return dataset, errors, warnings


def serialize_dataset(dataset: dict[str, Any]) -> str:
    """Serialize dataset deterministically with trailing newline."""
    return json.dumps(dataset, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build docs/data/tutorials.json from README.md and validate formatting."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate README.md and verify docs/data/tutorials.json is up to date without writing.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_JSON_PATH,
        help="Output JSON path (default: docs/data/tutorials.json).",
    )
    args = parser.parse_args(argv)

    dataset, errors, warnings = parse_readme(README_PATH)
    stats = dataset["stats"]

    print(
        f"Parsed {stats['total_tutorials']} tutorials across "
        f"{stats['total_categories']} categories and {stats['total_languages']} languages "
        f"({stats['article_count']} guides, {stats['video_count']} videos)."
    )

    if warnings:
        print(f"\nWarnings ({len(warnings)}):")
        for w in warnings:
            print(f"  [WARN] {w}")

    if errors:
        print(f"\nErrors ({len(errors)}):", file=sys.stderr)
        for e in errors:
            print(f"  [ERROR] {e}", file=sys.stderr)
        return 1

    if args.strict and warnings:
        print("Strict mode enabled: failing due to warnings.", file=sys.stderr)
        return 1

    serialized = serialize_dataset(dataset)

    if args.check:
        if not args.output.exists():
            print(f"[ERROR] {args.output} does not exist. Run scripts/build_data.py.", file=sys.stderr)
            return 1
        existing = args.output.read_text(encoding="utf-8")
        if existing != serialized:
            print(
                f"[ERROR] {args.output} is out of sync with README.md. "
                "Run `python scripts/build_data.py` to regenerate it.",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {args.output} is valid and up to date.")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(serialized, encoding="utf-8", newline="\n")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
