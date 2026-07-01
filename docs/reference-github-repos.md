# GitHub 参考项目汇总

> 以下是 GitHub 上与本项目相关的开源仓库，按用途分类整理。

## 抖音数据采集（爬虫/API）

### 1. NanmiCoder/MediaCrawler ⭐15k+
https://github.com/NanmiCoder/MediaCrawler

- **语言**：Python
- **说明**：多平台爬虫，支持抖音、小红书、B站、微博。使用 Playwright 驱动浏览器，有反爬策略。
- **可借鉴**：抖音的热门视频抓取逻辑、反爬策略、数据模型设计
- **注意**：项目较大（全平台），只提取抖音相关部分即可

### 2. Johnserf-Seed/f2 ⭐8k+
https://github.com/Johnserf-Seed/f2

- **语言**：Python
- **说明**：功能最全的抖音数据工具。支持视频下载、用户信息、评论、搜索、热门数据。
- **可借鉴**：抖音API的签名方法、热门/搜索接口的数据结构
- **注意**：依赖经常更新以适应抖音变化

### 3. JoeanAmier/TikTokDownloader ⭐9k+
https://github.com/JoeanAmier/TikTokDownloader

- **语言**：Python
- **说明**：抖音视频下载+分析工具，有漂亮的终端仪表盘。
- **可借鉴**：数据可视化的思路

### 4. SocialSisterYi/Douyin-API ⭐2k+
https://github.com/SocialSisterYi/Douyin-API

- **语言**：Markdown（文档项目）
- **说明**：抖音API逆向工程文档，记录了抖音各接口的请求参数、响应结构、签名算法。
- **可借鉴**：最直接的API参考源，写接口调用前必看

### 5. xjin6/Douyin ⭐26
https://github.com/xjin6/Douyin

- **语言**：JavaScript
- **说明**：轻量级抖音热门趋势数据抓取+视频下载。含 Jupyter Notebook 示例。
- **可借鉴**：结构简单，适合作为参考快速上手

## 短视频AI生成（可借鉴思路）

### 6. YoussefBechara/AI-Automated-Short-Video-Generator-Editor-Uploader-For-Views ⭐21
https://github.com/YoussefBechara/AI-Automated-Short-Video-Generator-Editor-Uploader-For-Views

- **语言**：Python
- **说明**：全自动短视频生成Pipeline。脚本生成→TTS→字幕→视频编辑→自动上传到TikTok。
- **可借鉴**：Pipeline设计思路、LLM脚本生成、TTS集成

### 7. rahmaaroua/AI-TrendGen ⭐2
https://github.com/rahmaaroua/AI-TrendGen

- **语言**：Python (Jupyter Notebook)
- **说明**：AI驱动的趋势检测+爆款内容生成系统。跨 TikTok 和 X(Twitter) 平台。
- **可借鉴**：趋势分析+内容生成的Prompt设计

## 抖音评论/自动化

### 8. HNC87/douyin-automation-skill ⭐1
https://github.com/HNC87/douyin-automation-skill

- **语言**：Python
- **说明**：Claw社区skill：抖音自动发布、AI改写封面文案、自动回复评论。
- **可借鉴**：与我们的 scope 高度重合，可参考其工作流设计

## 如何使用这些参考项目

### 对于爆款视频采集（Module 03）

**推荐路径**：
1. 先读 `SocialSisterYi/Douyin-API` 的热门接口文档 → 了解API请求结构
2. 看 `xjin6/Douyin` 的 Jupyter Notebook → 快速跑通一个最小示例
3. 参考 `MediaCrawler` 的抖音模块 → 提取反爬策略和数据解析逻辑
4. 看 `f2` 的代码结构 → 了解完整功能的设计模式

### 对于AI选题建议（Module 04）

**推荐路径**：
1. 参考 `AI-TrendGen` 的 Prompt 设计 → 了解趋势分析→内容生成的思路
2. 结合自己的 LLM API 搭一套 Prompt 链
3. 短期内不需要做 UI，CLI 输出 Markdown 报告即可

## 注意事项

1. **所有爬虫项目都可能因为抖音更新而失效**，启动前先检查最后 commit 时间
2. **反爬策略是核心**，MediaCrawler 和 f2 在这方面做得好，但代码复杂度也高
3. **法律风险**：爬取抖音数据可能违反其 ToS，仅用于个人验证和学习
4. **优先用创作者中心导出接口**（已有 douyin_hourly.py），这比调用签名接口更稳定
