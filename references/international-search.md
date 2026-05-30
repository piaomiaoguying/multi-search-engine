# 国际搜索引擎深度搜索指南

## 🦆 DuckDuckGo 深度搜索

### DuckDuckGo 特色功能

| 功能 | 语法 | 示例 |
|------|------|------|
| **Bangs 快捷** | `!缩写` | `!g python` → Google搜索 |
| **密码生成** | `password` | `https://html.duckduckgo.com/html/?q=password+20` |
| **短链接** | `shorten` | `https://html.duckduckgo.com/html/?q=shorten+example.com` |
| **生成UUID** | `uuid` | `https://html.duckduckgo.com/html/?q=uuid` |
| **Base64编解码** | `base64` | `https://html.duckduckgo.com/html/?q=base64+hello` |

### DuckDuckGo Bangs 完整列表

#### 搜索引擎

| Bang | 跳转目标 | 示例 |
|------|---------|------|
| `!g` | Google | `!g python tutorial` |
| `!b` | Bing | `!b weather` |
| `!y` | Yahoo | `!y finance` |
| `!sp` | Startpage | `!sp privacy` |
| `!brave` | Brave Search | `!brave tech` |

#### 编程开发

| Bang | 跳转目标 | 示例 |
|------|---------|------|
| `!gh` | GitHub | `!gh tensorflow` |
| `!so` | Stack Overflow | `!so javascript error` |
| `!npm` | npmjs.com | `!npm express` |
| `!pypi` | PyPI | `!pypi requests` |
| `!mdn` | MDN Web Docs | `!mdn fetch api` |
| `!docker` | Docker Hub | `!docker nginx` |

#### 知识百科

| Bang | 跳转目标 | 示例 |
|------|---------|------|
| `!w` | Wikipedia | `!w machine learning` |
| `!wen` | Wikipedia英文 | `!wen artificial intelligence` |
| `!wt` | Wiktionary | `!wt serendipity` |
| `!imdb` | IMDb | `!imdb inception` |

#### 购物价格

| Bang | 跳转目标 | 示例 |
|------|---------|------|
| `!a` | Amazon | `!a wireless headphones` |
| `!e` | eBay | `!e vintage watch` |
| `!ali` | AliExpress | `!ali phone case` |

### DuckDuckGo 搜索参数

| 参数 | 功能 | 示例 |
|------|------|------|
| `kp=1` | 严格安全搜索 | `https://html.duckduckgo.com/html/?q=test&kp=1` |
| `kp=-1` | 关闭安全搜索 | `https://html.duckduckgo.com/html/?q=test&kp=-1` |
| `kl=cn` | 中国区域 | `https://html.duckduckgo.com/html/?q=news&kl=cn` |
| `kl=us-en` | 美国英文 | `https://html.duckduckgo.com/html/?q=news&kl=us-en` |

### DuckDuckGo 搜索示例

```javascript
// 1. 使用Bang跳转到Google搜索
web_fetch({"url": "https://html.duckduckgo.com/html/?q=!g+machine+learning"})

// 2. 直接搜索GitHub上的项目
web_fetch({"url": "https://html.duckduckgo.com/html/?q=!gh+react"})

// 3. 查找Stack Overflow答案
web_fetch({"url": "https://html.duckduckgo.com/html/?q=!so+python+list+comprehension"})

// 4. 搜索YouTube视频
web_fetch({"url": "https://html.duckduckgo.com/html/?q=!yt+python+tutorial"})

// 5. 查看Wikipedia
web_fetch({"url": "https://html.duckduckgo.com/html/?q=!w+artificial+intelligence"})
```

---

## 🔎 Brave Search 深度搜索

### Brave Search 特色功能

| 功能 | 参数 | 说明 |
|------|------|------|
| **独立索引** | — | 自有爬虫索引，无依赖Google/Bing |
| **Goggles** | — | 自定义搜索规则过滤器 |
| **Discussions** | — | 论坛讨论搜索，聚合Reddit等 |

### Brave Search 参数

| 参数 | 功能 | 示例 |
|------|------|------|
| `tf=pw` | 本周 | `https://search.brave.com/search?q=news&tf=pw` |
| `tf=pm` | 本月 | `https://search.brave.com/search?q=tech&tf=pm` |
| `tf=py` | 本年 | `https://search.brave.com/search?q=AI&tf=py` |
| `safesearch=strict` | 严格安全 | `https://search.brave.com/search?q=test&safesearch=strict` |
| `source=web` | 网页搜索 | 默认 |
| `source=news` | 新闻搜索 | `https://search.brave.com/search?q=tech&source=news` |
| `source=images` | 图片搜索 | `https://search.brave.com/search?q=cat&source=images` |
| `source=videos` | 视频搜索 | `https://search.brave.com/search?q=music&source=videos` |

### Brave Search 搜索示例

```javascript
// 1. 本周科技新闻
web_fetch({"url": "https://search.brave.com/search?q=technology&tf=pw&source=news"})

// 2. 本月AI发展
web_fetch({"url": "https://search.brave.com/search?q=artificial+intelligence&tf=pm"})

// 3. 图片搜索
web_fetch({"url": "https://search.brave.com/search?q=machine+learning&source=images"})

// 4. 视频教程
web_fetch({"url": "https://search.brave.com/search?q=python+tutorial&source=videos"})

// 5. 使用独立索引搜索
web_fetch({"url": "https://search.brave.com/search?q=privacy+tools"})
```

---

## 🔎 Yahoo Search

### 特色功能

| 功能 | 说明 | URL |
|------|------|-----|
| **中文支持** | 中文搜索支持较好 | `https://search.yahoo.com/search?p={keyword}` |
| **新闻聚合** | 集成新闻结果 | 自动混排 |

### 搜索示例

```javascript
// 1. 基础搜索
web_fetch({"url": "https://search.yahoo.com/search?p=python+tutorial"})

// 2. 中文搜索
web_fetch({"url": "https://search.yahoo.com/search?p=机器学习"})
```

---

## 🌍 国际搜索策略

### 按搜索目标选择引擎

| 搜索目标 | 首选引擎 | 原因 |
|---------|---------|------|
| **隐私敏感** | DuckDuckGo / Brave | 不追踪用户 |
| **独立索引** | Brave | 自有爬虫，无依赖 |
| **中文+国际** | Yahoo | 中文支持较好 |
| **Bangs快捷跳转** | DuckDuckGo | !命令直接跳转其他平台 |
| **论坛讨论** | Brave Discussions | 聚合Reddit等论坛 |
