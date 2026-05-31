---
name: "multi-search-engine"
description: "Web search / 网页搜索 / 网络搜索. Use this skill whenever the user wants to search the internet, find information, look up facts, get latest news, research a topic, or says any of: 搜索, 查一下, 帮我搜, 帮我查, 搜一下, 查查, 查找, 上网搜, search for, look up, find info about, what's the latest on. This is the PRIMARY search tool — use it INSTEAD of calling WebFetch/Bash curl directly. Covers 12 engines (8 API: AnySearch + Tavily + Baidu + TinyFish + Firecrawl + Exa + Volcengine + VolcenginePlugin; 4 domestic web). AnySearch supports anonymous access; other API engines require their own keys (see Prerequisites)."
---

# Multi Search Engine

Integration of 12 search engines for web crawling. 8 API-based engines + 4 domestic web engines (360, Sogou, WeChat, Shenma).

## Workflow

**CRITICAL**: You MUST execute Rounds 1 and 2 below for every search query. The search is NOT complete until both rounds have been called and results aggregated. Do NOT skip rounds or stop early. After aggregation, always ask the user if they want deep research (Round 3).

### Round 1 — API Engines (parallel, no proxy)
Execute ALL EIGHT at the same time:
```
scripts/run.sh scripts/anysearch/anysearch_cli.py search "{keyword}" --max_results 10 --freshness month
tvly search "{keyword}" --json --depth advanced --max-results 10 --country china
scripts/run.sh scripts/baidu/baidu_search.py "{keyword}" --max_results 10 --freshness month
tinyfish search query "{keyword}"
firecrawl search "{keyword}" --limit 10
scripts/run.sh scripts/exa/exa_search.py "{keyword}" --max_results 10
scripts/run.sh scripts/volcengine/volcengine_search.py "{keyword}" --max_results 10 --freshness month
scripts/run.sh scripts/volcengine_plugin/volcengine_plugin_search.py "{keyword}" --max_keyword 3 --limit 10 --max_tool_calls 2
```

### Round 2 — Domestic Web Engines (parallel, no proxy)
Use Claude Code built-in tool `web_fetch` for ALL 4 engines simultaneously:
```
web_fetch("https://www.so.com/s?q={keyword}")           ← 360
web_fetch("https://sogou.com/web?query={keyword}")       ← Sogou
web_fetch("https://wx.sogou.com/weixin?type=2&query={keyword}")  ← WeChat
web_fetch("https://m.sm.cn/s?q={keyword}")               ← Shenma
```
Note: `web_fetch` is a Claude Code built-in tool, not a shell command. If using other AI coding assistants (Cursor, Windsurf, etc.), use `curl` as a fallback: `curl -s "https://www.so.com/s?q={keyword}"`.

### After All Rounds
- Any engine returning 403/429 → retry once after fetching homepage for fresh cookies
- Any engine returning empty/unrelated results → mark as failed, do NOT retry
- **Result Aggregation**: Wait until ALL rounds complete, then consolidate successful results from all engines into a single structured search report.

### Ask Before Deep Research
After presenting the search report, you MUST ask the user:

> 搜索完成，共找到 N 条相关结果。是否需要我深入阅读这些网页的完整内容，做一次深度调研？

- User says yes / 需要 / 好的 / 继续 → proceed to **Round 3**
- User says no / 不用 / 够了 → search is complete, stop here
- User says something ambiguous → default to asking for clarification

### Round 3 — Deep Research (user-triggered)
**Purpose**: Read the actual full content of each search result webpage, not just the snippet.

#### Step 1: Consolidate URLs
- Collect ALL URLs from Round 1 and Round 2 results
- Deduplicate by domain+path (keep the version with the richest snippet)
- Rank by **citation count**: how many different engines returned the same URL (higher = more authoritative)
- Take the **top 10** URLs. If fewer than 10 unique URLs exist, take all of them

#### Step 2: Extract Full Content
Execute ALL selected URLs in parallel using these tools (try in order of preference):

**Primary — AnySearch extract** (cleanest Markdown output):
```
scripts/run.sh scripts/anysearch/anysearch_cli.py extract "<url>"
```

**Fallback — Firecrawl scrape** (if AnySearch fails or returns empty):
```
firecrawl scrape "<url>" --only-main-content
```

**Fallback — TinyFish fetch** (if both above fail):
```
tinyfish fetch content get --format markdown "<url>"
```

