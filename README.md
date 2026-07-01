# 抖音创作者工具包 · Douyin Creator Toolkit

> 面向抖音短视频创作者与商家的 AI 内容运营助手：自动导出数据 → LLM 账号分析 → 爆款采集 → AI 选题/脚本 → 评论自动回复，形成数据驱动的创作闭环。

---

## 项目背景

短视频创作者每天面对的问题高度一致：

- 后台数据看了，但不知道该怎么优化
- 明天拍什么？选题靠拍脑袋
- 爆款为什么爆？能不能系统化拆解
- 评论回复不过来，错过互动和转化
- 账号定位越来越模糊，内容东一榔头西一棒槌

现有工具（蝉妈妈、新抖、飞瓜）偏宏观数据分析，缺少**从数据到创作指令**的闭环。本项目尝试用 AI + 浏览器自动化，把创作者每天的运营动作串起来。

---

## 核心功能

| 模块 | 能力 | 状态 |
|------|------|------|
| **数据导出与分析** | Playwright 自动从抖音创作者中心导出视频/互动数据，并用 LLM 做账号诊断 | ✅ |
| **爆款视频采集** | 按账号分析出的关键词搜索抖音，解析搜索接口数据，支持验证码手动验证 | ✅ |
| **AI 选题建议** | 结合爆款样本与账号定位，LLM 生成选题 + 脚本大纲 | ✅ |
| **评论自动回复** | 导出未回复评论 → AI 情感分类+生成回复 → 自动发送 | ✅ |
| **Web 仪表盘** | FastAPI + 原生前端，数据可视化与一键任务触发 | ✅ |

---

## 产品闭环

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                     │
│   创作者发布视频                                                     │
│         │                                                           │
│         ▼                                                           │
│   ┌─────────────┐      ┌──────────────────────┐      ┌───────────┐ │
│   │ 01 数据导出 │ ───→ │ LLM 账号分析         │ ───→ │ 账号诊断  │ │
│   │  和分析     │      │ 关键词/受众/内容支柱 │      │ 改进建议  │ │
│   └─────────────┘      └──────────────────────┘      └─────┬─────┘ │
│                                                            │       │
│   ┌─────────────┐                                          │       │
│   │ 02 评论自动 │ ←────────────────────────────────────────┘       │
│   │   回复      │      (读取未回复评论 → AI生成回复 → 自动发送)     │
│   └─────────────┘                                                  │
│         │                                                          │
│   ┌─────────────┐      ┌──────────────────────┐      ┌───────────┐ │
│   │ 03 爆款视频 │ ───→ │ 关键词搜索/接口解析  │ ───→ │ 爆款素材库│ │
│   │   采集      │      │ 标题/标签/文案/数据  │      │           │ │
│   └─────────────┘      └──────────────────────┘      └─────┬─────┘ │
│                                                            │       │
│   ┌─────────────┐                                          │       │
│   │ 04 AI选题   │ ←────────────────────────────────────────┘       │
│   │   建议      │      (爆款数据 + 账号定位 → 选题 + 脚本大纲)     │
│   └─────────────┘                                                  │
│         │                                                          │
│         ▼                                                          │
│   创作者发布新视频 ───── 回到起点，数据持续积累，模型持续优化 ────→ │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
```

---

## 项目结构

```
douyin-creator-toolkit/
│
├── main.py                         # 统一 CLI 入口
├── requirements.txt                # Python 依赖
├── README.md                       # 本文件
├── .gitignore
│
├── src/                            # 公共基础设施
│   ├── config.py                   # 配置加载
│   ├── database.py                 # SQLite 封装
│   ├── llm.py                      # OpenAI 兼容 LLM 客户端
│   └── web.py                      # FastAPI 前端服务
│
├── modules/
│   ├── 01-data-export/             # 数据导出 + LLM 账号分析
│   │   └── src/douyin_hourly.py
│   ├── 02-comment-reply/           # 评论导出/生成/发送
│   │   └── src/
│   ├── 03-trending-collector/      # 爆款视频采集（关键词搜索）
│   │   └── src/
│   └── 04-content-advisor/         # AI 选题/素材建议
│       └── src/
│
├── frontend/                       # Web 仪表盘
│   ├── index.html
│   ├── style.css
│   └── app.js
│
├── data/                           # SQLite 数据库（运行后生成，已忽略）
├── config/
│   ├── config.example.yaml         # 配置模板（脱敏）
│   └── config.yaml                 # 运行时配置（已加入 .gitignore）
│
└── docs/                           # 设计文档
    ├── architecture.md
    ├── development-roadmap.md
    └── reference-github-repos.md
