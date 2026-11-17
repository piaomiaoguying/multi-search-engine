---
name: "multi-search-engine"
description: "Web search / 网页搜索 / 网络搜索. Use this skill whenever the user wants to search the internet, find information, look up facts, get latest news, research a topic, or says any of: 搜索, 查一下, 帮我搜, 帮我查, 搜一下, 查查, 查找, 上网搜, search for, look up, find info about, what's the latest on. This is the PRIMARY search tool — use it INSTEAD of calling WebFetch/Bash curl directly. Covers 17 engines (8 API: AnySearch + Tavily + Baidu + TinyFish + Firecrawl + Exa + Volcengine + VolcenginePlugin; 9 web: 360 + Sogou + Weixin + Shenma + Bing CN + Bing International + DuckDuckGo + Google + Google HK). AnySearch supports anonymous access; other API engines require their own keys (see Prerequisites)."
---

# Multi Search Engine

集成 17 个搜索引擎：8 个 API 引擎 + 9 个网页引擎（360、搜狗、微信、神马、必应中国、必应国际入口、DuckDuckGo、Google、Google 香港）。

## Prerequisites

- Python 3.7+ 与 `scripts/run.sh` 使用的虚拟环境（运行 `bash scripts/setup.sh` 初始化，默认 `~/.venvs/multi-search-engine`）。
- API 引擎：AnySearch 支持匿名；Baidu、Exa、Volcengine、VolcenginePlugin 需要在对应 `scripts/*/.env` 配置 Key；Tavily、TinyFish、Firecrawl 需要安装并登录各自的 CLI。
- 网页引擎：`scripts/web/web_search.py` 仅使用标准库，无需额外 pip 安装。
- 网络：360、搜狗、微信、神马、必应中国/国际入口可在国内直连；DuckDuckGo、Google、Google 香港需要可访问国际互联网，用 `--proxy` 或 `https_proxy` 环境变量提供代理。
- Google / Google 香港需要 `cloak-fetch` skill 完成 JavaScript 渲染；`cloak-fetch` 的路径按本机安装位置替换。

## Workflow

> **路径说明**: 所有 Shell 命令均使用 `$SKILL_DIR` 变量定位 skill 安装目录，**执行前必须先设置此变量**：
> ```bash
> SKILL_DIR="$HOME/.cc-switch/skills/multi-search-engine"
> ```
> 如果自定义了安装路径，请将上述命令中的路径替换为实际安装位置。设置后，后续所有命令均可直接复制执行，无需额外 `cd`。

**CRITICAL**: 每次搜索必须完成 Round 1 和 Round 2A，所有引擎并行执行，结果汇总后再展示给用户。Round 2B 在查询需要国际来源且代理可用时执行。完成汇总后，询问用户是否需要 Round 3 深度调研。

### Round 1 — API Engines (parallel, no proxy)

所有 API 引擎均无需代理。执行以下全部 8 个命令：
```
cd "$SKILL_DIR" && ./scripts/run.sh scripts/anysearch/anysearch_cli.py search "{keyword}" --max_results 10 --freshness month
tvly search "{keyword}" --json --depth advanced --max-results 10 --country china
cd "$SKILL_DIR" && ./scripts/run.sh scripts/baidu/baidu_search.py "{keyword}" --max_results 10 --freshness month
tinyfish search query "{keyword}"
firecrawl search "{keyword}" --limit 10
cd "$SKILL_DIR" && ./scripts/run.sh scripts/exa/exa_search.py "{keyword}" --max_results 10
cd "$SKILL_DIR" && ./scripts/run.sh scripts/volcengine/volcengine_search.py "{keyword}" --max_results 10 --freshness month
cd "$SKILL_DIR" && ./scripts/run.sh scripts/volcengine_plugin/volcengine_plugin_search.py "{keyword}" --max_keyword 3 --limit 10 --max_tool_calls 2
```

### Round 2 — Web Engines

