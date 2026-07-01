# 架构设计

## 整体架构

```
┌──────────────────────────────────────────────────────────────────┐
│                         CLI / Web 入口                            │
│                   main.py (一键运行所有模块)                        │
└──────────────────────────┬───────────────────────────────────────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌────────────┐  ┌────────────┐  ┌────────────┐
    │ 数据导出   │  │ 评论回复   │  │ 爆款采集   │
    │ 模块      │  │ 模块       │  │ 模块       │
    └──────┬─────┘  └──────┬─────┘  └──────┬─────┘
           │               │               │
           ▼               ▼               ▼
    ┌──────────────────────────────────────────────┐
    │              SQLite 数据库                      │
    │  video_stats | comments | trending_videos     │
    │  account_stats | content_ideas               │
    └──────────────────────┬───────────────────────┘
                           │
                           ▼
                    ┌────────────┐
                    │ AI选题建议 │
                    │ 模块       │
                    │ (LLM分析)  │
                    └────────────┘
```

## 模块数据流

### 01-Data Export

```
Playwright → creator.douyin.com → 点击"导出数据"
     → 下载 xlsx 文件
     → openpyxl 解析（播放量/完播率/跳出率/点赞/评论/分享）
     → 存入 video_stats 表
     → 抓取粉丝数 → 存入 account_stats 表
     → [可选] Telegram 推送报告
```

**依赖**：Python, Playwright, openpyxl, Chrome
**输出**：video_stats 表、account_stats 表

### 02-Comment Reply

```
Playwright → creator.douyin.com/comment → 选择作品
     → 导出评论列表
     → 读取未回复评论 (reply_count = 0)
     → 调用 LLM 生成回复文案（根据评论内容+情感分类）
     → Playwright 逐条回复（手动遍历模式，防定位BUG）
     → 验证回复结果
     → 更新 comments 表 (reply_count = 1)
```

**关键问题**
- 回复按钮定位必须用手动遍历（从文本节点向上找），官方 `reply-flow.mjs` 有定位bug
- 发送回复后必须验证，脚本说成功≠真成功
- 回复间隔 30s 防限流

**依赖**：Node.js, Playwright, LLM API
**输入**：comments 表
**输出**：回复完成标记

### 03-Trending Collector

两个方案可选：

**方案A：基于爬虫（推荐MVP）**
```
请求抖音热门接口（参考 SocialSisterYi/Douyin-API 或 MediaCrawler）
     → 解析 JSON 响应
     → 提取视频ID/标题/作者/播放量/点赞/话题标签
     → 存入 trending_videos 表
     → 按播放量/互动率排序
```

**方案B：基于创作者中心导出数据**
```
已有 douyin_hourly.py 导出的 video_stats
     → 分析历史数据中的爆款规律
     → 识别高完播率/高互动率的视频特征
```

**依赖**：Python, requests, 反爬策略
**输出**：trending_videos 表

### 04-Content Advisor

```
读取 trending_videos 表近7天热门数据
     → LLM 分析：话题趋势、文案规律、音乐选择
     → 生成选题建议（主题+理由+受众）
     → 生成脚本大纲（爆款结构+分段）
     → 存入 content_ideas 表
     → 输出版报告供创作者参考
```

**Prompt链设计**
```
Step 1: 趋势总结
  "分析以下热门视频数据，总结当前抖音的3个内容趋势..."
  
Step 2: 选题生成
  "基于以上趋势，为[账号定位]生成3个爆款选题..."
  
Step 3: 脚本大纲
  "为选题[XXX]写一个15秒短视频脚本..."
```

**依赖**：LLM API
**输入**：trending_videos 表
**输出**：content_ideas 表 + 人类可读报告

## 技术决策

### 为什么用 Playwright 而不是直接调 API
抖音的 API 有签名加密，逆向成本高且容易失效。Playwright 模拟真人浏览器操作，虽然慢但稳定。这也是 MediaCrawler(15k⭐) 的选择。

### 为什么评论回复用 Node.js 而不是 Python
- 现有基础就在 Node.js 上（manual-reply.mjs）
- Playwright 在 Node.js 上比 Python 稳定（Python版经常 exit code 49）
- xlsx 解析 npm 有轻量库

### 为什么数据导出用 Python
- douyin_hourly.py 已稳定运行
- openpyxl 解析 Excel 更灵活
- SQLite 操作用 Python 更方便

### 为什么 AI 用 OpenAI 兼容接口
- 低成本可用的模型多（GPT-4o-mini, DeepSeek, 国产模型）
- 统一 API 接口，可切换
- 评论回复和选题建议不需要上最强模型
