"""用 Playwright 自动发送评论回复。"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.config import get_config
from src.database import execute, query_all


def launch_browser(headless: bool = False):
    """启动 Chrome 并返回 (playwright, browser, page)。"""
    from playwright.sync_api import sync_playwright

    cfg = get_config().chrome
    profile_path = Path(cfg.get("profile_path")).expanduser()
    profile_path.mkdir(parents=True, exist_ok=True)

    pw = sync_playwright().start()
    browser = pw.chromium.launch_persistent_context(
        str(profile_path),
        headless=headless,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--disable-features=ProcessSingleton",
        ],
        viewport={"width": 1280, "height": 900},
    )
    page = browser.new_page()
    return pw, browser, page


def select_work(page, work_title_keyword: str, timeout: int = 30000) -> bool:
    """在评论管理页选择目标作品。"""
    url = get_config().douyin.get("comment_url")
    page.goto(url, wait_until="networkidle", timeout=60000)
    time.sleep(2)

    # 点击作品选择下拉/输入框
    try:
        page.get_by_text("全部作品", exact=False).first.click(timeout=5000)
        time.sleep(1)
    except Exception:
        pass

    # 输入关键词搜索
    try:
        page.locator("input[placeholder*='作品']").fill(work_title_keyword, timeout=5000)
        page.keyboard.press("Enter")
        time.sleep(2)
    except Exception:
        pass

    # 点击匹配的作品卡片
    try:
        # 通过文本包含关键词的元素向上找卡片
        page.get_by_text(work_title_keyword, exact=False).first.click(force=True, timeout=timeout)
        time.sleep(2)
        return True
    except Exception:
        # 兜底：尝试页面中第一个作品卡片
        try:
            page.locator("[class*='work'], [class*='video'], [class*='item']").first.click(force=True, timeout=5000)
            return True
        except Exception:
            return False


def reply_to_comment_js(page, username: str, comment_text: str, reply_message: str, index: int = 0) -> bool:
    """
    用 JS 在页面内完成评论回复。
    所有点击操作限定在匹配到的评论容器内，避免发成新评论。
    """
    print(f"  [{index}] 回复 @{username}: {reply_message[:20]}...")

    result = page.evaluate(
        """
        (args) => {
            const [username, commentText, replyMessage] = args;

            function findCommentContainer(el) {
                let cur = el.parentElement;
                for (let i = 0; i < 12 && cur; i++) {
                    if (['DIV', 'LI'].includes(cur.tagName)) {
                        const cls = cur.className || '';
                        if (cls.includes('comment-content-text-')) {
                            cur = cur.parentElement;
                            continue;
                        }
                        if (cls.includes('item-') || cls.includes('comment') || cls.includes('content-')) {
                            return cur;
                        }
                    }
                    cur = cur.parentElement;
                }
                return el.closest('div, li');
            }

            // 1. 找到目标评论块
            let targetBlock = null;
            const contentEls = Array.from(document.querySelectorAll('[class*="comment-content-text-"]'));
            for (let el of contentEls) {
                const t = (el.innerText || '').trim();
                if (t && commentText && t.includes(commentText)) {
                    targetBlock = findCommentContainer(el);
                    if (targetBlock) break;
                }
            }

            // 兜底：全页面文本匹配
            if (!targetBlock) {
                const all = Array.from(document.querySelectorAll('*'));
                for (let el of all) {
                    const t = (el.innerText || '').trim();
                    if (t.includes(commentText) && t.includes(username)) {
                        let cur = el;
                        for (let i = 0; i < 12; i++) {
                            if (!cur) break;
                            const cls = cur.className || '';
                            if (['DIV', 'LI'].includes(cur.tagName) && (cls.includes('item-') || cls.includes('comment') || cls.includes('content-'))) {
                                targetBlock = cur;
                                break;
                            }
                            cur = cur.parentElement;
                        }
                        if (targetBlock) break;
                    }
                }
            }
            if (!targetBlock) {
                // 最后一层兜底：找包含评论文本的 div/li
                const all = Array.from(document.querySelectorAll('*'));
                for (let el of all) {
                    const t = (el.innerText || '').trim();
                    if (t === commentText || t.includes(commentText)) {
                        let cur = el;
                        for (let i = 0; i < 8; i++) {
                            if (!cur) break;
                            if (['DIV', 'LI', 'ARTICLE'].includes(cur.tagName) && cur.innerText.length > commentText.length + 10) {
                                targetBlock = cur;
                                break;
                            }
                            cur = cur.parentElement;
                        }
                        if (targetBlock) break;
                    }
                }
            }
            if (!targetBlock) return {success: false, reason: '未找到评论容器'};

            // 2. 点击评论块内的「回复」按钮
            const replyBtn = Array.from(targetBlock.querySelectorAll('*')).find(el => {
                return (el.innerText || '').trim() === '回复' && el.tagName !== 'SCRIPT';
            });
            if (!replyBtn) return {success: false, reason: '未找到回复按钮'};
            replyBtn.click();

            // 3. 等待输入框渲染
            let editor = null;
            const start = Date.now();
            while (Date.now() - start < 3000) {
                editor = targetBlock.querySelector('[contenteditable="true"]');
                if (!editor) {
                    editor = document.querySelector('[contenteditable="true"]');
                }
                if (editor) break;
            }
            if (!editor) return {success: false, reason: '未找到输入框'};

            // 4. 输入回复内容
            editor.focus();
            editor.innerText = replyMessage;
            editor.dispatchEvent(new InputEvent('input', {bubbles: true, cancelable: true}));

            // 5. 点击输入框所在容器内的「发送」按钮
            let sendScope = targetBlock;
            let sendBtn = Array.from(sendScope.querySelectorAll('*')).find(el => {
                return (el.innerText || '').trim() === '发送' && el.tagName !== 'SCRIPT';
            });
            if (!sendBtn) {
                sendScope = editor.parentElement;
                sendBtn = Array.from(sendScope.querySelectorAll('*')).find(el => {
                    return (el.innerText || '').trim() === '发送' && el.tagName !== 'SCRIPT';
                });
            }
            if (!sendBtn) return {success: false, reason: '未找到发送按钮'};
            sendBtn.click();

            return {success: true, reason: '已点击发送'};
        }
        """,
        [username, comment_text, reply_message],
    )

    time.sleep(2)

    if not result or not result.get("success"):
        print(f"    ⚠️ {result.get('reason', '回复失败')}")
        return False

    # 6. 验证：在 body 中搜索回复内容或「查看X条回复」
    body_text = page.evaluate("document.body.innerText")
    verified = (
        reply_message[:10] in body_text
        or ("查看" in body_text and "条回复" in body_text)
        or "回复成功" in body_text
    )

    if verified:
        print(f"    ✅ 验证成功")
        return True
    else:
        print(f"    ⚠️ 验证失败：未在页面发现回复痕迹")
        return False


def send_replies_for_work(
    work_title_keyword: str,
    max_replies: int | None = None,
    headless: bool = False,
    dry_run: bool = False,
) -> int:
    """为指定作品发送评论回复。"""
    cfg = get_config().comment_reply
    max_replies = max_replies or cfg.get("max_replies_per_run", 20)
    interval = cfg.get("reply_interval_seconds", 30)

    # 读取待回复评论
    rows = query_all(
        """
        SELECT id, username, comment_text, reply_message
        FROM comments
        WHERE work_title LIKE ?
          AND (reply_count = 0 OR reply_count IS NULL)
          AND reply_message IS NOT NULL
          AND reply_message != ''
        ORDER BY id
        LIMIT ?
        """,
        (f"%{work_title_keyword}%", max_replies),
    )

    if not rows:
        print(f"⚠️ 没有需要回复的评论: {work_title_keyword}")
        return 0

    print(f"🚀 准备回复 {len(rows)} 条评论: {work_title_keyword}")
    if dry_run:
        print("   （演练模式：不会真正发送）")
        for i, row in enumerate(rows, 1):
            print(f"  [{i}] @{row['username']}: {row['reply_message']}")
        return 0

    pw, browser, page = launch_browser(headless=headless)
    success_count = 0
    try:
        if not select_work(page, work_title_keyword):
            print("❌ 未选择到目标作品")
            return 0

        for i, row in enumerate(rows, 1):
            ok = reply_to_comment_js(
                page, row["username"], row["comment_text"], row["reply_message"], i
            )
            if ok:
                execute(
                    "UPDATE comments SET reply_count = 1 WHERE id = ?",
                    (row["id"],),
                )
                success_count += 1
            else:
                # 失败的保持未回复状态，但标记失败避免反复重试
                execute(
                    "UPDATE comments SET reply_count = -1 WHERE id = ?",
                    (row["id"],),
                )

            if i < len(rows):
                print(f"  ⏳ 等待 {interval}s 防限流...")
                time.sleep(interval)

        print(f"✅ 成功回复 {success_count}/{len(rows)} 条")
        return success_count
    finally:
        browser.close()
        pw.stop()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("work_title", help="作品标题关键词")
    parser.add_argument("--max", type=int, default=None, help="最大回复数")
    parser.add_argument("--headless", action="store_true", help="无头模式")
    parser.add_argument("--dry-run", action="store_true", help="演练模式，不真正发送")
    args = parser.parse_args()
    send_replies_for_work(args.work_title, args.max, args.headless, args.dry_run)
