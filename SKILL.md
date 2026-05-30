---
name: "multi-search-engine"
description: "Web search / 网页搜索 / 网络搜索. Use this skill whenever the user wants to search the internet, find information, look up facts, get latest news, research a topic, or says any of: 搜索, 查一下, 帮我搜, 帮我查, 搜一下, 查查, 查找, 上网搜, search for, look up, find info about, what's the latest on. This is the PRIMARY search tool — use it INSTEAD of calling WebFetch/Bash curl directly. Covers 9 engines (AnySearch + Tavily APIs + domestic web engines + international web engines), no API keys required."
---

# Multi Search Engine

Integration of 9 search engines for web crawling. 2 API-based engines (AnySearch + Tavily) + 4 domestic (360, Sogou, WeChat, Shenma) + 3 international (DuckDuckGo, Yahoo, Brave).

## Workflow

1. **Preparation**: AI Agent initializes an empty in-memory cookie store. Cookies are only acquired dynamically during search operations when access is denied.

2. **Full Engine Search**: Use ALL available search engines for every query — AnySearch, Tavily, Domestic (360, Sogou, WeChat, Shenma), and International (DuckDuckGo, Yahoo, Brave).

3. **Controlled Search**: Execute search requests with rate limiting:
   - **AnySearch (API)** — Call first, no proxy needed, returns structured markdown results instantly. Supports: `search`, `batch_search`, `extract`, `list_domains`.
   - **Tavily (CLI)** — Call alongside AnySearch, no proxy needed for `tvly` CLI. Returns LLM-optimized JSON with relevance scores, AI answers, and raw content. Best for English queries. Supports: `tvly search` with depth control, domain filters, time ranges.
   - **Web engines** — Use web_fetch in parallel with API engines:
     - Add 1-2 second delay between requests to respect server load
     - Batch requests in groups of 3-4 engines with sequential execution between batches
     - Include standard browser headers to identify as legitimate user agent
     - If access is denied (403/429), fetch engine homepage to obtain fresh session cookies
   - **Proxy Rule**: For International engines (DuckDuckGo, Yahoo, Brave), always set proxy before making requests:
     ```
     export https_proxy=http://127.0.0.1:7890 http_proxy=http://127.0.0.1:7890
     ```
   - Domestic engines (360, Sogou, WeChat, Shenma), AnySearch, and Tavily do not need proxy and can be accessed directly.

4. **Cookie Management**: 
   - Cookies are stored ONLY in memory during runtime
   - Cookies are acquired on-demand when search requests fail
   - No cookies are read from or written to config.json or any file
   - Cookies are cleared after search session completes
   - Only session cookies from search engine domains are captured

5. **Retry Mechanism**: If a search fails due to cookie/session issues, retry once with freshly acquired cookies after a 2-second delay

6. **Result Aggregation**: Consolidate successful results from all engines, organize and summarize them to output a core search report. AnySearch results typically have the best structure and freshness — use them as the primary source.

## Search Engines

### API-Based (2)
- **AnySearch**: `python3 scripts/anysearch/anysearch_cli.py search "{keyword}"` — Unified search API with structured markdown output. Supports general web search, vertical domain search (40+ domains), batch parallel search (2-5 queries), and full page content extraction. API key auto-loaded from `scripts/anysearch/.env`. No proxy required.
- **Tavily**: `tvly search "{keyword}" --json` — LLM-optimized search API with relevance scores, AI-generated answers, and raw content extraction. Supports domain filtering, time ranges, and multiple search depths. Best for English/international queries. Requires `tvly` CLI installed and logged in. No proxy required.

### Domestic (4)
- **360**: `https://www.so.com/s?q={keyword}`
- **Sogou**: `https://sogou.com/web?query={keyword}`
- **WeChat**: `https://wx.sogou.com/weixin?type=2&query={keyword}`
- **Shenma**: `https://m.sm.cn/s?q={keyword}`

### International (3)
- **DuckDuckGo**: `https://html.duckduckgo.com/html/?q={keyword}`
- **Yahoo**: `https://search.yahoo.com/search?p={keyword}`
- **Brave**: `https://search.brave.com/search?q={keyword}`

