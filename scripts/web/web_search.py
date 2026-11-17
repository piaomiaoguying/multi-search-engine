#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web_search.py — 网页搜索引擎（Bing 中国/国际、DuckDuckGo、Google 入口）。

零第三方依赖，仅使用 Python 3.7+ 标准库。

设计要点：
- Bing 中国/国际：大陆直连，脚本抓取并解析结果；
- DuckDuckGo：使用 lite 端点（无 JS、结构稳定），国际网络下需代理；
- Google / Google 香港：结果页需要 JavaScript，脚本不抓取，只输出搜索链接与
  Agent 抓取提示，由 cloak-fetch 等支持 JS 的工具完成方式 A；
- 网络错误（超时/SSL EOF）自动重试，支持 --proxy / --no-proxy；
- 结果跨引擎按规范化 URL 去重，多引擎命中的排前。

示例：
  python web_search.py "FastAPI 教程" -e bing-cn,bing-int --json
  python web_search.py "vector database comparison" -e duckduckgo \
      --proxy http://127.0.0.1:7890 --json
  python web_search.py "ai news" -e google,google-hk --json   # 仅链接 + 抓取提示
"""

import argparse
import base64
import gzip
import html as _html
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

ENGINES = {
    "bing-cn": {
        "name": "必应中国",
        "group": "domestic",
        "access": "direct",
        "script_fetch": True,
        "url": "https://cn.bing.com/search?q={q}&ensearch=0",
        "best": "中文/综合，大陆直连稳定，默认首选",
    },
    "bing-int": {
        "name": "必应国际入口",
        "group": "domestic",
        "access": "direct",
        "script_fetch": True,
        "url": "https://cn.bing.com/search?q={q}&ensearch=1",
        "best": "大陆直出英文/国际结果",
    },
    "duckduckgo": {
        "name": "DuckDuckGo",
        "group": "international",
        "access": "intl",
        "script_fetch": True,
        "url": "https://lite.duckduckgo.com/lite/?q={q}",
        "best": "隐私检索，lite 端点无 JS、结构稳定",
    },
    "google": {
        "name": "Google",
        "group": "international",
        "access": "intl",
        "script_fetch": False,
        "url": "https://www.google.com/search?q={q}",
        "best": "英文技术资料、官方文档覆盖最广",
        "agent_note": "结果页需 JavaScript，请用支持 JS 的抓取工具（如 cloak-fetch）打开搜索链接",
    },
    "google-hk": {
        "name": "Google 香港",
        "group": "international",
        "access": "intl",
        "script_fetch": False,
        "url": "https://www.google.com.hk/search?q={q}",
        "best": "Google 备用入口，中文权重略高",
        "agent_note": "结果页需 JavaScript，请用支持 JS 的抓取工具（如 cloak-fetch）打开搜索链接",
    },
}

DEFAULT_ENGINES = "bing-cn,bing-int,duckduckgo"

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "spm", "from", "isappinstalled", "ie", "f",
    "rsv_bp", "rsv_sug3", "oq",
}


def apply_proxy(args):
    """--proxy / --no-proxy 优先于环境变量。"""
    if args.proxy:
        for key in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
            os.environ[key] = args.proxy
        for key in ("all_proxy", "ALL_PROXY"):
            os.environ.pop(key, None)
    elif args.no_proxy:
        for key in ("http_proxy", "https_proxy", "all_proxy",
                    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
            os.environ.pop(key, None)


def build_link(engine_id, query, time_code=None):
    q = urllib.parse.quote(query, safe=":=")
    url = ENGINES[engine_id]["url"].format(q=q)
    if time_code and engine_id == "duckduckgo":
        url += "&df=" + ("d" if time_code == "h" else time_code)
    return url


def _decode(body, headers):
    if headers.get("Content-Encoding", "") == "gzip":
        body = gzip.GzipFile(fileobj=io.BytesIO(body)).read()
    charset = headers.get_content_charset()
    for enc in (charset, "utf-8", "gb18030"):
        if not enc:
            continue
        try:
            return body.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return body.decode("utf-8", errors="replace")


def http_get(url, timeout):
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, _decode(resp.read(), resp.headers), resp.geturl()


def fetch_page(engine_id, url, args):
    """抓取单页；网络错误按 --retries 重试，DDG 的 202 也视为可重试。"""
    retries = max(0, args.retries)
    last_err = None
    for attempt in range(retries + 1):
        try:
            status, text, final_url = http_get(url, args.timeout)
            if status == 202 and engine_id == "duckduckgo" and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            return status, text, final_url
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 418, 429, 503) and attempt == 0:
                # 会话预热：访问同站首页后重试一次
                parsed = urllib.parse.urlparse(url)
                home = "{}://{}/".format(parsed.scheme, parsed.netloc)
                try:
                    http_get(home, args.timeout)
                    time.sleep(2)
                    continue
                except Exception as warm_err:
                    last_err = warm_err
            elif exc.code in (500, 502, 504) and attempt < retries:
                last_err = exc
                time.sleep(2 * (attempt + 1))
                continue
            else:
                raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    if last_err is not None:
        raise last_err
    raise RuntimeError("fetch failed")


def _clean_text(raw):
    text = re.sub(r"<[^>]+>", "", raw)
    text = _html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def unwrap_bing(href):
    """bing.com/ck/a?...&u=a1<base64url> → 真实 URL。"""
    if "bing.com/ck/a" in href:
        u = urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("u", [""])[0]
        if u.startswith("a1"):
            raw = u[2:]
            raw += "=" * (-len(raw) % 4)
            try:
                return base64.urlsafe_b64decode(raw).decode("utf-8")
            except Exception:
                return href
    return href


def unwrap_ddg(href):
    """duckduckgo.com/l/?uddg=<真实URL> → 真实 URL。"""
    if "duckduckgo.com/l/" in href:
        uddg = urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("uddg", [""])[0]
        if uddg:
            return uddg
    return href


def normalize_url(url):
    try:
        parsed = urllib.parse.urlparse(url)
        host = parsed.netloc.lower().replace("www.", "")
        query = [(k, v) for k, v in urllib.parse.parse_qsl(parsed.query)
                 if k.lower() not in TRACKING_PARAMS]
        path = parsed.path.rstrip("/")
        return urllib.parse.urlunparse(
            (parsed.scheme.lower(), host, path, "", urllib.parse.urlencode(sorted(query)), "")
        )
    except Exception:
        return url


def is_noise(title):
    low = title.lower().strip()
    if len(title) < 4:
        return True
    return low in {"related searches", "相关搜索", "更多结果", "网页搜索结果"}


def extract_bing(page, limit):
    out, seen = [], set()
    for match in re.finditer(
            r'<h2[^>]*>\s*<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>',
            page, flags=re.S | re.I):
        href, title = match.group(1), _clean_text(match.group(2))
        if is_noise(title):
            continue
        key = normalize_url(href)
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title, "url": href, "snippet": ""})
        if len(out) >= limit:
            break
    return out


def extract_ddg(page, limit):
    out, seen = [], set()
    patterns = [
        r'<a\b([^>]*class=["\']result-link["\'][^>]*)>(.*?)</a>',
        r'<a\b([^>]*class=["\']result__a["\'][^>]*)>(.*?)</a>',
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, page, flags=re.S | re.I):
            attrs, inner = match.group(1), match.group(2)
            href_match = re.search(r'href="([^"]+)"', attrs)
            if not href_match:
                continue
            title = _clean_text(inner)
            if is_noise(title):
                continue
            href = href_match.group(1)
            key = normalize_url(href)
            if key in seen:
                continue
            seen.add(key)
            out.append({"title": title, "url": href, "snippet": ""})
            if len(out) >= limit:
                return out
    return out


def extract_ddg_snippets(page):
    snippets = [_clean_text(s) for s in re.findall(
        r'class=["\']result-snippet["\'][^>]*>(.*?)</td>', page, flags=re.S)]
    if not snippets:
        snippets = [_clean_text(s) for s in re.findall(
            r'class="result__snippet"[^>]*>(.*?)</a>', page, flags=re.S)]
    return [s for s in snippets if s]


def extract_results(engine_id, page, limit):
    if engine_id in ("bing-cn", "bing-int"):
        raw = extract_bing(page, limit)
    elif engine_id == "duckduckgo":
        raw = extract_ddg(page, limit)
    else:
        raw = []

    out, seen = [], set()
    for item in raw:
        href = item["url"].strip()
        if href.startswith("//"):
            href = "https:" + href
        # 必须先反转义再解跳转：中转参数中的 &amp; 会让 parse_qs 读不到 u/uddg
        href = _html.unescape(href)
        if engine_id in ("bing-cn", "bing-int"):
            href = unwrap_bing(href)
        elif engine_id == "duckduckgo":
            href = unwrap_ddg(href)
        key = normalize_url(href)
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": item["title"], "url": href,
                    "snippet": item.get("snippet", "")})
        if len(out) >= limit:
            break

    if engine_id == "duckduckgo":
        snippets = extract_ddg_snippets(page)
        for index, item in enumerate(out):
            if index < len(snippets):
                item["snippet"] = snippets[index]
    return out


def merge_results(per_engine):
    merged = {}
    order = []
    for engine_id, results in per_engine:
        for rank, item in enumerate(results):
            key = normalize_url(item["url"])
            if key not in merged:
                merged[key] = {
                    "title": item["title"],
                    "url": item["url"],
                    "engines": [engine_id],
                    "best_rank": rank,
                    "snippet": item.get("snippet", ""),
                }
                order.append(key)
            else:
                if engine_id not in merged[key]["engines"]:
                    merged[key]["engines"].append(engine_id)
                merged[key]["best_rank"] = min(merged[key]["best_rank"], rank)
                if not merged[key]["snippet"] and item.get("snippet"):
                    merged[key]["snippet"] = item["snippet"]
    items = [merged[key] for key in order]
    items.sort(key=lambda item: (-len(item["engines"]), item["best_rank"]))
    for rank, item in enumerate(items, 1):
        item["rank"] = rank
    return items


def search_engine(engine_id, query, args):
    meta = ENGINES[engine_id]
    link = build_link(engine_id, query, args.time)
    if not meta.get("script_fetch", True):
        return [], meta.get("agent_note", "该引擎需 Agent 抓取")

    status, page, _ = fetch_page(engine_id, link, args)
    low = page.lower()
    if any(marker in low for marker in ("captcha", "/sorry/", "验证码", "人机校验")) \
            and len(page) < 6000:
        return [], "出现验证码/人机校验，已停止抓取"

    results = extract_results(engine_id, page, args.limit)
    if not results:
        return [], "页面已返回但未解析到结果（结构变化或地区重定向）"
    return results, None


def render_markdown(query, attempted, failures, merged, links):
    lines = ["# Web Search: {}".format(query), ""]
    ok = [engine_id for engine_id, success in attempted if success]
    lines.append("- 成功引擎：{}".format(", ".join(ok) if ok else "无"))
    if failures:
        lines.append("- 失败/跳过：")
        for engine_id, reason in failures:
            lines.append("  - `{}`: {}".format(engine_id, reason))
    if merged:
        lines.append("")
        lines.append("## 结果")
        for item in merged:
            lines.append("{}. [{}]({}) — {}".format(
                item["rank"], item["title"], item["url"], ", ".join(item["engines"])))
    lines.append("")
    lines.append("## 搜索链接")
    for engine_id, link in links.items():
        lines.append("- {}: {}".format(ENGINES[engine_id]["name"], link))
    return "\n".join(lines)


def render_json(query, attempted, failures, merged, links):
    return json.dumps({
        "query": query,
        "mode": "fetch",
        "engines_ok": [engine_id for engine_id, success in attempted if success],
        "engines_failed": [
            {"engine": engine_id, "reason": reason} for engine_id, reason in failures
        ],
        "result_count": len(merged),
        "results": [
            {"rank": item["rank"], "title": item["title"], "url": item["url"],
             "engines": item["engines"], "snippet": item.get("snippet", "")}
            for item in merged
        ],
        "search_links": links,
    }, ensure_ascii=False, indent=2)


def list_engines():
    print("== web_search 支持的 5 个网页搜索引擎 ==")
    for engine_id, meta in ENGINES.items():
        mode = "脚本可抓取" if meta.get("script_fetch", True) else "需Agent抓取"
        access = "大陆直连" if meta["access"] == "direct" else "需国际网络/代理"
        print("  {:12s} [{}|{}] {}：{}".format(
            engine_id, access, mode, meta["name"], meta["best"]))
    print("\n默认引擎组合：" + DEFAULT_ENGINES)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="web_search",
        description="Bing 中国/国际 + DuckDuckGo 抓取；Google/Google 香港输出链接与 Agent 抓取提示。")
    parser.add_argument("query", nargs="?", help="搜索关键词，支持 site:/filetype: 等操作符")
    parser.add_argument("-e", "--engines", default=DEFAULT_ENGINES,
                        help="引擎 id 逗号分隔，默认 " + DEFAULT_ENGINES)
    parser.add_argument("--limit", type=int, default=10, help="每个引擎最多提取条数，默认 10")
    parser.add_argument("--timeout", type=float, default=12.0, help="单请求超时秒数，默认 12")
    parser.add_argument("--retries", type=int, default=2, help="网络错误重试次数，默认 2")
    parser.add_argument("--delay", type=float, default=1.0, help="引擎间隔秒数，默认 1.0")
    parser.add_argument("--time", choices=["h", "d", "w", "m", "y"],
                        help="时间范围（DuckDuckGo 的 df 参数）")
    parser.add_argument("--proxy", help="代理地址，如 http://127.0.0.1:7890")
    parser.add_argument("--no-proxy", action="store_true", help="忽略环境变量代理，强制直连")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--list-engines", action="store_true", help="列出引擎后退出")
    args = parser.parse_args(argv)

    if args.list_engines:
        list_engines()
        return 0

    if not args.query or not args.query.strip():
        parser.error("查询词为空，请提供有效关键词")
    if args.limit < 1:
        parser.error("--limit 必须为正整数")
    if args.timeout <= 0:
        parser.error("--timeout 必须大于 0")
    if args.retries < 0:
        parser.error("--retries 不能为负数")
    if args.delay < 0:
        parser.error("--delay 不能为负数")
    if args.proxy and args.no_proxy:
        parser.error("--proxy 与 --no-proxy 不能同时使用")

    engine_ids = [item.strip() for item in args.engines.split(",") if item.strip()]
    unknown = [item for item in engine_ids if item not in ENGINES]
    if unknown:
        sys.exit("未知引擎: {}；用 --list-engines 查看支持列表".format(", ".join(unknown)))

    apply_proxy(args)

    links = {engine_id: build_link(engine_id, args.query, args.time)
             for engine_id in engine_ids}
    attempted, failures, per_engine = [], [], []
    for index, engine_id in enumerate(engine_ids):
        try:
            results, error = search_engine(engine_id, args.query, args)
        except urllib.error.HTTPError as exc:
            results, error = [], "HTTP {}".format(exc.code)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            results, error = [], "网络不可达/超时（{}；已重试 {} 次）".format(
                type(exc).__name__, args.retries)
        if error:
            failures.append((engine_id, error))
            attempted.append((engine_id, False))
        else:
            attempted.append((engine_id, True))
            per_engine.append((engine_id, results))
        if index < len(engine_ids) - 1:
            time.sleep(max(args.delay, 0.5))

    merged = merge_results(per_engine)
    if args.json:
        output = render_json(args.query, attempted, failures, merged, links)
    else:
        output = render_markdown(args.query, attempted, failures, merged, links)
    print(output)
    return 0 if merged else 1


if __name__ == "__main__":
    sys.exit(main())
