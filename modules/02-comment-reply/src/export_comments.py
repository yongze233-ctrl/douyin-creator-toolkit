"""导出抖音创作者中心评论到数据库。"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.config import get_config
from src.database import execute


def launch_browser(headless: bool = False):
    """启动 Chrome。"""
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


def extract_comments_from_page(page, work_title: str) -> list[dict]:
    """通过 JS 提取当前页面可见的评论。

    抖音评论页使用动态哈希 CSS 类名（如 comment-content-text-JvmAKq），
    因此使用 class*= 前缀匹配，而不是写死完整类名或依赖 data-codex-comment-block。
    """
    js = """
    () => {
        const results = [];
        const seen = new Set();

        function findContainer(el) {
            let cur = el.parentElement;
            for (let i = 0; i < 12 && cur; i++) {
                if (cur.tagName === 'LI' || cur.tagName === 'DIV') {
                    const cls = cur.className || '';
                    // 跳过评论内容元素自身，避免把内容块误当成容器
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
            return el.closest('li, div');
        }

        // 策略 1：抖音创作者中心评论页当前结构（2024-06）
        const contentEls = Array.from(document.querySelectorAll('[class*="comment-content-text-"]'));
        console.log('评论内容元素数量:', contentEls.length);
        contentEls.forEach(el => {
            const container = findContainer(el);
            const usernameEl = container && container.querySelector('[class*="username-"]');
            const timeEl = container && container.querySelector('[class*="time-"]');
            const text = el.innerText.trim();
            if (!text) return;
            const key = text + '|' + (usernameEl ? usernameEl.innerText.trim() : '');
            if (seen.has(key)) return;
            seen.add(key);
            results.push({
                username: usernameEl ? usernameEl.innerText.trim() : '未知用户',
                comment_text: text,
                comment_time: timeEl ? timeEl.innerText.trim() : ''
            });
        });
        if (results.length > 0) return results;

        // 策略 2：兜底——按用户链接 + 相邻文本猜测
        const allLinks = Array.from(document.querySelectorAll('a'));
        allLinks.forEach(a => {
            const text = a.innerText.trim();
            if (text && a.href && a.href.includes('/user/')) {
                const container = a.closest('div, li');
                if (!container) return;
                const nextSpans = Array.from(container.querySelectorAll('span, p'));
                const content = nextSpans.map(s => s.innerText.trim()).find(t => t.length > 2 && t !== text);
                if (content) {
                    results.push({
                        username: text,
                        comment_text: content,
                        comment_time: ''
                    });
                }
            }
        });
        return results;
    }
    """
    comments = page.evaluate(js)
    print(f"🔍 页面共识别到 {len(comments)} 条可见评论")
    # 补充作品标题
    for c in comments:
        c["work_title"] = work_title
    return comments


def save_comments(comments: list[dict]) -> int:
    """保存评论到数据库，去重。"""
    count = 0
    for c in comments:
        if not c.get("comment_text"):
            continue
        try:
            execute(
                """
                INSERT INTO comments (work_title, username, comment_text, comment_time, reply_count)
                VALUES (?, ?, ?, ?, 0)
                ON CONFLICT(work_title, username, comment_text) DO NOTHING
                """,
                (
                    c.get("work_title", ""),
                    c.get("username", ""),
                    c.get("comment_text", ""),
                    c.get("comment_time", ""),
                ),
            )
            count += 1
        except Exception as e:
            print(f"⚠️ 保存评论失败: {e}")
    return count


def export_comments(work_title: str, headless: bool = False, auto_scroll: bool = True) -> int:
    """打开评论管理页，等待用户手动选择作品后提取评论。"""
    url = get_config().douyin.get("comment_url")

    pw, browser, page = launch_browser(headless=headless)
    try:
        page.goto(url, wait_until="networkidle", timeout=60000)
        if work_title:
            print(f"🌐 已打开评论管理页，请手动选择作品：{work_title}")
        else:
            print("🌐 已打开评论管理页，请手动选择作品（默认当前作品）")
        print("   10 秒后自动提取当前页面评论，请在选择作品后等待...")
        time.sleep(10)

        # 可选：自动滚动加载更多评论
        if auto_scroll:
            print("📜 正在滚动加载评论...")
            for _ in range(5):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                time.sleep(1.5)

        comments = extract_comments_from_page(page, work_title)
        count = save_comments(comments)
        print(f"✅ 已导出 {count} 条评论")
        return count
    finally:
        browser.close()
        pw.stop()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("work_title", help="作品标题（用于标记归属）")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--no-scroll", action="store_true", help="禁用自动滚动")
    args = parser.parse_args()
    export_comments(args.work_title, args.headless, not args.no_scroll)
