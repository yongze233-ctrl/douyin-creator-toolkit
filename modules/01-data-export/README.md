# 01 数据导出与分析

> 基于 douyin_hourly.py，从抖音创作者中心自动导出视频数据并存储分析。

## 状态

✅ **已有可运行代码**

## 功能

1. Playwright 启动 Chrome → 导航到创作者中心
2. 切换投稿列表 tab → 点击刷新数据
3. 点击导出按钮 → 监听下载 → 保存 xlsx
4. openpyxl 解析 Excel（播放量/完播率/跳出率/时长/点赞/评论/分享）
5. 存入 SQLite video_stats 表
6. 抓取粉丝数 → 存入 account_stats 表
7. [可选] Telegram 推送报告

## 使用

```bash
cd modules/01-data-export
python src/douyin_hourly.py
```

## 已知问题

- Chrome 首次使用需手动登录 creator.douyin.com
- 频繁 kill Chrome 会损坏配置文件（删 Singleton* 即可）
- Python Playwright 有时 exit code 49 → 换 Node.js 方案
