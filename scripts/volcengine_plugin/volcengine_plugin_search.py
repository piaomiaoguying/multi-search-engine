#!/usr/bin/env python3
"""通过豆包 Responses API 联网搜索，按候选顺序自动切换模型。"""

import argparse
import os
import sys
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
# 仅包含用户已开通的模型类别；ID 已通过方舟 models.list 核实。
# 优先低成本通用模型，专用模型和高成本模型靠后；额度不在本地硬编码。
DEFAULT_MODELS = (
    "doubao-seed-2-0-mini-260428",
    "doubao-seed-2-0-lite-260428",
    "doubao-seed-1-6-flash-250828",
    "doubao-seed-1-8-251228",
    "doubao-seed-2-1-turbo-260628",
    "doubao-seed-1-6-251015",
    "doubao-1-5-lite-32k-250115",
    "doubao-1-5-pro-32k-250115",
    "doubao-seed-1-6-vision-250815",
    "doubao-1.5-vision-lite-250315",
    "doubao-1-5-vision-pro-32k-250115",
    "doubao-seed-character-260628",
    "doubao-seed-code-preview-251028",
    "doubao-seed-2-0-code-preview-260215",
    "doubao-seed-2-1-pro-260628",
    "doubao-seed-evolving",
)


def _field(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _parse_response(response):
    queries, results, answers = [], [], []
    for item in _field(response, "output", []) or []:
        action = _field(item, "action")
        if action:
            query = _field(action, "query")
            if query:
                queries.extend(query if isinstance(query, list) else [query])
            for result in _field(action, "results", []) or []:
                results.append({
                    "title": _field(result, "title", ""),
                    "url": _field(result, "url", ""),
                    "snippet": (_field(result, "snippet") or _field(result, "content", "") or "")[:300],
                    "source": _field(result, "source", ""),
                })
        for block in _field(item, "content", []) or []:
            if _field(block, "type") == "output_text":
                answers.append(_field(block, "text", ""))
                for annotation in _field(block, "annotations", []) or []:
                    if _field(annotation, "type") == "url_citation":
                        citation = _field(annotation, "url_citation", annotation)
                        results.append({
                            "title": _field(citation, "title", ""),
                            "url": _field(citation, "url", ""),
                            "snippet": "", "source": "",
                        })
    return queries, results, "".join(answers)


def _call_api(query: str, max_keyword: int = 3, limit: int = 10,
              max_tool_calls: int = 2, api_key=None, models=None,
              timeout: float = 45) -> str:
    models = list(dict.fromkeys(DEFAULT_MODELS if models is None else models))
    if not models:
        raise ValueError("模型候选列表不能为空")
    # 禁用 SDK 自动重试，避免额度/权限错误导致同一个模型重复请求。
    with OpenAI(base_url=BASE_URL, api_key=API_KEY if api_key is None else api_key,
                timeout=timeout, max_retries=0) as client:
        for index, model in enumerate(models, 1):
            print(f"Volcengine Plugin: [{index}/{len(models)}] {model}", file=sys.stderr)
            try:
                # 不传 stream=False，避免方舟拒绝显式非流式参数。
                response = client.responses.create(
                    model=model,
                    input=[{"role": "user", "content": query}],
                    tools=[{"type": "web_search", "max_keyword": max_keyword, "limit": limit}],
                    tool_choice="required",
                    max_tool_calls=max_tool_calls,
                )
                if _field(response, "error"):
                    raise RuntimeError(str(_field(response, "error")))
                if _field(response, "status") in ("failed", "incomplete", "cancelled"):
                    raise RuntimeError(f"响应未完成：{_field(response, 'status')}")
                queries, results, answer = _parse_response(response)
                results = [r for r in results if r["url"]]
                if not results:
                    raise RuntimeError("未返回可引用的搜索结果，不能视为搜索成功")
                return _format_output(query, queries, results, answer, model)
            except Exception as e:
                # 无效凭证对所有模型都无效，不继续遍历。403 可能是单模型权限问题。
                if getattr(e, "status_code", None) == 401:
                    raise RuntimeError("API key 认证失败，请检查 ARK_API_KEY 或 --api_key") from e
                message = str(e).replace(api_key or API_KEY, "[REDACTED]") if (api_key or API_KEY) else str(e)
                print(f"Volcengine Plugin: {model} 失败：{message[:600]}", file=sys.stderr)
    raise RuntimeError(f"全部 {len(models)} 个候选模型均未完成搜索；逐项原因见 stderr")


def _format_output(query: str, queries: list, results: list, answer: str,
                   model: str = "") -> str:
    lines = ["## Volcengine Web Search Plugin Results", ""]
    if model:
        lines.extend([f"**Model**: {model}", ""])
    if queries:
        lines.extend([f"**Search Keywords**: {', '.join(queries)}", ""])
    unique = {r["url"]: r for r in reversed(results)}
    if unique:
        lines.append(f"### Search Results ({len(unique)} items)")
        for i, r in enumerate(reversed(list(unique.values())), 1):
            lines.append(f"**{i}. [{r['title'] or r['url']}]({r['url']})**")
            if r["source"]:
                lines.append(f"  *来源: {r['source']}*")
            if r["snippet"]:
                lines.append(f"  > {r['snippet'][:300]}")
            lines.append("")
    if answer:
        lines.extend(["### Model Answer (synthesized)", answer[:2000]])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        prog="volcengine_plugin_search",
        description="豆包联网搜索，失败时按顺序切换已配置模型。",
    )
    parser.add_argument("query", help="自然语言搜索问题")
    parser.add_argument("--max_keyword", type=int, choices=range(1, 51), default=3)
    parser.add_argument("--limit", type=int, choices=range(1, 21), default=10)
    parser.add_argument("--max_tool_calls", type=int, choices=range(1, 11), default=2)
    parser.add_argument("--api_key", default=API_KEY)
    parser.add_argument("--models", default=os.environ.get("ARK_SEARCH_MODELS", ",".join(DEFAULT_MODELS)),
                        help="逗号分隔的模型 ID，覆盖默认候选列表和顺序")
    parser.add_argument("--timeout", type=float, default=45, help="单次请求超时秒数，默认 45")
    args = parser.parse_args()
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not args.api_key:
        parser.error("请配置 ARK_API_KEY 或传入 --api_key")
    if not models or args.timeout <= 0:
        parser.error("模型列表不能为空，timeout 必须大于 0")
    try:
        print(_call_api(args.query, args.max_keyword, args.limit, args.max_tool_calls,
                        api_key=args.api_key, models=models, timeout=args.timeout))
    except Exception as e:
        print(f"Volcengine Plugin API Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