```

---

## 技术栈

| 层 | 技术 | 说明 |
|---|------|------|
| 浏览器自动化 | Playwright (Python) | 复用登录态，导出数据、采集爆款、发送评论 |
| Web 服务 | FastAPI + Uvicorn | 前端 API 与任务调度 |
| AI 引擎 | OpenAI 兼容 API | 支持 OpenAI / DeepSeek / 自定义代理 |
| 数据存储 | SQLite | 轻量，无需额外部署 |
| 前端 | 原生 HTML/CSS/JS | 无构建依赖，现代仪表盘风格 |
| 数据处理 | Python + openpyxl | 解析创作者中心导出的 Excel |

---

## 快速开始

### 1. 克隆仓库

```bash
git clone https://github.com/yongze233-ctrl/douyin-creator-toolkit.git
cd douyin-creator-toolkit
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. 配置

```bash
cp config/config.example.yaml config/config.yaml
```

编辑 `config/config.yaml`，至少填写：

```yaml
ai:
  provider: "openai"           # 或 deepseek / custom
  api_key: "sk-xxxxxxxx"       # 你的 LLM API Key
  model: "gpt-4o-mini"         # 或其他兼容模型

chrome:
  profile_path: "~/.douyin-creator-toolkit/chrome-profile"
```

> `config/config.yaml` 已加入 `.gitignore`，不会被提交。

### 4. 初始化数据库

```bash
python main.py init
```

### 5. 启动 Web 仪表盘

```bash
python main.py web
```

打开 http://127.0.0.1:8080（具体端口以配置为准）。

---

## 命令行使用

```bash
# 导出账号数据并执行 LLM 账号分析
python main.py export

# 按账号关键词采集爆款视频（遇到验证码需手动完成）
python main.py trending

# 生成 AI 选题建议
python main.py advise --persona "你的人设"

# 评论自动回复完整流程
python main.py reply-all --work-title "作品标题关键词"

# 启动前端服务
python main.py web
```

---

## 重要提示

1. **登录态**  
   数据导出、评论发送、部分采集功能需要抖音创作者中心登录态。首次运行时会自动打开 Chrome，请手动登录一次，后续会复用 `chrome.profile_path` 目录下的 Cookie。

2. **验证码**  
   抖音搜索页风控严格，爆款采集过程中可能触发 3D 验证码。脚本会自动暂停并在控制台提示，请在打开的浏览器窗口中完成验证，完成后脚本会继续执行。

3. **API 费用**  
   LLM 账号分析、选题、评论回复均会调用大模型 API，请根据实际使用量控制成本。

---

## 典型输出示例

### LLM 账号分析

```json
{
  "top_keywords": ["AI助手", "Codex", "Claude", "Agent", "openclaw"],
  "content_summary": "账号尝试 AI 工具教学与大学生活反思两个方向，AI 类视频表现突出。",
  "audience": "18-35 岁男性科技爱好者，渴望把 AI 整合到工作流中。",
  "content_pillars": ["AI 工具深度应用", "技术效率提升", "编程开发技巧"],
  "improvement_suggestions": ["明确账号定位", "优化前 5 秒完播率", "增加实操演示"]
}
```

### AI 选题建议

```
选题 1：用 Claude Code 10 分钟搭一个个人知识库
- 目标受众：想提升效率的职场人
- 脚本大纲：问题场景 → 工具介绍 → 实操演示 → 行动号召
```

---

## 参考与竞品

### 开源项目

- [NanmiCoder/MediaCrawler](https://github.com/NanmiCoder/MediaCrawler) — 多平台爬虫
- [Johnserf-Seed/f2](https://github.com/Johnserf-Seed/f2) — 抖音数据工具
- [SocialSisterYi/Douyin-API](https://github.com/SocialSisterYi/Douyin-API) — 抖音 API 逆向文档

### 商业产品

- 蝉妈妈 / 新抖 / 飞瓜数据 — 数据分析
- 创作猫 — AI 脚本生成
- 一帧秒创 — AI 短视频生成

---

## 路线图

- [x] 数据导出与 LLM 账号分析
- [x] 爆款视频关键词采集
- [x] AI 选题与脚本大纲
- [x] 评论自动回复
- [x] Web 仪表盘
- [ ] 定时任务调度（每天自动导出 + 分析）
- [ ] 多账号管理
- [ ] 数据趋势图表
- [ ] 付费订阅与权限体系

---

## License

MIT License

---

*本项目为个人学习与实验项目，抖音相关数据归字节跳动所有，请遵守平台规则与法律法规。*