#### Round 2A — 国内网页 + Bing（必跑，并行）

先使用 Claude Code 内置 `WebFetch` 工具同时抓取以下 4 个国内引擎；每个都必须执行，不允许跳过或合并：
```
WebFetch("https://www.so.com/s?q={keyword}")                    ← 360
WebFetch("https://sogou.com/web?query={keyword}")               ← 搜狗
WebFetch("https://wx.sogou.com/weixin?type=2&query={keyword}")  ← 微信
WebFetch("https://m.sm.cn/s?q={keyword}")                       ← 神马
```

同时运行 Bing 双入口脚本（大陆直连，不需要代理）：
```bash
cd "$SKILL_DIR" && ./scripts/run.sh scripts/web/web_search.py "{keyword}" -e bing-cn,bing-int --json
```

- `bing-cn`（`ensearch=0`）返回中文/综合结果；
- `bing-int`（`ensearch=1`）返回英文/国际结果；
- 两个入口的结果会按规范化 URL 去重，同一结果标记双来源并排前。

#### Round 2B — 国际网页（按需，需代理）

当查询以英文为主、需要国际来源，或 Round 1/2A 结果不足时执行；代理可用时并行跑：

```bash
cd "$SKILL_DIR" && ./scripts/run.sh scripts/web/web_search.py "{keyword}" -e duckduckgo --proxy http://127.0.0.1:7890 --json
<cloak-fetch-skill-dir>/cloak_fetch.sh "https://www.google.com.hk/search?q={keyword}" --links --proxy http://127.0.0.1:7890
```

- DuckDuckGo 使用 lite 端点（无 JS、结构稳定），脚本已内置网络错误重试。
- Google / Google 香港结果页需要 JavaScript，必须走 `cloak-fetch`；`google.com` 在大陆网络常重定向到 `google.com.hk`，优先使用香港入口。
- 代理地址按本机配置替换，也可通过 `https_proxy` 环境变量提供。

#### WebFetch 降级策略

对每个引擎独立判断结果。若 `WebFetch` 返回实际且相关的搜索结果，则直接采用；出现以下任一情况时，使用 `cloak-fetch` 重试**同一搜索 URL**：

- HTTP `403` / `429`
- 空结果、内容过短或与搜索结果无关
- 仅返回 JavaScript 挑战、验证码、`Access denied`、`Blocked` 等拦截页
- 出现 Cloudflare、DataDome、Akamai、Imperva 等 WAF / Bot Protection 标志
- TLS / HTTP2 等握手错误，或页面无法加载

```bash
# cloak-fetch 会启动具备浏览器指纹与 JavaScript 渲染能力的无头浏览器
<cloak-fetch-skill-dir>/cloak_fetch.sh "<same-search-url>" --links
```

- `cloak-fetch` 成功返回实际结果 → 采用其结果。
- `cloak-fetch` 仍失败 → 标记该引擎失败，继续汇总其他引擎结果。
- 不要因单个引擎失败而阻断其他引擎或整个搜索流程。

> 注：`WebFetch` 是 Claude Code 内置工具，非 shell 命令。其他 AI 编程助手（Cursor、Windsurf 等）可使用其等价网页抓取能力；遇到反爬或 JavaScript 渲染问题时，应优先使用 `cloak-fetch`，不要直接用 `curl` 降级。

### After All Rounds
- 返回 403/429 → 先访问首页获取新 cookie，重试一次
- 网络错误（超时、`SSL: UNEXPECTED_EOF_WHILE_READING`、连接重置）→ 重试 2 次（间隔递增）；仍失败再标记该引擎失败
- 返回空结果或不相关结果 → 标记失败，不重试
- **结果汇总**：等待全部引擎完成，将所有成功结果合并为一份结构化搜索报告

### 深度调研询问

搜索报告呈现后，**必须**询问用户：

> 搜索完成，共找到 N 条相关结果。是否需要我深入阅读这些网页的完整内容，做一次深度调研？

