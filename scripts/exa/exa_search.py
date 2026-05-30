#!/usr/bin/env python3
"""Exa Search CLI — wraps api.exa.ai/search endpoint."""

import argparse
import json
import os
import sys
from exa_py import Exa


def _load_env():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(script_dir, ".env")
    if os.path.isfile(env_path):
        with open(env_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip().lstrip("﻿")
                value = value.strip().strip("\"'").strip()
                if key and value:
                    os.environ[key] = value


_load_env()

API_KEY = os.environ.get("EXA_API_KEY", "")


def _call_api(query: str, num_results: int = 10, category: str = None,
              include_domains: list = None, exclude_domains: list = None,
              start_date: str = None, end_date: str = None,
              highlights: bool = True, text: bool = False) -> str:
    exa = Exa(api_key=API_KEY)

    contents = {"highlights": highlights}
    if text:
        contents["text"] = {"max_characters": 8000}

    kwargs = {
        "num_results": num_results,
        "contents": contents,
    }
    if category:
        kwargs["category"] = category
    if include_domains:
        kwargs["include_domains"] = include_domains
    if exclude_domains:
        kwargs["exclude_domains"] = exclude_domains
    if start_date:
        kwargs["start_published_date"] = start_date
    if end_date:
        kwargs["end_published_date"] = end_date

    try:
        result = exa.search(query, **kwargs)
    except Exception as e:
        print(f"API Error: {e}", file=sys.stderr)
        sys.exit(1)

    return _format_output(query, result.results, result.cost_dollars)


def _format_output(query: str, items: list, cost) -> str:
    lines = [
        f"## Exa Search Results ({len(items)} results)",
        f"*Cost: ${cost.total:.4f}*",
        "",
    ]
    for i, r in enumerate(items, 1):
        lines.append(f"### {i}. {r.title}")
        lines.append(f"- **URL**: {r.url}")
        if r.published_date:
            lines.append(f"- **Date**: {r.published_date}")
        if r.author:
            lines.append(f"- **Author**: {r.author}")
        if r.highlights:
            for h in r.highlights[:3]:
                lines.append(f"- > {h}")
        if hasattr(r, "text") and r.text:
            lines.append(f"- {r.text[:500]}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        prog="exa_search",
        description="Exa Search CLI — wraps api.exa.ai/search endpoint.",
    )
    parser.add_argument("query", help="Search query")
    parser.add_argument("--max_results", "-m", type=int, default=10,
                        help="Number of results (default 10, max 100)")
    parser.add_argument("--category", "-c",
                        choices=["company", "people", "research paper", "news",
                                 "personal site", "financial report"],
                        help="Content category filter")
    parser.add_argument("--include_domains", action="append",
                        help="Only include these domains (repeatable)")
    parser.add_argument("--exclude_domains", action="append",
                        help="Exclude these domains (repeatable)")
    parser.add_argument("--start_date", help="ISO date (YYYY-MM-DD)")
    parser.add_argument("--end_date", help="ISO date (YYYY-MM-DD)")
    parser.add_argument("--text", action="store_true",
                        help="Include full page text (default: highlights only)")
    parser.add_argument("--api_key", default=API_KEY,
                        help="API key (default from EXA_API_KEY env)")

    args = parser.parse_args()

    if not args.api_key:
        print("Error: No API key. Set EXA_API_KEY in scripts/exa/.env or pass --api_key.", file=sys.stderr)
        sys.exit(1)

    print(_call_api(
        query=args.query,
        num_results=min(args.max_results, 100),
        category=args.category,
        include_domains=args.include_domains,
        exclude_domains=args.exclude_domains,
        start_date=args.start_date,
        end_date=args.end_date,
        highlights=True,
        text=args.text,
    ))


if __name__ == "__main__":
    main()
