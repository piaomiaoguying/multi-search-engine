#!/usr/bin/env python3
"""Volcengine Web Search Plugin CLI — uses 豆包 Responses API with web_search tool.

Unlike the standalone Volcengine search API, this is a model-powered search:
the model decides whether and what to search, then returns integrated results.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from openai import OpenAI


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

API_KEY = os.environ.get("ARK_API_KEY", "")
BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"


def _call_api(query: str, max_keyword: int = 3, limit: int = 10,
              max_tool_calls: int = 2) -> str:
    """Call 豆包 Responses API with streaming; fall back to non-streaming on timeout/error."""

    tools = [{
        "type": "web_search",
        "max_keyword": max_keyword,
        "limit": limit,
    }]

    last_error = None

    for attempt, use_stream in enumerate((True, False), 1):
        client = OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=90)

        search_queries = []
        search_results = []
        model_answer = ""

        try:
            kwargs = {
                "model": "doubao-seed-1-6-250615",
                "input": [{"role": "user", "content": query}],
                "tools": tools,
                "max_tool_calls": max_tool_calls,
            }
            if use_stream:  # Volcengine rejects explicit `stream=False`
                kwargs["stream"] = True
            response = client.responses.create(**kwargs)

            if use_stream:
                for event in response:
                    ev_type = getattr(event, "type", "")

                    if (ev_type == "response.output_item.done"
                            and hasattr(event, "item")
                            and hasattr(event.item, "action")):
                        action = event.item.action
                        if hasattr(action, "query"):
                            search_queries.append(action.query)
                        if hasattr(action, "results"):
                            for r in action.results:
                                search_results.append({
                                    "title": getattr(r, "title", ""),
                                    "url": getattr(r, "url", ""),
                                    "snippet": getattr(r, "snippet", getattr(r, "content", ""))[:300],
                                    "source": getattr(r, "source", ""),
                                })

                    if ev_type == "response.output_text.delta":
                        model_answer += getattr(event, "delta", "")
            else:
                # Non-streaming fallback: parse output_items directly
                for item in getattr(response, "output", []):
                    if hasattr(item, "action"):
                        action = item.action
                        if hasattr(action, "query"):
                            search_queries.append(action.query)
                        if hasattr(action, "results"):
                            for r in action.results:
                                search_results.append({
                                    "title": getattr(r, "title", ""),
                                    "url": getattr(r, "url", ""),
                                    "snippet": getattr(r, "snippet", getattr(r, "content", ""))[:300],
                                    "source": getattr(r, "source", ""),
                                })
                    if hasattr(item, "content"):
                        for block in getattr(item.content, "output_texts", []):
                            model_answer += getattr(block, "text", "")

            return _format_output(query, search_queries, search_results, model_answer)

        except Exception as e:
            last_error = e
            if attempt == 1 and use_stream:
                print(f"Volcengine Plugin: stream failed ({e}), retrying in non-streaming mode...", file=sys.stderr)
            continue

    print(f"Volcengine Plugin API Error: {last_error}", file=sys.stderr)
    return f"## Volcengine Web Search Plugin Results\n\n*API Error after retries: {last_error}*\n"


def _format_output(query: str, queries: list, results: list, answer: str) -> str:
    lines = [f"## Volcengine Web Search Plugin Results", ""]

    if queries:
        lines.append(f"**Search Keywords**: {', '.join(queries)}")
        lines.append("")

    if results:
        lines.append(f"### Search Results ({len(results)} items)")
        lines.append("")
        seen_urls = set()
        for i, r in enumerate(results, 1):
            if r["url"] in seen_urls:
                continue
            seen_urls.add(r["url"])
            lines.append(f"**{i}. [{r['title']}]({r['url']})**")
            if r["source"]:
                lines.append(f"  *来源: {r['source']}*")
            if r["snippet"]:
                lines.append(f"  > {r['snippet'][:300]}")
            lines.append("")

    if answer:
        lines.append("### Model Answer (synthesized)")
        lines.append(answer[:2000])

    if not queries and not results:
        lines.append("*Model chose not to search. No results.*")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        prog="volcengine_plugin_search",
        description="Volcengine Web Search Plugin — uses 豆包 Responses API with web_search tool.",
    )
    parser.add_argument("query", help="Search query (natural language)")
    parser.add_argument("--max_keyword", type=int, default=3,
                        help="Max search keywords (1-50, default 3)")
    parser.add_argument("--limit", type=int, default=10,
                        help="Max results per search (1-20, default 10)")
    parser.add_argument("--max_tool_calls", type=int, default=2,
                        help="Max search rounds (1-10, default 2)")
    parser.add_argument("--api_key", default=API_KEY,
                        help="API key (default from ARK_API_KEY env)")

    args = parser.parse_args()

    if not args.api_key:
        print("Error: No API key. Set ARK_API_KEY in scripts/volcengine_plugin/.env or pass --api_key.", file=sys.stderr)
        sys.exit(1)

    print(_call_api(
        query=args.query,
        max_keyword=args.max_keyword,
        limit=args.limit,
        max_tool_calls=args.max_tool_calls,
    ))


if __name__ == "__main__":
    main()
