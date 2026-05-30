#!/usr/bin/env python3
"""Baidu Search CLI — wraps qianfan.baidubce.com web_search API."""

import argparse
import json
import os
import sys
import requests

ENDPOINT = "https://qianfan.baidubce.com/v2/ai_search/web_search"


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

API_KEY = os.environ.get("BAIDU_API_KEY", "")


def _call_api(query: str, top_k: int = 10, freshness: str = None,
              site: list = None, block_sites: list = None,
              edition: str = "standard") -> str:
    body = {
        "messages": [{"content": query, "role": "user"}],
        "search_source": "baidu_search_v2",
        "resource_type_filter": [{"type": "web", "top_k": min(top_k, 50)}],
    }
    if edition:
        body["edition"] = edition
    if freshness:
        body["search_recency_filter"] = freshness
    if site:
        body["search_filter"] = body.get("search_filter", {})
        body["search_filter"]["match"] = body["search_filter"].get("match", {})
        body["search_filter"]["match"]["site"] = site
    if block_sites:
        body["search_filter"] = body.get("search_filter", {})
        body["search_filter"]["block_websites"] = block_sites

    headers = {
        "Content-Type": "application/json",
        "X-Appbuilder-Authorization": f"Bearer {API_KEY}",
    }

    try:
        resp = requests.post(ENDPOINT, json=body, headers=headers, timeout=30)
        resp.raise_for_status()
        raw = resp.json()
    except requests.exceptions.HTTPError as e:
        print(f"HTTP {e.response.status_code}: {e.response.text[:500]}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        print(f"Connection Error: {e}", file=sys.stderr)
        sys.exit(1)

    if "code" in raw and raw.get("message"):
        code = raw.get("code", "?")
        msg = raw.get("message", str(raw))
        print(f"API Error [{code}]: {msg}", file=sys.stderr)
        sys.exit(1)

    return _format_output(raw, query)


def _format_output(data: dict, query: str) -> str:
    refs = data.get("references", [])
    if not refs:
        return f"## Baidu Search: 0 results for \"{query}\""

    lines = [f"## Baidu Search Results ({len(refs)} results)", ""]
    for r in refs:
        idx = r.get("id", "?")
        title = r.get("title", "无标题")
        url = r.get("url", "")
        snippet = r.get("content", r.get("snippet", ""))
        date_str = r.get("date", "")
        website = r.get("website", "")
        anchor = r.get("web_anchor", "")

        lines.append(f"### {idx}. {title}")
        if website or anchor:
            lines.append(f"- **来源**: {anchor or website}")
        if date_str:
            lines.append(f"- **日期**: {date_str}")
        lines.append(f"- **URL**: {url}")
        if snippet:
            lines.append(f"- {snippet}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        prog="baidu_search",
        description="Baidu Search CLI — wraps qianfan.baidubce.com web_search API.",
    )
    parser.add_argument("query", help="Search query (max 72 chars, ~36 Chinese chars)")
    parser.add_argument("--max_results", "-m", type=int, default=10,
                        help="Max results (default 10, max 50)")
    parser.add_argument("--freshness", "-f",
                        choices=["week", "month", "semiyear", "year"],
                        help="Time filter")
    parser.add_argument("--site", action="append",
                        help="Limit to specific site (repeatable, max 100)")
    parser.add_argument("--block_sites", action="append",
                        help="Block specific site (repeatable)")
    parser.add_argument("--edition", choices=["standard", "lite"], default="standard",
                        help="Search edition (default: standard)")
    parser.add_argument("--api_key", default=API_KEY,
                        help="API key (default from BAIDU_API_KEY env)")

    args = parser.parse_args()

    if not args.api_key:
        print("Error: No API key. Set BAIDU_API_KEY in scripts/baidu/.env or pass --api_key.", file=sys.stderr)
        sys.exit(1)

    print(_call_api(
        query=args.query,
        top_k=args.max_results,
        freshness=args.freshness,
        site=args.site,
        block_sites=args.block_sites,
        edition=args.edition,
    ))


if __name__ == "__main__":
    main()
