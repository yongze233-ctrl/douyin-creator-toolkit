# 04 AI 素材分析与选题建议

> 基于爆款视频文案和本账号数据，用 LLM 生成可落地的选题和脚本大纲。

## 状态

✅ **已完成**

## 核心流程

```
trending_videos 文案
    + video_stats 本账号数据
    → Step 1: LLM 趋势总结
    → Step 2: LLM 选题生成
    → Step 3: LLM 脚本大纲
    → Markdown 报告 + content_ideas 入库
```

## 使用方式

```bash
# 生成选题建议
python main.py advise --persona "专注AI工具的抖音创作者"

# 演练模式（不写入数据库）
python main.py advise --dry-run
```

报告会保存到 `modules/04-content-advisor/outputs/`。

## Prompt 链设计

1. **趋势总结**：拆解爆款文案的钩子、结构、受众情绪、可复用话术
2. **选题生成**：基于趋势和账号人设，输出 3 个爆款选题（JSON）
3. **脚本大纲**：为每个选题生成 15-30 秒短视频脚本
