# Multi Search Engine

集成 17 个搜索引擎的 Claude Code skill。8 个 API 引擎 + 9 个网页引擎（360、搜狗、微信、神马、必应中国、必应国际入口、DuckDuckGo、Google、Google 香港）。

## 目录结构

```
multi-search-engine/
├── SKILL.md                          # skill 主文件（供 Claude Code 读取）
├── README.md                         # 本文档
├── .gitignore
└── scripts/
    ├── setup.sh                      # 初始化脚本
    ├── run.sh                        # 运行入口（SKILL.md 通过此脚本调用 Python）
    ├── requirements.txt              # Python 依赖
    ├── .skill_config                 # 用户配置（自动生成，已 gitignore）
    ├── anysearch/
    │   ├── anysearch_cli.py
    │   ├── .env.example
    │   └── shared/
    ├── baidu/
    │   ├── baidu_search.py
    │   └── .env.example
    ├── exa/
    │   ├── exa_search.py
    │   └── .env.example
    ├── volcengine/
    │   ├── volcengine_search.py
    │   └── .env.example
    ├── volcengine_plugin/
    │   ├── volcengine_plugin_search.py
    │   └── .env.example
    └── web/
        └── web_search.py             # Bing 中国/国际、DuckDuckGo、Google 入口
```

## 安装

### 1. 放置 skill 文件夹

将 `multi-search-engine` 整个文件夹放到 Claude Code 的 skill 目录下：

```bash
cp -r multi-search-engine ~/.claude/skills/
```

### 2. 初始化 Python 环境

运行初始化脚本，按提示指定虚拟环境目录（默认 `~/.venvs/multi-search-engine`）：

```bash
cd ~/.claude/skills/multi-search-engine
bash scripts/setup.sh
```

也可通过参数直接指定：

```bash
bash scripts/setup.sh --venv /your/custom/path
```

### 3. 配置 API Key

复制每个引擎的 `.env.example` 为 `.env`，并填入你的 API Key：

```bash
# AnySearch（支持匿名，填 key 可提高速率限制）
cp scripts/anysearch/.env.example scripts/anysearch/.env

# Baidu（免费 1500 次/月）
# 申请地址: https://qianfan.baidubce.com
cp scripts/baidu/.env.example scripts/baidu/.env

# Exa
# 申请地址: https://exa.ai
cp scripts/exa/.env.example scripts/exa/.env

# Volcengine（免费 500 次/月）
# 申请地址: https://console.volcengine.com
cp scripts/volcengine/.env.example scripts/volcengine/.env

# Volcengine Plugin（豆包）
# 申请地址: https://console.volcengine.com/ark
cp scripts/volcengine_plugin/.env.example scripts/volcengine_plugin/.env
```

### 4. 安装外部 CLI 工具（可选）

Round 1 还会调用 3 个全局 CLI 工具，按需安装：

```bash
# Tavily（英文搜索质量高）
npm install -g @anthropic-ai/tavily-cli
# 安装后需要登录

# TinyFish
npm install -g @tiny-fish/cli
tinyfish auth login

# Firecrawl
npm install -g firecrawl-cli
firecrawl login --api-key <your_key>
```

未安装的 CLI 会报错跳过，不影响其他引擎正常工作。

### 5. 配置代理（可选，国际网页引擎需要）

DuckDuckGo、Google、Google 香港需要可访问国际互联网。脚本默认读取 `https_proxy` / `http_proxy` 环境变量，也可在执行时传 `--proxy`：

```bash
export https_proxy=http://127.0.0.1:7890
export http_proxy=http://127.0.0.1:7890
```

或：

```bash
./scripts/run.sh scripts/web/web_search.py "<query>" -e duckduckgo --proxy http://127.0.0.1:7890
```

必应中国、必应国际入口、360、搜狗、微信、神马均可在国内直连，不需要代理。

## 使用

在 Claude Code 中直接输入搜索相关的需求即可，skill 会自动触发。例如：

- "帮我搜一下最新的 AI 新闻"
- "search for recent breakthroughs in quantum computing"
- "查一下火山引擎 API 的定价"

## 搜索引擎概览

| 引擎 | 类型 | 需要 Key | 免费额度 | 特长 |
|------|------|---------|---------|------|
| AnySearch | API | 否（匿名可用） | 有 | 通用搜索 + 40+ 垂直领域 |
| Tavily | API | 是 | 有 | 英文搜索质量高，LLM 优化 |
| Baidu | API | 是 | 1500 次/月 | 中文搜索，百度生态 |
| TinyFish | CLI | 是 | 有 | 全球搜索，支持地理定位 |
| Firecrawl | CLI | 是 | 有 | 清洁 Markdown 输出 |
| Exa | API | 是 | 按量计费 | 语义搜索，支持 highlights |
| Volcengine | API | 是 | 500 次/月 | 中文优化，含摘要 |
| Volcengine Plugin | API | 是 | 按量计费 | 模型驱动，自动拆分关键词 |
| 360 | 网页 | 否 | 无 Key（受站点限流） | 网页抓取 |
| Sogou | 网页 | 否 | 无 Key（受站点限流） | 知乎 + 微信内容索引 |
| 微信 | 网页 | 否 | 无 Key（受站点限流） | 微信公众号文章 |
| 神马 | 网页 | 否 | 无 Key（受站点限流） | 移动端内容 |
| Bing 中国 | 网页 | 否 | 无 Key（受站点限流） | 大陆直连，中文/综合 |
| Bing 国际入口 | 网页 | 否 | 无 Key（受站点限流） | 大陆直出英文/国际结果 |
| DuckDuckGo | 网页 | 否 | 无 Key（受站点限流） | 隐私检索，需国际网络/代理 |
| Google | 网页 | 否 | 无 Key（受站点限流） | 需 JS，走 cloak-fetch |
| Google 香港 | 网页 | 否 | 无 Key（受站点限流） | 需 JS，走 cloak-fetch |