- 用户同意 → 进入 Round 3
- 用户拒绝 → 搜索结束
- 模糊回答 → 追问确认

### Round 3 — Deep Research (user-triggered)

#### Step 1: 整理与规范化 URL
- 收集 Round 1 + Round 2 所有 URL。
- 对搜狗网页、微信搜狗等返回的 `/link?...`、签名跳转 URL，**先解析并验证最终落地 URL**：使用 `cloak-fetch` 打开跳转 URL 并加 `--links`，记录最终页面 URL、标题、来源与正文是否和搜索结果匹配。
- 解析失败、最终页面为空、被拦截或标题/来源明显不匹配的跳转结果，标记为失败，不进入全文提取队列。
- 使用已验证的最终落地 URL 按 domain+path 去重（保留 snippet 最丰富的版本）。
- 按**被引用次数**排序（被越多引擎返回 = 越权威），取 **top 10**，不足 10 则全部保留。

#### Step 2: 提取全文

并行执行所有已验证 URL 的提取，按以下优先级选择工具：

```bash
# 首选 — AnySearch extract（Markdown 输出最干净）
cd "$SKILL_DIR" && ./scripts/run.sh scripts/anysearch/anysearch_cli.py extract "<url>"

# 备选 — Firecrawl scrape（AnySearch 失败时）
firecrawl scrape "<url>" --only-main-content

# 备选 — TinyFish fetch（上述都失败时）
tinyfish fetch content get --format markdown "<url>"
```

- 若三个提取工具均失败，或正文为空、过短、为 WAF / JavaScript 验证页，则使用 `cloak-fetch` 提取原文作为最终降级路径。
- 记录实际使用的提取工具及最终 URL，供报告中的来源状态说明。

#### Step 3: 综合报告

提取完成后，生成结构化深度调研报告：

1. **摘要**（3-5 句）：所有来源的综合图景
2. **关键发现**（要点列表）：具体事实、数据、洞察
3. **各来源详情**：每个成功提取的 URL —— 来源名+URL、关键要点（2-4 条）、独有信息
4. **矛盾与冲突**（如有）：各来源不一致之处及可信度判断
5. **来源汇总表**：所有 URL 及其提取状态（成功/失败）、域名

## CLI Reference

### AnySearch

统一搜索 API，输出结构化 Markdown。API key 自动从 `scripts/anysearch/.env` 加载，支持匿名访问。

```bash
# 单次搜索
cd "$SKILL_DIR" && ./scripts/run.sh scripts/anysearch/anysearch_cli.py search "<query>" [--max_results N] [--freshness day|week|month|year]

# 批量并行搜索（2-5 个 query）
cd "$SKILL_DIR" && ./scripts/run.sh scripts/anysearch/anysearch_cli.py batch_search --query "<query1>" --query "<query2>"

# 提取网页全文
cd "$SKILL_DIR" && ./scripts/run.sh scripts/anysearch/anysearch_cli.py extract "<url>"

# 查看垂直搜索子域名
cd "$SKILL_DIR" && ./scripts/run.sh scripts/anysearch/anysearch_cli.py list_domains --domain finance
# 可用域名: code, travel, home, ecommerce, gaming, film, music, finance, academic, legal, business, ip, health, geo, environment, energy
```

### Tavily

LLM 优化的搜索 API，返回相关性评分和 AI 摘要。需 `tvly` CLI 已安装并登录。

**中文查询必须加 `--country china`**，否则只返回英文结果。**中文查询不要用 `--topic news`** —— 它会强制使用英文新闻源，返回不相关结果。

```bash
tvly search "<query>" --json --depth advanced --max-results 10 --country china
```