#### Step 3: Synthesize Deep Report
After all extractions complete, produce a structured deep research report:

1. **Summary** (3-5 sentences): The overall picture from all sources combined
2. **Key Findings** (bullet list): Specific facts, data points, and insights extracted from the full articles
3. **Per-Source Breakdown**: For each successfully extracted URL:
   - Source name and URL
   - Key points from this specific article (2-4 bullets)
   - Any unique information not found in other sources
4. **Conflicts & Contradictions** (if any): Where sources disagree, and which seems more reliable
5. **Sources Table**: All URLs with their extraction status (success/failed) and domain

## Search Engines

### API-Based (8)
- **AnySearch**: `scripts/run.sh scripts/anysearch/anysearch_cli.py search "{keyword}"` — Unified search API with structured markdown output. Supports general web search, vertical domain search (40+ domains), batch parallel search (2-5 queries), and full page content extraction. API key auto-loaded from `scripts/anysearch/.env`. No proxy required.
- **Tavily**: `tvly search "{keyword}" --json` — LLM-optimized search API with relevance scores, AI-generated answers, and raw content extraction. Supports domain filtering, time ranges, and multiple search depths. Best for English/international queries. Requires `tvly` CLI installed and logged in. No proxy required.
- **Baidu**: `scripts/run.sh scripts/baidu/baidu_search.py "{keyword}"` — Baidu's official search API (qianfan.baidubce.com). Returns structured web results with titles, URLs, snippets, and dates. Supports time filters (`week/month/semiyear/year`), site-specific search, and domain blocking. Best for Chinese queries. 1500 free calls/month. API key auto-loaded from `scripts/baidu/.env`. No proxy required.
- **TinyFish**: `tinyfish search query "{keyword}"` — Global web search CLI with ranked results (title, URL, snippet, site_name). Supports geo-targeted results (`--location`), language hints (`--language`), and full page content extraction (`tinyfish fetch content get`). No proxy required. Requires `npm install -g @tiny-fish/cli && tinyfish auth login`.
- **Firecrawl**: `firecrawl search "{keyword}"` — Clean markdown-formatted search results with title, URL, and snippet. Supports `--limit` (max 100), `--sources web,news,images`, `--tbs qdr:h/d/w/m/y` time filters, `--location` geo-targeting, and `--scrape` to scrape result pages. Also capable of `scrape`, `crawl`, `map`, `agent` for additional web data extraction. Requires `npm install -g firecrawl-cli && firecrawl login --api-key <key>`. No proxy required.
- **Exa**: `scripts/run.sh scripts/exa/exa_search.py "{keyword}"` — Neural search API with semantic understanding. Returns ranked results with highlights (key excerpts relevant to query), full text, and LLM summaries. Supports `--category` (company/people/news/research paper), `--include_domains`, `--start_date`/`--end_date`, and `--text` for full page content. API key auto-loaded from `scripts/exa/.env`. No proxy required.
- **Volcengine**: `scripts/run.sh scripts/volcengine/volcengine_search.py "{keyword}"` — 火山引擎联网搜索 API (bytedance). Returns Chinese-optimized search results with Title, URL, Snippet, Summary (500-char LLM-processed excerpt), and full Content in markdown. Supports `--freshness` (day/week/month/year), `--sites` site filtering, `--block_hosts` domain blocking. Free 500 calls/month. API key auto-loaded from `scripts/volcengine/.env`. No proxy required.
- **Volcengine Plugin**: `scripts/run.sh scripts/volcengine_plugin/volcengine_plugin_search.py "{keyword}"` — 火山引擎联网内容插件 (via 豆包 Responses API). Model-powered search: the model auto-decides what to search, splits queries into multiple keywords, and returns synthesized answers with URLs. Supports `--max_keyword` (1-50) and `--limit` (1-20). Requires `pip3 install openai`. API key auto-loaded from `scripts/volcengine_plugin/.env` as ARK_API_KEY. No proxy required.

### Domestic (4)
- **360**: `https://www.so.com/s?q={keyword}`
- **Sogou**: `https://sogou.com/web?query={keyword}`
- **WeChat**: `https://wx.sogou.com/weixin?type=2&query={keyword}`
- **Shenma**: `https://m.sm.cn/s?q={keyword}`

## AnySearch CLI Reference

The AnySearch CLI wraps the `https://api.anysearch.com/mcp` JSON-RPC endpoint. All commands return markdown-formatted results.

