# 02 评论自动回复

> 导出评论区 → AI 生成回复文案 → 自动发送。

## 状态

✅ **已完成**

## 文件说明

| 文件 | 作用 |
|---|---|
| `src/export_comments.py` | 打开抖音创作者中心评论管理页，手动选择作品后提取评论入库 |
| `src/generate_replies.py` | 读取未回复评论，调用 LLM 生成个性化回复文案 |
| `src/send_replies.py` | 用 Playwright 自动发送回复，含严格验证 |
| `src/run_reply.py` | 完整流程入口 |

## 使用方式

```bash
# 完整流程：导出 → 生成 → 发送
python main.py reply-all --work-title "作品标题关键词" --max 10

# 仅导出评论
python main.py reply-export --work-title "作品标题关键词"

# 仅生成回复文案
python main.py reply-generate --max 20

# 仅发送已生成文案的评论
python main.py reply-send --work-title "作品标题关键词" --max 10

# 演练模式（不真正发送）
python main.py reply-all --work-title "作品标题关键词" --dry-run
```

## 核心原则

**回复别人 ≠ 在视频下发新评论**

发送逻辑限定在匹配到的评论容器内操作，发送后在页面 body 中验证回复痕迹，避免发到错误位置。

## 风控

- 默认单轮最多 20 条回复
- 回复间隔 30 秒
- 建议首次使用 `--dry-run` 预览