| Option | Values | Description |
|--------|--------|-------------|
| `--depth` | `ultra-fast`, `fast`, `basic`, `advanced` | 搜索深度 |
| `--max-results` | 0-20 (default 5) | 结果数量 |
| `--topic` | `general`, `news`, `finance` | 内容分类 |
| `--time-range` | `day`, `week`, `month`, `year` | 时间过滤 |
| `--country` | `china`, `us`, etc. | 地区（中文必加） |
| `--include-answer` | `basic`, `advanced` | AI 摘要 |
| `--include-raw-content` | `markdown`, `text` | 全文内容 |
| `--include-domains` | 逗号分隔 | 限定域名 |
| `--exclude-domains` | 逗号分隔 | 排除域名 |

### Baidu

百度官方搜索 API，中文查询最佳选择。1500 次/月免费。API key 自动从 `scripts/baidu/.env` 加载。

```bash
cd "$SKILL_DIR" && ./scripts/run.sh scripts/baidu/baidu_search.py "<query>" [--max_results N] [--freshness week|month|semiyear|year]

# 限定站点
cd "$SKILL_DIR" && ./scripts/run.sh scripts/baidu/baidu_search.py "<query>" --site tieba.baidu.com --site baike.baidu.com

# 排除站点
cd "$SKILL_DIR" && ./scripts/run.sh scripts/baidu/baidu_search.py "<query>" --block_sites zhihu.com
```

| Option | Values | Description |
|--------|--------|-------------|
| `--max_results, -m` | 1-50 (default 10) | 结果数量 |
| `--freshness, -f` | `week`, `month`, `semiyear`, `year` | 时间过滤 |
| `--site` | domain (可重复) | 限定站点 |
| `--block_sites` | domain (可重复) | 排除站点 |
| `--edition` | `standard`(默认), `lite` | 搜索版型 |

**限制**: 查询最长 72 字符（约 36 个中文字）

### TinyFish

全局搜索 CLI（`npm install -g @tiny-fish/cli && tinyfish auth login`），支持地理定向。

```bash
# 基础搜索
tinyfish search query "<query>"

# 地理定向
tinyfish search query "<query>" --location "China" --language "zh"

# 提取网页全文（最多 10 个 URL）
tinyfish fetch content get --format markdown "<url>"
```

| Option | Values | Description |
|--------|--------|-------------|
| `--location` | 国家/城市名 | 地理定向 |
| `--language` | `en`, `zh`, etc. | 语言提示 |
| `fetch --format` | `markdown`, `html`, `json` | 输出格式 |
| `fetch --links` | flag | 包含页面链接 |

### Firecrawl

搜索结果返回干净 Markdown（`npm install -g firecrawl-cli && firecrawl login --api-key <key>`）。

```bash
# 搜索
firecrawl search "<query>" --limit 10

# 搜索 + 抓取结果页全文
firecrawl search "<query>" --limit 5 --scrape --scrape-formats markdown

# 提取单个 URL 全文
firecrawl scrape "<url>" --only-main-content

# 爬取整个站点
firecrawl crawl "<url>" --limit 50 --max-depth 2 --wait
```

| Option | Values | Description |
|--------|--------|-------------|
| `--limit` | 1–100 (default 5) | 结果数量 |
| `--sources` | `web`, `news`, `images` | 来源类型 |
| `--tbs` | `qdr:h` 1h, `qdr:d` 1d, `qdr:w` 1w, `qdr:m` 1m, `qdr:y` 1y | 时间过滤 |
| `--location` | e.g. `"Beijing,China"` | 地理定向 |
| `--scrape` | flag | 同时抓取结果页 |
| `--scrape-formats` | `markdown`, `html` | 抓取输出格式 |

### Exa

语义搜索 API，支持高亮摘要和全文提取（`pip3 install exa-py`）。API key 自动从 `scripts/exa/.env` 加载。

```bash
# 基础语义搜索（返回高亮摘要）
cd "$SKILL_DIR" && ./scripts/run.sh scripts/exa/exa_search.py "<query>" --max_results 10

# 新闻分类 + 日期过滤
cd "$SKILL_DIR" && ./scripts/run.sh scripts/exa/exa_search.py "<query>" --category news --start_date 2026-01-01

# 全文提取
cd "$SKILL_DIR" && ./scripts/run.sh scripts/exa/exa_search.py "<query>" --text --max_results 5

# 限定域名
cd "$SKILL_DIR" && ./scripts/run.sh scripts/exa/exa_search.py "<query>" --include_domains reuters.com --include_domains bbc.com
```