### search — Single query search
```bash
scripts/run.sh scripts/anysearch/anysearch_cli.py search "<query>" [--max_results N] [--freshness day|week|month|year]
```

### batch_search — Execute 2-5 queries in parallel
```bash
scripts/run.sh scripts/anysearch/anysearch_cli.py batch_search --query "<query1>" --query "<query2>" --query "<query3>"
```

### extract — Fetch full page content as Markdown
```bash
scripts/run.sh scripts/anysearch/anysearch_cli.py extract "<url>"
```

### list_domains — Discover vertical search sub-domains
```bash
scripts/run.sh scripts/anysearch/anysearch_cli.py list_domains --domain finance
# Available domains: code, travel, home, ecommerce, gaming, film, music, finance, academic, legal, business, ip, health, geo, environment, energy
```

### When to use AnySearch features

| Need | Command |
|------|---------|
| Quick fact lookup | `search` |
| Multiple parallel searches | `batch_search` |
| Read full article behind a URL | `extract` |
| Stock/crypto/structured data | `list_domains` → `search --domain finance --sub_domain ...` |

## Tavily CLI Reference

The `tvly` CLI returns LLM-optimized JSON with content snippets, relevance scores, and optional AI answers.

### search — Web search with depth control
```bash
tvly search "<query>" --json --depth basic --max-results 10
```

### search — Recent news with time filter
```bash
tvly search "<query>" --json --time-range week --topic news --max-results 10
```

### search — Advanced with AI answer and raw content
```bash
tvly search "<query>" --json --depth advanced --max-results 5 --include-answer advanced --include-raw-content markdown
```

### search — Domain-filtered
```bash
tvly search "<query>" --json --include-domains reuters.com,bbc.com --max-results 10
```

### Key options

| Option | Values | Description |
|--------|--------|-------------|
| `--depth` | `ultra-fast`, `fast`, `basic`, `advanced` | Higher = more thorough |
| `--max-results` | 0-20 (default 5) | Number of results |
| `--topic` | `general`, `news`, `finance` | Content category |
| `--time-range` | `day`, `week`, `month`, `year` | Time filter |
| `--include-answer` | `basic`, `advanced` | AI-generated summary |
| `--include-raw-content` | `markdown`, `text` | Full page content |
| `--include-domains` | comma-separated | Limit to domains |
| `--exclude-domains` | comma-separated | Exclude domains |

### When to use Tavily

| Scenario | Command |
|----------|---------|
| English queries | `tvly search "..." --json --depth advanced` |
| Need AI answer summary | `--include-answer advanced` |
| Need full page text | `--include-raw-content markdown` |
| News/time-sensitive | `--topic news --time-range week` |
| Filter to trusted sources | `--include-domains ...` |

**Note**: Tavily can handle Chinese queries when `--country china` is set. Without this parameter results will be English-only. Always use `--country china` for Chinese queries. Do NOT use `--topic news` for Chinese queries — it forces English news sources and returns irrelevant results.

## Baidu CLI Reference

The Baidu CLI wraps the `https://qianfan.baidubce.com/v2/ai_search/web_search` endpoint.

### search — Single query search
```bash
scripts/run.sh scripts/baidu/baidu_search.py "<query>" [--max_results N] [--freshness week|month|semiyear|year]
```

### search — Site-specific
```bash
scripts/run.sh scripts/baidu/baidu_search.py "<query>" --site tieba.baidu.com --site baike.baidu.com --max_results 10
```

### search — Block unwanted sites
```bash
scripts/run.sh scripts/baidu/baidu_search.py "<query>" --block_sites zhihu.com --max_results 10
```

### Key options

| Option | Values | Description |
|--------|--------|-------------|
| `--max_results, -m` | 1-50 (default 10) | Number of results |
| `--freshness, -f` | `week`, `month`, `semiyear`, `year` | Time filter |
| `--site` | domain (repeatable) | Limit to specific site |
| `--block_sites` | domain (repeatable) | Exclude specific site |
| `--edition` | `standard` (default), `lite` | Search edition |

### Rate Limits
- **Free tier**: 1500 calls/month
- **Query length**: max 72 characters (~36 Chinese characters)

## TinyFish CLI Reference

Global CLI (`npm install -g @tiny-fish/cli`). Returns JSON with `total_results` and `results[]` (position, site_name, title, url, snippet).

### search query — Web search
```bash
tinyfish search query "<query>"
```

