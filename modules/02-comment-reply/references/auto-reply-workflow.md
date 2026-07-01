# 抖音评论自动回复工作流

> ⚠️ **当前推荐方案**：使用 `douyin-reply` skill 中的 `manual-reply.mjs` 脚本（`scripts/manual-reply.mjs`）。以下内容为历史参考，记录了 Node.js 官方脚本的 bug 和替代方案。

---

> 基于 TzFilm-Douyin-Tool 的 auto-reply 模块（Node.js + Playwright），跨平台（Windows/macOS/Linux）。

## 用户明确纠正的关键原则

### 回复别人 ≠ 在视频下发新评论

用户反复纠正过这个区别。请把这个写在所有回复相关代码的第一行。

**错误**：脚本在视频评论区输入文字并点"发送"，以为在回复某人 → 实际是在视频下发了**一条新评论**。
**正确**：点击目标评论旁的"回复"按钮 → 输入框出现在该**评论内部** → 在该评论的DOM容器内找到"发送"按钮 → 点击。

判断标准：看"发送"按钮的父级元素是否在评论容器内。

| 行为 | 表现 | 正确？ |
|------|------|--------|
| 点页面顶部的发送框 | 发布一条新评论（作者本人账号） | ❌ |
| 点评论下方的"回复"→弹出输入框→点内部的"发送" | 回复到该评论下 | ✅ |

### 浏览器不能自动关闭

用户明确说过"打开浏览器之后不要关掉，一直使用这个窗口就可以了。我想关闭的时候会告诉你的。"

任何涉及浏览器操作的调试流程，必须用以下方式保持浏览器打开：
```python
try:
    while context.pages:
        time.sleep(3)
except:
    pass
```
不要用 `input()`（无 TTY 时 EOFError），不要依赖 `--keep-open` flag（PTY 模式超时后自动关闭）。

### 脚本说成功≠真的成功

原 Node.js 脚本在点击发送后不做任何验证直接返回 `status: "replied"`。**日志不可信，必须用页面内容验证**。

验证方法：`page.evaluate("document.body.innerText")` 中搜索刚发送的文字是否存在。

## 完整流程

```
导出评论 (export-douyin-comments.mjs)
  → AI 填充 replyMessage (手动或由 LLM 生成)
  → 发送回复 (reply-douyin-comments.mjs)
  → 【必须】验证回复出现在页面上
```

## 命令参考

```bash
# 安装
cd auto-reply && npm install

# 导出评论（用已有 Chrome 配置文件）
node src/export-douyin-comments.mjs --profile "~/.hermes/chrome-profile" --limit 50 "视频标题关键词"

# 发送回复（plan.json 需包含 replyMessage 字段）
node src/reply-douyin-comments.mjs --profile "~/.hermes/chrome-profile" "plan.json"

# Dry-run 预览（不实际发送）
node src/reply-douyin-comments.mjs --profile "~/.hermes/chrome-profile" --dry-run "plan.json"

# 保持浏览器打开以便调试
node src/reply-douyin-comments.mjs --profile "~/.hermes/chrome-profile" --keep-open "plan.json"
```

## plan.json 格式

```json
{
  "selectedWork": {
    "title": "完整视频标题（必须与页面上显示的一致）",
    "publishText": "发布于2026年04月16日 22:53"
  },
  "comments": [
    {
      "username": "用户名",
      "commentText": "评论原文",
      "replyMessage": "AI生成的回复内容"
    }
  ]
}
```

## 用 Python Playwright 替代 Node.js 发送

当 Node.js 脚本发送失败时，可以用 Python Playwright 手动操作：

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context("~/.hermes/chrome-profile", headless=False)
    page = context.pages[0] or context.new_page()
    page.goto("https://creator.douyin.com/creator-micro/interactive/comment")

    # 选择作品并找到评论...

    # 输入中文文本（可靠方案）
    page.keyboard.type("回复内容", delay=30)

    # 点击发送
    send_btn = page.get_by_text("发送", exact=True).first
    send_btn.click(timeout=5000)

    # 验证
    body = page.evaluate("document.body.innerText")
    # 检查回复内容是否出现在页面中