| Option | Values | Description |
|--------|--------|-------------|
| `--max_results, -m` | 1–100 (default 10) | 结果数量 |
| `--category, -c` | `company`, `people`, `news`, `research paper`, `personal site`, `financial report` | 内容类型 |
| `--include_domains` | domain (可重复) | 限定域名 |
| `--exclude_domains` | domain (可重复) | 排除域名 |
| `--start_date` | YYYY-MM-DD | 起始日期 |
| `--end_date` | YYYY-MM-DD | 截止日期 |
| `--text` | flag | 返回全文（默认仅高亮摘要） |

### Volcengine

火山引擎联网搜索 API（`open.feedcoopapi.com`），中文优化。返回 Title、URL、Snippet、Summary（500 字 LLM 处理摘要）、Content（Markdown 全文）。500 次/月免费。API key 自动从 `scripts/volcengine/.env` 加载。

```bash
cd "$SKILL_DIR" && ./scripts/run.sh scripts/volcengine/volcengine_search.py "<query>" --max_results 10 --freshness month

# 限定站点
cd "$SKILL_DIR" && ./scripts/run.sh scripts/volcengine/volcengine_search.py "<query>" --sites "sina.com.cn|qq.com" --max_results 10

# 排除站点
cd "$SKILL_DIR" && ./scripts/run.sh scripts/volcengine/volcengine_search.py "<query>" --block_hosts "zhihu.com" --max_results 10
```

| Option | Values | Description |
|--------|--------|-------------|
| `--max_results, -m` | 1–50 (default 10) | 结果数量 |
| `--freshness, -f` | `day`, `week`, `month`, `year` | 时间过滤 |
| `--time_range` | `YYYY-MM-DD..YYYY-MM-DD` | 自定义日期范围 |
| `--sites` | 管道符分隔域名 | 限定站点 |
| `--block_hosts` | 管道符分隔域名 | 排除站点 |
| `--no_content` | flag | 跳过全文（更快） |

**限制**: 500 次/月/账户，QPS 5

### Volcengine Plugin

豆包 Responses API（`ark.cn-beijing.volces.com`），模型驱动搜索：通过 `web_search` 工具检索、综合回答并附引用。API key 自动从 `scripts/volcengine_plugin/.env` 加载（变量名 `ARK_API_KEY`），也可通过 `--api_key` 指定。

默认优先使用 `doubao-seed-2-0-mini-260428`，内置 16 个候选模型，按低成本通用模型优先、专用模型及高成本模型靠后的顺序尝试。模型额度限制、服务暂停、工具不兼容、请求超时或无可引用搜索结果时自动切换；401 认证失败立即终止。全部候选失败时返回非零退出码，成功输出包含实际使用的模型。

候选模型的开通状态、剩余额度和工具兼容性取决于账户；脚本不查询实时额度，也不保证所有候选均支持联网搜索。每次运行从候选列表第一项开始，不持久化失败状态。切换模型可能增加费用和总耗时，调用方应为多次请求预留时间。

```bash
cd "$SKILL_DIR" && ./scripts/run.sh scripts/volcengine_plugin/volcengine_plugin_search.py "<query>" --max_keyword 3 --limit 10 --max_tool_calls 2
```

| Option | Values | Description |
|--------|--------|-------------|
| `--max_keyword` | 1–50 (default 3) | 每轮最大搜索关键词数 |
| `--limit` | 1–20 (default 10) | 每次搜索最大结果数 |
| `--max_tool_calls` | 1–10 (default 2) | 单个模型请求的最大工具调用次数 |
| `--models` | 逗号分隔的模型 ID | 覆盖候选模型及尝试顺序 |
| `--timeout` | 正数，默认 45 | 单次请求超时秒数，不是整个降级链的总时限 |
| `--api_key` | API key | 覆盖 `ARK_API_KEY` |