### search query — Geo-targeted
```bash
tinyfish search query "<query>" --location "China" --language "zh"
```

### fetch content get — Extract full page content from URLs (up to 10)
```bash
tinyfish fetch content get --format markdown "<url>"
```

### Key options

| Option | Values | Description |
|--------|--------|-------------|
| `--location` | country/city name | Geo-targeted search results |
| `--language` | `en`, `zh`, etc. | Language hint |
| `fetch --format` | `markdown`, `html`, `json` | Content output format |
| `fetch --links` | — | Include extracted page links |

## Firecrawl CLI Reference

Global CLI (`npm install -g firecrawl-cli`). Returns clean markdown with title, URL, and snippet per result.

### search — Web search
```bash
firecrawl search "<query>" --limit 10
```

### search — Time-filtered
```bash
firecrawl search "<query>" --limit 10 --tbs qdr:w   # past week
firecrawl search "<query>" --limit 10 --tbs qdr:m   # past month
```

### search — News/images only
```bash
firecrawl search "<query>" --sources news --limit 10
```

### search — Scrape results for full content
```bash
firecrawl search "<query>" --limit 5 --scrape --scrape-formats markdown
```

### scrape — Extract full page content from a URL
```bash
firecrawl scrape "<url>" --only-main-content
```

### crawl — Crawl entire site
```bash
firecrawl crawl "<url>" --limit 50 --max-depth 2 --wait
```

### Key search options

| Option | Values | Description |
|--------|--------|-------------|
| `--limit` | 1–100 (default 5) | Number of results |
| `--sources` | `web`, `news`, `images` | Source types |
| `--tbs` | `qdr:h`, `qdr:d`, `qdr:w`, `qdr:m`, `qdr:y` | Time filter |
| `--location` | e.g. `"Beijing,China"` | Geo-targeted results |
| `--scrape` | — | Also scrape result pages |
| `--scrape-formats` | `markdown`, `html` | Format for scraped content |

## Exa CLI Reference

Uses `exa-py` SDK (`pip3 install exa-py`). Returns markdown with highlights (key excerpts), cost info, and optional full text.

### search — Web search with highlights
```bash
scripts/run.sh scripts/exa/exa_search.py "<query>" --max_results 10
```

### search — News category with date filter
```bash
scripts/run.sh scripts/exa/exa_search.py "<query>" --category news --start_date 2026-01-01 --max_results 10
```

### search — Full text for deep research
```bash
scripts/run.sh scripts/exa/exa_search.py "<query>" --text --max_results 5
```

### search — Domain-filtered
```bash
scripts/run.sh scripts/exa/exa_search.py "<query>" --include_domains reuters.com --include_domains bbc.com --max_results 10
```

### Key options

| Option | Values | Description |
|--------|--------|-------------|
| `--max_results, -m` | 1–100 (default 10) | Number of results |
| `--category, -c` | `company`, `people`, `news`, `research paper`, `personal site`, `financial report` | Content type filter |
| `--include_domains` | domain (repeatable) | Only these domains |
| `--exclude_domains` | domain (repeatable) | Exclude these domains |
| `--start_date` | YYYY-MM-DD | Results published after this date |
| `--end_date` | YYYY-MM-DD | Results published before this date |
| `--text` | flag | Include full page text (default: highlights only) |

## Volcengine CLI Reference

火山引擎联网搜索 API (`open.feedcoopapi.com`). Returns JSON with Result.WebResults[] (Title, Url, SiteName, Snippet, Summary, Content in markdown).

### search — Web search
```bash
scripts/run.sh scripts/volcengine/volcengine_search.py "<query>" --max_results 10 --freshness month
```

### search — Site-filtered
```bash
scripts/run.sh scripts/volcengine/volcengine_search.py "<query>" --sites "sina.com.cn|qq.com" --max_results 10
```

### search — Block unwanted sites
```bash
scripts/run.sh scripts/volcengine/volcengine_search.py "<query>" --block_hosts "zhihu.com" --max_results 10
```

### Key options

| Option | Values | Description |
|--------|--------|-------------|
| `--max_results, -m` | 1–50 (default 10) | Number of results |
| `--freshness, -f` | `day`, `week`, `month`, `year` | Time filter |
| `--time_range` | `YYYY-MM-DD..YYYY-MM-DD` | Custom date range |
| `--sites` | pipe-separated domains | Limit to specific sites |
| `--block_hosts` | pipe-separated domains | Exclude specific sites |
| `--no_content` | flag | Skip full content (faster) |