```

## 已知坑及对策

### 🔴【最严重】「发送」按钮点了错误的那个（发新评论而非回复别人的评论）

**问题**：脚本打开了回复输入框并点了"发送"，但实际发了一条**新评论**（在视频下方），没有回复到目标用户的评论下。

**原因**：`reply-flow.mjs` 在 `safeReplyToComment()` 中用 `commentLocator.getByText("发送", { exact: true }).first()` 找发送按钮。但 `commentLocator` 的 scope 不够精确——它通过 `data-codex-comment-block` 属性锁定到一个 DIV 容器，但这个容器可能同时也包含了页面上方的全局评论输入框的 DOM 节点（因为 Douyin 的评论页面 DOM 结构嵌套方式特殊）。于是 `.first()` 匹配到了页面顶部的全局"发送"按钮，而非评论回复输入框内的"发送"。

**症状**：
- 脚本输出 `repliedCount=1`、`status: "replied"`，数据库写入 `reply_count=1`
- 但页面上目标评论下没有任何回复
- 视频下方多了一条新评论（发表者可能是当前登录账号）

**对策**（2026-06-21 实测有效）：
1. 放弃 Node.js 脚本的回复功能，改用 Python Playwright 全手动控制
2. **操作流程**：先找到目标用户评论的容器（精确到包含该评论的最小 DIV）→ 在该容器内找"回复"按钮并点击 → 在该容器内找 contenteditable 输入框并输入 → 在该容器内找"发送"按钮并点击（不是 page-level 的）
3. 关键：确保所有操作都限定在评论容器内，不要使用全局查询
4. 验证：发送后在页面 body.innerText 中搜索刚发送的文字是否存在

如果 Node.js 脚本已经标记了 reply_count=1 但实际没发出去：
```bash
sqlite3 auto-reply/data/douyin-creator.db "UPDATE comments SET reply_count=0 WHERE id=N;"
```
然后换 Python 方案手动回复。

### 「回复」按钮未正确点击
- `inspectCommentActions` 通过 `normalize(textContent) === "回复"` 匹配，但若该文本包含空格/不可见字符会失败
- 对策：Python 方案用 `get_by_role("button", name="回复")` 或 JS 遍历匹配
- 若找不到"回复"按钮，使用 scrollTo/aggressive scroll 把评论翻到可视区域

### 发送后 API 静默失败（2026-06-21 实测）
**这是最严重的坑**：脚本点击"发送"按钮后直接返回 `status: "replied"` 并记录 `reply_count=1`，但不做任何验证。

```javascript
// reply-flow.mjs line 338-352
await sendButton.click();
await page.waitForTimeout(1000);
logReplyFilterDebug("reply treated as successful immediately after clicking send", {...});
return { ...result, status: "replied" };
```

如果 Douyin 的 API 返回了错误（反垃圾/限流/登录过期/内容被拦截），脚本完全没有感知。

**对策**：每次发送后用 `page.evaluate("document.body.innerText")` 检查刚发的文字是否出现在页面上。如果没出现则是假成功，需要用 `UPDATE comments SET reply_count=0 WHERE id=N;` 重置数据库后重试。

### 遮罩层拦截点击
选择作品后会弹出一个侧边抽屉面板，其背景 `<div class="douyin-creator-interactive-sidesheet-mask">` 会拦截所有点击。Playwright 报错：
```
<div aria-hidden="true" class="douyin-creator-interactive-sidesheet-mask"></div>
subtree intercepts pointer events
```

**对策**：所有作品卡片的点击加 `force=True`。

### 数据库标记伪回复
SQLite 数据库在 `auto-reply/data/douyin-creator.db`，表结构：
```sql
CREATE TABLE comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  work_title TEXT NOT NULL,
  username TEXT NOT NULL,
  comment_text TEXT NOT NULL,
  reply_message TEXT,
  comment_time TEXT NOT NULL DEFAULT '2026-03-03',
  reply_count INTEGER NOT NULL DEFAULT 0,
  UNIQUE(work_title, username, comment_text)
);
```

`reply_count > 0` 时脚本跳过不处理。清除方法：
```bash
sqlite3 auto-reply/data/douyin-creator.db "UPDATE comments SET reply_count=0 WHERE id=N;"
```

### 评论搜索不到（被新评论压下去）
当导出评论后过了一段时间才发送，目标评论可能被新评论压到列表底部。脚本的 `aggressivelyAdvanceCommentScroll` 滚动策略不一定能翻到。
- 已发表的视频中，评论按"最新发布"排序，旧评论可能不显示
- 对策：选评论少的视频做测试，或导出后立即发送
- 如果在回复阶段找不到目标评论，换一个评论较少的视频重试

### 同一用户在多条视频下发表相同评论
道观听雨在三条视频下发表了相同评论"话说可不可以把红楼梦喂进去…"。export 时会匹配到不同的视频，但回复时需确认选中了正确的视频。选择评论数最少的视频成功率最高。

### 视频标题匹配必须精确（2026-06-21 新发现）
`export-douyin-comments.mjs` 用 `title.includes(keyword)` 匹配。如果关键词太短会匹配多个视频：

```
Error: Title matched multiple works, please refine the work title.
Matches: 百万字ai小说工具新功能----ai润色..., 故事坞——一键百万字小说工具...
```

**解决**：用视频标题中唯一的关键词组合。比如 `"百万字ai小说工具新功能"` 而不是 `"百万字"`。

查看所有作品列表（故意用不存在的关键词会显示匹配项）：
```bash
node src/export-douyin-comments.mjs --profile ~/.hermes/chrome-profile "不存在的关键词" 2>&1 | grep "Matches:"
```

### 验证回复成功的新方法（2026-06-21 新发现）
回复成功后，页面上该评论下方会出现 **"查看X条回复"** 文字。用 `vision_analyze` 截图可直接确认。

比搜索回复文案更可靠，因为：
- 回复文案可能被截断或换行
- "查看X条回复" 是固定 UI 元素，不会变化

### Chrome 配置文件损坏修复
频繁 kill Chrome 进程会导致 `~/.hermes/chrome-profile/` 配置文件损坏。症状：`launch_persistent_context` 失败，exitCode=21，日志显示 `gracefully close start → kill → will force kill → process did exit: exitCode=21`。
**修复**：
```bash
taskkill //F //IM chrome.exe
rm -f ~/.hermes/chrome-profile/Singleton*
# 如果还不行，删掉整个配置文件（需重新登录）
rm -rf ~/.hermes/chrome-profile/
```