模型列表配置优先级：`--models` > 环境变量或 `.env` 中的 `ARK_SEARCH_MODELS` > 脚本内置 `DEFAULT_MODELS`。

```bash
# 限定候选模型及顺序
cd "$SKILL_DIR" && ./scripts/run.sh scripts/volcengine_plugin/volcengine_plugin_search.py "<query>" --models doubao-seed-2-0-mini-260428,doubao-seed-1-8-251228 --timeout 30
```

### Web Engines（Bing / DuckDuckGo / Google）

零第三方依赖脚本，统一处理 5 个网页引擎。Bing 中国/国际与 DuckDuckGo 由脚本抓取；Google / Google 香港只输出搜索链接和 Agent 抓取提示，实际抓取交给 `cloak-fetch`。

```bash
# 查看支持的引擎
cd "$SKILL_DIR" && ./scripts/run.sh scripts/web/web_search.py --list-engines

# Bing 中国 + 国际入口（大陆直连，不需要代理）
cd "$SKILL_DIR" && ./scripts/run.sh scripts/web/web_search.py "<query>" -e bing-cn,bing-int --json

# DuckDuckGo（需国际网络/代理）
cd "$SKILL_DIR" && ./scripts/run.sh scripts/web/web_search.py "<query>" -e duckduckgo \
  --proxy http://127.0.0.1:7890 --json

# Google / Google 香港：脚本只返回链接与提示，用 cloak-fetch 完成抓取
cd "$SKILL_DIR" && ./scripts/run.sh scripts/web/web_search.py "<query>" -e google-hk --json
<cloak-fetch-skill-dir>/cloak_fetch.sh "https://www.google.com.hk/search?q=<query>" --links --proxy http://127.0.0.1:7890
```

| Option | Values | Description |
|--------|--------|-------------|
| `-e, --engines` | `bing-cn`, `bing-int`, `duckduckgo`, `google`, `google-hk` | 逗号分隔；默认 `bing-cn,bing-int,duckduckgo` |
| `--limit` | 1–50 (default 10) | 每个引擎最多提取条数 |
| `--timeout` | 正数 (default 12) | 单请求超时秒数 |
| `--retries` | 非负整数 (default 2) | 网络错误重试次数 |
| `--delay` | 非负数 (default 1.0) | 引擎间隔秒数 |
| `--time` | `h`, `d`, `w`, `m`, `y` | 时间范围（DuckDuckGo 生效） |
| `--proxy` / `--no-proxy` | URL / flag | 显式设置代理 / 强制直连；默认跟随环境变量 |
| `--json` | flag | 输出 JSON（含 `engines_ok`、`engines_failed`、`results`、`search_links`） |
| `--list-engines` | flag | 列出引擎后退出 |

> Google / Google 香港仅输出搜索链接与 Agent 抓取提示；只选这两个引擎时脚本退出码为 1，属预期行为，按提示用 `cloak-fetch` 抓取。

**URL 规范化**：Bing 结果常为 `bing.com/ck/a?...&u=a1<base64url>`，DuckDuckGo 为 `duckduckgo.com/l/?uddg=...`。脚本先做 HTML 反转义再解码中转参数，并按规范化 URL 跨引擎去重；手工处理时必须保持同样顺序，否则 `&amp;` 会导致解码失败、同一结果重复。

## Advanced Operators

以下搜索语法适用于大多数搜索引擎：

| Operator | Example | Description |
|----------|---------|-------------|
| `site:` | `site:github.com python` | 站内搜索 |
| `filetype:` | `filetype:pdf report` | 限定文件类型 |
| `""` | `"machine learning"` | 精确匹配 |
| `-` | `python -snake` | 排除关键词 |
| `OR` | `cat OR dog` | 任一匹配 |