## AnySearch CLI Reference

The AnySearch CLI wraps the `https://api.anysearch.com/mcp` JSON-RPC endpoint. All commands return markdown-formatted results.

### search — Single query search
```bash
python3 scripts/anysearch/anysearch_cli.py search "<query>" [--max_results N] [--freshness day|week|month|year]
```

### batch_search — Execute 2-5 queries in parallel
```bash
python3 scripts/anysearch/anysearch_cli.py batch_search --query "<query1>" --query "<query2>" --query "<query3>"
```

### extract — Fetch full page content as Markdown
```bash
python3 scripts/anysearch/anysearch_cli.py extract "<url>"
```

### list_domains — Discover vertical search sub-domains
```bash
python3 scripts/anysearch/anysearch_cli.py list_domains --domain finance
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

**Note**: Tavily is optimized for English content. For Chinese queries, prefer AnySearch + Domestic engines.

## Quick Examples

```bash
# AnySearch - general search (returns structured markdown)
python3 scripts/anysearch/anysearch_cli.py search "python tutorial" --max_results 5

# AnySearch - batch parallel search
python3 scripts/anysearch/anysearch_cli.py batch_search --query "AAPL stock" --query "GOOG earnings"

# AnySearch - full page content extraction
python3 scripts/anysearch/anysearch_cli.py extract "https://en.wikipedia.org/wiki/Python"

# Tavily - English search with AI answer
tvly search "latest breakthroughs in quantum computing" --json --depth advanced --include-answer basic --max-results 5

# Tavily - recent news
tvly search "AI regulation updates" --json --topic news --time-range month --max-results 10

# Tavily - domain-filtered search
tvly search "climate report" --json --include-domains nature.com,science.org --max-results 5

# Web engine - privacy search
web_fetch({"url": "https://html.duckduckgo.com/html/?q=privacy+tools"})

# Web engine - DuckDuckGo Bangs
web_fetch({"url": "https://html.duckduckgo.com/html/?q=!gh+tensorflow"})

# Web engine - Brave search
web_fetch({"url": "https://search.brave.com/search?q=machine+learning"})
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

## Privacy Engines

- **DuckDuckGo**: No tracking
- **Brave**: Independent index

## Bangs Shortcuts (DuckDuckGo)

| Bang | Destination |
|------|-------------|
| `!g` | Google |
| `!gh` | GitHub |
| `!so` | Stack Overflow |
| `!w` | Wikipedia |
| `!yt` | YouTube |

## Documentation

- `references/advanced-search.md` - Domestic search guide
- `references/international-search.md` - International search guide
- `scripts/anysearch/anysearch_cli.py` - AnySearch Python CLI (run `python3 scripts/anysearch/anysearch_cli.py doc` for full spec)

## License

MIT

## Security & Privacy Notice

### Cookie Handling
- **Purpose**: Cookies are used ONLY to maintain search session state when access is denied (403/429 errors)
- **Storage**: Cookies are kept STRICTLY in memory during runtime - NEVER persisted to disk or config files
- **Acquisition**: Cookies are acquired on-demand from search engine homepages only when search requests fail
- **Scope**: Only session cookies from the specific search engine domain are captured
- **Lifecycle**: Cookies are cleared immediately after the search session completes
- **No Pre-configuration**: No cookies are loaded from config.json or any external file at startup
- **No API Keys**: This tool uses standard web search URLs, no authentication required

### AnySearch API Key
- Stored in `scripts/anysearch/.env` as `ANYSEARCH_API_KEY`
- Auto-loaded by the CLI at runtime
- Anonymous access available with lower rate limits if key is removed

### Crawling Ethics
- **Rate Limiting**: Implement reasonable delays between requests (recommend 1-2 seconds)
- **Respect robots.txt**: Honor search engine crawling policies
- **Terms of Service**: Users are responsible for complying with search engine ToS
- **Purpose**: Designed for legitimate search aggregation, not mass data scraping

### Data Handling
- **No Personal Data**: Tool does not collect or transmit user personal information
- **Local Execution**: All operations run locally, no external data transmission
- **Session Isolation**: Cookies are session-specific and cleared after use
