#!/usr/bin/env python3
"""
Build Your Own X — Command-Line Explorer.

Search, filter, discover random tutorials, and inspect statistics from the terminal.
Uses docs/data/tutorials.json (automatically falling back to parsing README.md).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT_DIR / "docs" / "data" / "tutorials.json"


def load_dataset() -> dict[str, Any]:
    if DATA_PATH.exists():
        return json.loads(DATA_PATH.read_text(encoding="utf-8"))
    # Fallback to live parsing if JSON hasn't been built yet
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_data import parse_readme  # noqa: PLC0415

    dataset, _, _ = parse_readme()
    return dataset


class Style:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def wrap(self, code: str, text: str) -> str:
        if not self.enabled:
            return text
        return f"\033[{code}m{text}\033[0m"

    def bold(self, text: str) -> str:
        return self.wrap("1", text)

    def dim(self, text: str) -> str:
        return self.wrap("2", text)

    def cyan(self, text: str) -> str:
        return self.wrap("36", text)

    def green(self, text: str) -> str:
        return self.wrap("32", text)

    def yellow(self, text: str) -> str:
        return self.wrap("33", text)

    def magenta(self, text: str) -> str:
        return self.wrap("35", text)


def filter_tutorials(
    tutorials: list[dict[str, Any]],
    query: str | None = None,
    lang: str | None = None,
    category: str | None = None,
    only_video: bool = False,
    only_article: bool = False,
) -> list[dict[str, Any]]:
    results = tutorials

    if lang:
        lang_l = lang.lower()
        results = [
            t
            for t in results
            if any(l.lower() == lang_l or lang_l in l.lower() for l in t["languages"])
            or lang_l in t["raw_language"].lower()
        ]

    if category:
        cat_l = category.lower()
        results = [
            t
            for t in results
            if cat_l in t["category"].lower() or cat_l in t["category_slug"].lower()
        ]

    if only_video:
        results = [t for t in results if t["is_video"]]
    elif only_article:
        results = [t for t in results if not t["is_video"]]

    if query:
        terms = [term for term in query.lower().split() if term]
        filtered = []
        for t in results:
            haystack = " ".join(
                [t["title"], t["category"], t["raw_language"], " ".join(t["languages"]), t["domain"]]
            ).lower()
            if all(term in haystack for term in terms):
                filtered.append(t)
        results = filtered

    return results


def print_tutorials(items: list[dict[str, Any]], style: Style, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return

    if not items:
        print(style.yellow("No matching tutorials found."))
        return

    for idx, t in enumerate(items, start=1):
        badge = style.magenta(" [VIDEO]") if t["is_video"] else ""
        langs = ", ".join(t["languages"])
        print(
            f"{style.dim(f'{idx:>3}.')} {style.bold(t['title'])}{badge}\n"
            f"     {style.cyan(t['category'])}  |  {style.green(langs)}  |  {style.dim(t['url'])}"
        )


def cmd_search(args: argparse.Namespace, dataset: dict[str, Any], style: Style) -> int:
    query = " ".join(args.query) if args.query else None
    matches = filter_tutorials(
        dataset["tutorials"],
        query=query,
        lang=args.lang,
        category=args.category,
        only_video=args.video,
        only_article=args.article,
    )
    total = len(matches)
    shown = matches[: args.limit] if args.limit > 0 else matches
    if not args.json:
        print(style.bold(f"Found {total} tutorial(s)") + (f" (showing {len(shown)}):" if total > len(shown) else ":"))
    print_tutorials(shown, style, as_json=args.json)
    return 0


def cmd_random(args: argparse.Namespace, dataset: dict[str, Any], style: Style) -> int:
    pool = filter_tutorials(
        dataset["tutorials"],
        lang=args.lang,
        category=args.category,
        only_video=args.video,
        only_article=args.article,
    )
    if not pool:
        if args.json:
            print("[]")
        else:
            print(style.yellow("No tutorials match those filters."))
        return 1

    rng = random.Random(args.seed) if args.seed is not None else random
    count = min(args.count, len(pool))
    picks = rng.sample(pool, count)
    if not args.json:
        print(style.bold(f"Random pick(s) from {len(pool)} matching tutorials:"))
    print_tutorials(picks, style, as_json=args.json)
    return 0


def cmd_categories(args: argparse.Namespace, dataset: dict[str, Any], style: Style) -> int:
    cats = dataset["categories"]
    if args.sort == "count":
        cats = sorted(cats, key=lambda c: (-c["count"], c["name"].lower()))
    if args.json:
        print(json.dumps(cats, indent=2, ensure_ascii=False))
        return 0
    print(style.bold(f"Categories ({len(cats)}):"))
    for c in cats:
        print(f"  {style.cyan(c['name']):<42} {style.dim(str(c['count']).rjust(3))} tutorials")
    return 0


def cmd_languages(args: argparse.Namespace, dataset: dict[str, Any], style: Style) -> int:
    langs = dataset["languages"][: args.top] if args.top > 0 else dataset["languages"]
    if args.json:
        print(json.dumps(langs, indent=2, ensure_ascii=False))
        return 0
    print(style.bold(f"Top Languages ({len(langs)} of {len(dataset['languages'])}):"))
    max_count = max((l["count"] for l in langs), default=1)
    for l in langs:
        bar_len = max(1, round((l["count"] / max_count) * 24))
        bar = "#" * bar_len
        print(f"  {style.green(l['name']):<26} {str(l['count']).rjust(3)}  {style.dim(bar)}")
    return 0


def cmd_stats(args: argparse.Namespace, dataset: dict[str, Any], style: Style) -> int:
    stats = dataset["stats"]
    if args.json:
        print(json.dumps(stats, indent=2, ensure_ascii=False))
        return 0

    print(style.bold("Build Your Own X — Repository Statistics"))
    print(f"  Total Tutorials : {style.cyan(str(stats['total_tutorials']))}")
    print(f"  Categories      : {style.cyan(str(stats['total_categories']))}")
    print(f"  Languages       : {style.cyan(str(stats['total_languages']))}")
    print(f"  Written Guides  : {style.green(str(stats['article_count']))}")
    print(f"  Video Tutorials : {style.magenta(str(stats['video_count']))}")

    print("\n" + style.bold("Top 8 Languages:"))
    top_langs = dataset["languages"][:8]
    max_l = max((l["count"] for l in top_langs), default=1)
    for l in top_langs:
        bar = "#" * max(1, round((l["count"] / max_l) * 20))
        print(f"  {l['name']:<18} {str(l['count']).rjust(3)}  {style.green(bar)}")

    print("\n" + style.bold("Top 8 Categories:"))
    top_cats = sorted(dataset["categories"], key=lambda c: (-c["count"], c["name"]))[:8]
    max_c = max((c["count"] for c in top_cats), default=1)
    for c in top_cats:
        bar = "#" * max(1, round((c["count"] / max_c) * 20))
        print(f"  {c['name']:<32} {str(c['count']).rjust(3)}  {style.cyan(bar)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS, help="Disable ANSI colors.")

    parser = argparse.ArgumentParser(
        prog="byox",
        parents=[common],
        description="Build Your Own X — Search, filter, and explore tutorials from the CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # search
    p_search = sub.add_parser("search", parents=[common], help="Search tutorials by keyword, language, or category.")
    p_search.add_argument("query", nargs="*", help="Keywords to match against title, category, language, or domain.")
    p_search.add_argument("-l", "--lang", help="Filter by programming language (e.g. rust, python).")
    p_search.add_argument("-c", "--category", help="Filter by category name (e.g. database, web server).")
    p_search.add_argument("--video", action="store_true", help="Only show video tutorials.")
    p_search.add_argument("--article", action="store_true", help="Only show written guides.")
    p_search.add_argument("-n", "--limit", type=int, default=20, help="Max results to display (0 = all).")
    p_search.add_argument("--json", action="store_true", help="Output results as JSON.")
    p_search.set_defaults(func=cmd_search)

    # random
    p_rand = sub.add_parser("random", parents=[common], help="Pick random tutorial(s) to build today.")
    p_rand.add_argument("-l", "--lang", help="Filter by programming language.")
    p_rand.add_argument("-c", "--category", help="Filter by category.")
    p_rand.add_argument("--video", action="store_true", help="Only pick video tutorials.")
    p_rand.add_argument("--article", action="store_true", help="Only pick written guides.")
    p_rand.add_argument("-n", "--count", type=int, default=1, help="Number of random tutorials to pick.")
    p_rand.add_argument("--seed", type=int, default=None, help="Optional random seed for reproducibility.")
    p_rand.add_argument("--json", action="store_true", help="Output results as JSON.")
    p_rand.set_defaults(func=cmd_random)

    # categories
    p_cat = sub.add_parser("categories", parents=[common], help="List all tutorial categories.")
    p_cat.add_argument("--sort", choices=["name", "count"], default="name", help="Sort order.")
    p_cat.add_argument("--json", action="store_true", help="Output results as JSON.")
    p_cat.set_defaults(func=cmd_categories)

    # languages
    p_lang = sub.add_parser("languages", parents=[common], help="List programming languages ranked by tutorial count.")
    p_lang.add_argument("--top", type=int, default=20, help="Show top N languages (0 = all).")
    p_lang.add_argument("--json", action="store_true", help="Output results as JSON.")
    p_lang.set_defaults(func=cmd_languages)

    # stats
    p_stats = sub.add_parser("stats", parents=[common], help="Show repository statistics and charts.")
    p_stats.add_argument("--json", action="store_true", help="Output stats as JSON.")
    p_stats.set_defaults(func=cmd_stats)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    use_color = sys.stdout.isatty() and not getattr(args, "no_color", False)
    style = Style(use_color)
    dataset = load_dataset()
    return args.func(args, dataset, style)


if __name__ == "__main__":
    raise SystemExit(main())