### Rate Limits
- **Free tier**: 500 calls/month per account
- **QPS**: 5 (default)

## Volcengine Plugin CLI Reference

豆包 Responses API (`ark.cn-beijing.volces.com/api/v3/responses`). Model auto-decides search keywords and returns synthesized answer.

### search — Model-powered web search
```bash
scripts/run.sh scripts/volcengine_plugin/volcengine_plugin_search.py "<query>" --max_keyword 3 --limit 10 --max_tool_calls 2
```

### Key options

| Option | Values | Description |
|--------|--------|-------------|
| `--max_keyword` | 1–50 (default 3) | Max search keywords per round |
| `--limit` | 1–20 (default 10) | Max results per search |
| `--max_tool_calls` | 1–10 (default 2) | Max search rounds |

**Note**: This engine is different from the standalone Volcengine search API — it uses the 豆包 model (doubao-seed) to auto-split queries, decide search strategy, and synthesize answers with citations. Latency is higher (~5-15s) but output is more comprehensive.

## Quick Examples

```bash
# Baidu - Chinese web search (official API)
scripts/run.sh scripts/baidu/baidu_search.py "Python教程" --max_results 5

# Baidu - time-filtered news
scripts/run.sh scripts/baidu/baidu_search.py "人工智能最新进展" --freshness week --max_results 10

# TinyFish - web search (returns JSON)
tinyfish search query "latest AI breakthroughs"

# TinyFish - geo-targeted Chinese search
tinyfish search query "人工智能" --location "China" --language "zh"

# TinyFish - full page content extraction
tinyfish fetch content get --format markdown "https://example.com/article"

# Firecrawl - web search (returns clean markdown)
firecrawl search "machine learning tutorials" --limit 10

# Firecrawl - time-filtered news
firecrawl search "AI regulation" --limit 10 --tbs qdr:w --sources news

# Firecrawl - scrape a page for full content
firecrawl scrape "https://example.com/article" --only-main-content

# Firecrawl - search and scrape results
firecrawl search "python async" --limit 3 --scrape --scrape-formats markdown

# Exa - semantic search with highlights
scripts/run.sh scripts/exa/exa_search.py "latest AI breakthroughs" --max_results 5

# Exa - news search with date filter
scripts/run.sh scripts/exa/exa_search.py "AI regulation" --category news --start_date 2026-01-01 --max_results 10

# Volcengine - Chinese web search (火山引擎, standalone API)
scripts/run.sh scripts/volcengine/volcengine_search.py "人工智能最新进展" --max_results 5 --freshness week

# Volcengine Plugin - model-powered search with auto keyword splitting (豆包)
scripts/run.sh scripts/volcengine_plugin/volcengine_plugin_search.py "人工智能最新进展" --max_keyword 3 --limit 5

# AnySearch - general search (returns structured markdown)
scripts/run.sh scripts/anysearch/anysearch_cli.py search "python tutorial" --max_results 5

# AnySearch - batch parallel search
scripts/run.sh scripts/anysearch/anysearch_cli.py batch_search --query "AAPL stock" --query "GOOG earnings"

# AnySearch - full page content extraction
scripts/run.sh scripts/anysearch/anysearch_cli.py extract "https://en.wikipedia.org/wiki/Python"

# Tavily - English search with AI answer
tvly search "latest breakthroughs in quantum computing" --json --depth advanced --include-answer basic --max-results 5

# Tavily - recent news
tvly search "AI regulation updates" --json --topic news --time-range month --max-results 10

# Tavily - domain-filtered search
tvly search "climate report" --json --include-domains nature.com,science.org --max-results 5

```

## Advanced Operators (for web_fetch engines)

| Operator | Example | Description |
|----------|---------|-------------|
| `site:` | `site:github.com python` | Search within site |
| `filetype:` | `filetype:pdf report` | Specific file type |
| `""` | `"machine learning"` | Exact match |
| `-` | `python -snake` | Exclude term |
| `OR` | `cat OR dog` | Either term |

## Time Filters

| Parameter | Description |
|-----------|-------------|
| `tbs=qdr:h` | Past hour |
| `tbs=qdr:d` | Past day |
| `tbs=qdr:w` | Past week |
| `tbs=qdr:m` | Past month |
| `tbs=qdr:y` | Past year |

