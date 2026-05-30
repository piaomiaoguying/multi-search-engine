#!/usr/bin/env python3
"""Volcengine Web Search CLI — wraps open.feedcoopapi.com/search_api/web_search."""

import argparse
import json
import os
import sys
import requests

ENDPOINT = "https://open.feedcoopapi.com/search_api/web_search"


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

API_KEY = os.environ.get("VOLCENGINE_API_KEY", "")

TIME_RANGE_MAP = {
    "day": "OneDay",
    "week": "OneWeek",
    "month": "OneMonth",
    "year": "OneYear",
}


def _call_api(query: str, count: int = 10, time_range: str = None,
              sites: str = None, block_hosts: str = None,
              need_content: bool = True, content_format: str = "markdown",
              search_type: str = "web") -> str:
    body = {
        "Query": query,
        "SearchType": search_type,
        "Count": min(count, 50),
    }
    if time_range:
        body["TimeRange"] = TIME_RANGE_MAP.get(time_range, time_range)
    filt = {}
    if sites:
        filt["Sites"] = sites
    if block_hosts:
        filt["BlockHosts"] = block_hosts
    if need_content:
        filt["NeedContent"] = True
    body["Filter"] = filt
    body["NeedSummary"] = True
    body["ContentFormats"] = content_format

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {API_KEY}",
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

    # Check for API-level errors
    meta = raw.get("ResponseMetadata", {})
    if meta.get("Error"):
        err = meta["Error"]
        print(f"API Error [{err.get('Code', '?')}]: {err.get('Message', str(err))}", file=sys.stderr)
        sys.exit(1)

    result = raw.get("Result", {})
    web_results = result.get("WebResults") or []
    search_ctx = result.get("SearchContext", {})
    time_cost = result.get("TimeCost", 0)
    result_count = result.get("ResultCount", 0)

    return _format_output(query, web_results, search_ctx, time_cost, result_count)


def _format_output(query: str, items: list, ctx: dict, time_cost: int, total: int) -> str:
    lines = [
        f"## Volcengine Search Results ({len(items)} of {total} results, {time_cost}ms)",
        f"*OriginQuery: {ctx.get('OriginQuery', query)}*",
        "",
    ]
    for i, r in enumerate(items, 1):
        title = r.get("Title", "无标题")
        url = r.get("Url", "")
        site = r.get("SiteName", "")
        snippet = r.get("Snippet", "")
        summary = r.get("Summary", "")
        content = r.get("Content", "")
        pub_time = r.get("PublishTime", "")
        auth = r.get("AuthInfoDes", "")

        lines.append(f"### {i}. {title}")
        if site:
            lines.append(f"- **来源**: {site}" + (f" ({auth})" if auth else ""))
        if pub_time:
            lines.append(f"- **日期**: {pub_time}")
        if url:
            lines.append(f"- **URL**: {url}")
        # Prefer Summary over Snippet for LLM use
        text = summary or snippet
        if text and len(text) > 300:
            lines.append(f"- {text[:500]}...")
        elif text:
            lines.append(f"- {text}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        prog="volcengine_search",
        description="Volcengine Web Search CLI — wraps open.feedcoopapi.com/search_api/web_search.",
    )
    parser.add_argument("query", help="Search query (1-100 chars)")
    parser.add_argument("--max_results", "-m", type=int, default=10,
                        help="Number of results (default 10, max 50)")
    parser.add_argument("--freshness", "-f",
                        choices=["day", "week", "month", "year"],
                        help="Time filter (day/week/month/year)")
    parser.add_argument("--time_range", help="Custom range, e.g. '2025-01-01..2025-12-31'")
    parser.add_argument("--sites", help="Pipe-separated sites, e.g. 'sina.com.cn|qq.com'")
    parser.add_argument("--block_hosts", help="Pipe-separated blocked hosts, e.g. 'zhihu.com'")
    parser.add_argument("--no_content", action="store_true",
                        help="Skip full content (faster)")
    parser.add_argument("--api_key", default=API_KEY,
                        help="API key (default from VOLCENGINE_API_KEY env)")

    args = parser.parse_args()

    if not args.api_key:
        print("Error: No API key. Set VOLCENGINE_API_KEY in scripts/volcengine/.env or pass --api_key.", file=sys.stderr)
        sys.exit(1)

    tr = args.time_range or args.freshness

    print(_call_api(
        query=args.query,
        count=args.max_results,
        time_range=tr,
        sites=args.sites,
        block_hosts=args.block_hosts,
        need_content=not args.no_content,
    ))


if __name__ == "__main__":
    main()
