"""抖音爆款视频真实采集（按关键词搜索）。

核心流程：
1. 从账号分析结果读取内容关键词，作为搜索词；
2. 用 Playwright 打开抖音搜索页，复用已有 Chrome 登录态；
3. 监听搜索接口的 XHR 响应，解析视频列表、播放量、点赞、评论、分享、话题标签；
4. 滚动加载更多，直到满足数量或没有新数据；
5. 按 video_id 去重后返回标准化视频数据。

关于验证码：
- 抖音搜索页对自动化访问风控严格，首次/长时间未使用可能触发 3D 验证码；
- 脚本检测到验证码页会自动暂停，并在控制台提示你手动完成验证；
- 验证完成后点击「继续」或等待脚本自动检测页面恢复，采集会继续执行。

同时保留创作者中心热榜作为兜底（--use-hot）。
"""
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from src.config import get_config
from src.database import query_all


# ─── 通用工具 ─────────────────────────────────────────────────────────────


def _format_count(value) -> int:
    """把可能是字符串或数字的播放量/点赞等转成整数。"""
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        s = value.strip().lower()
        try:
            if s.endswith("w"):
                return int(float(s[:-1]) * 10000)
            if s.endswith("k"):
                return int(float(s[:-1]) * 1000)
            return int(re.sub(r"[^0-9]", "", s) or 0)
        except Exception:
            return 0
    return 0


def launch_browser(headless: bool = False):
    """启动 Chrome，复用登录状态。"""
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


# ─── 创作者中心热榜采集（默认方案） ───────────────────────────────────────


BILLBOARD_API = "https://creator.douyin.com/web/api/creator/material/center/billboard/"


def _build_billboard_url(billboard_type: int = 1, billboard_tag: int = 0,
                         order_key: int = 1, time_filter: int = 1,
                         limit: int = 20) -> str:
    """构建创作者中心热榜接口 URL。"""
    params = {
        "billboard_type": billboard_type,
        "billboard_tag": billboard_tag,
        "order_key": order_key,
        "time_filter": time_filter,
        "limit": limit,
        "aweme_limit": limit,
    }
    return BILLBOARD_API + "?" + "&".join(f"{k}={v}" for k, v in params.items())


def _parse_billboard_item(item: dict) -> dict | None:
    """把创作者中心热榜接口返回的 item 转成标准视频字典。"""
    if not isinstance(item, dict):
        return None

    item_id = item.get("item_id") or item.get("aweme_id")
    if not item_id:
        return None

    title = (item.get("title") or "").strip()
    author = item.get("author_name") or "未知作者"
    keywords = item.get("key_words") or []
    if not isinstance(keywords, list):
        keywords = []

    return {
        "video_id": str(item_id),
        "title": title[:200] if title else f"视频_{item_id}",
        "author": author,
        "author_id": "",
        "plays": _format_count(item.get("play_count")),
        "likes": _format_count(item.get("like_count")),
        "comments": _format_count(item.get("comment_count")),
        "shares": _format_count(item.get("share_count")),
        "hashtags": keywords,
        "description": title,
        "music": "",
        "duration": int((item.get("duration") or 0) / 1000),
        "category": "hot",
        "reason": f"热榜热度分: {item.get('hot_score', 0)}",
        "is_analyzed": 0,
        "hot_score": item.get("hot_score", 0),
        "cover_url": (item.get("cover") or {}).get("url_list", [""])[0] if isinstance(item.get("cover"), dict) else "",
    }


def collect_trending_from_creator(limit: int = 20, headless: bool = False) -> list[dict]:
    """通过创作者中心素材中心热榜接口采集爆款视频。"""
    pw, browser, page = launch_browser(headless=headless)
    try:
        # 打开创作者中心首页，确保登录态 cookie 有效
        page.goto("https://creator.douyin.com/creator-micro/home",
                  wait_until="domcontentloaded", timeout=60000)
        time.sleep(3)

        # 通过页面 fetch 调用热榜接口（复用页面登录态和签名）
        url = _build_billboard_url(limit=limit)
        result = page.evaluate(
            """async (apiUrl) => {
                const resp = await fetch(apiUrl, { credentials: 'include' });
                return await resp.json();
            }""",
            url,
        )

        status_code = result.get("status_code")
        if status_code != 0:
            raise RuntimeError(f"热榜接口返回异常: {result.get('status_msg', status_code)}")

        item_list = result.get("item_list", [])
        if not isinstance(item_list, list):
            raise RuntimeError("热榜接口未返回 item_list")

        videos = []
        seen = set()
        for item in item_list:
            v = _parse_billboard_item(item)
            if v and v["video_id"] not in seen:
                seen.add(v["video_id"])
                videos.append(v)

        print(f"🔥 创作者中心热榜共采集到 {len(videos)} 条视频")
        return videos
    finally:
        browser.close()
        pw.stop()



# ─── 关键词搜索采集 ─────────────────────────────────────────────────────────


def _parse_search_response(response_json: dict) -> list[dict]:
    """解析抖音搜索接口返回的 JSON，提取视频数据。"""
    videos = []
    if not isinstance(response_json, dict):
        return videos

    data_list = response_json.get("data") or []
    if not isinstance(data_list, list):
        return videos

    for item in data_list:
        if not isinstance(item, dict):
            continue
        aweme = item.get("aweme_info") or item
        if not isinstance(aweme, dict):
            continue

        aweme_id = aweme.get("aweme_id") or aweme.get("awemeId")
        if not aweme_id:
            continue

        desc = (aweme.get("desc") or "").strip()
        author_info = aweme.get("author") or {}
        author = (
            author_info.get("nickname")
            or author_info.get("unique_id")
            or author_info.get("sec_uid")
            or "未知作者"
        )

        stats = aweme.get("statistics") or {}
        plays = _format_count(stats.get("play_count"))
        likes = _format_count(stats.get("digg_count"))
        comments = _format_count(stats.get("comment_count"))
        shares = _format_count(stats.get("share_count"))

        if plays == 0:
            video_info = aweme.get("video") or {}
            plays = _format_count(video_info.get("play_count") or video_info.get("view_count"))

        text_extra = aweme.get("text_extra") or []
        keywords = []
        if isinstance(text_extra, list):
            for te in text_extra:
                if isinstance(te, dict):
                    tag = te.get("hashtag_name") or te.get("tag_name")
                    if tag:
                        keywords.append(str(tag).lstrip("#"))

        videos.append({
            "video_id": str(aweme_id),
            "title": desc[:200] if desc else f"视频_{aweme_id}",
            "author": author,
            "author_id": author_info.get("sec_uid", ""),
            "plays": plays,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "hashtags": keywords,
            "description": desc,
            "music": (aweme.get("music") or {}).get("title", ""),
            "duration": 0,
            "category": "search",
            "reason": "",
            "is_analyzed": 0,
        })

    return videos


def _wait_for_captcha(page, keyword: str, timeout: int = 600) -> bool:
    """检测并等待用户手动完成验证码。

    返回 True 表示页面已恢复正常，False 表示超时仍未恢复。
    """
    start = time.time()
    check_interval = 3
    last_prompt = 0

    while time.time() - start < timeout:
        try:
            title = page.title()
            url = page.url
            is_captcha = "验证码" in title or "verify" in url.lower() or "captcha" in url.lower()
            if not is_captcha:
                # 再检查一次页面内容，防止标题没变但内容还是验证码
                html = page.content()[:5000]
                is_captcha = "TTGCaptcha" in html or "验证码中间页" in html

            if not is_captcha:
                return True

            elapsed = int(time.time() - start)
            if elapsed - last_prompt >= 10:
                print(f"\n  ⏸️ 关键词「{keyword}」触发抖音验证码")
                print(f"     请在打开的浏览器窗口中手动完成验证（滑动/点击/旋转等）。")
                print(f"     完成后页面会自动刷新，脚本将自动继续。已等待 {elapsed}s / {timeout}s")
                last_prompt = elapsed
        except Exception:
            pass
        time.sleep(check_interval)

    return False


def collect_trending_by_search(keywords: list[str], max_per_keyword: int = 10,
                               headless: bool = False) -> list[dict]:
    """通过抖音搜索页按关键词采集视频。

    注意：抖音搜索页风控严格，容易触发 3D 验证码。运行时会自动打开浏览器，
    如果遇到验证码请手动完成验证，完成后脚本会继续执行。
    """
    from playwright.sync_api import TimeoutError as PWTimeoutError

    if not keywords:
        keywords = get_keywords_from_analysis()
    if not keywords:
        keywords = ["AI工具", "效率", "副业", "抖音运营", "短视频运营"]
        print(f"⚠️ 无法从账号分析获取关键词，使用默认词: {keywords}")

    pw, browser, page = launch_browser(headless=headless)
    all_videos = []
    seen_ids = set()

    try:
        # 先访问首页获取基础 cookie
        print("🌐 正在打开抖音首页...")
        page.goto("https://www.douyin.com/", wait_until="domcontentloaded", timeout=60000)
        time.sleep(2)

        for keyword in keywords:
            print(f"\n🔍 正在搜索关键词: {keyword}")
            keyword_videos = []
            collected = 0

            def handle_response(response):
                try:
                    url = response.url
                    if "/aweme/v1/web/general/search/single/" not in url and \
                            "/aweme/v1/web/search/single/" not in url:
                        return
                    if response.status != 200:
                        return
                    body = response.json()
                    parsed = _parse_search_response(body)
                    nonlocal collected
                    for v in parsed:
                        if v["video_id"] not in seen_ids:
                            seen_ids.add(v["video_id"])
                            v["keyword"] = keyword
                            keyword_videos.append(v)
                            collected += 1
                except Exception:
                    pass

            page.on("response", handle_response)

            encoded_keyword = urllib.parse.quote(keyword)
            search_url = f"https://www.douyin.com/search/{encoded_keyword}?type=video"
            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            except PWTimeoutError:
                pass

            # 验证码检测与等待
            ok = _wait_for_captcha(page, keyword, timeout=600)
            if not ok:
                print(f"  ❌ 关键词「{keyword}」验证码等待超时，跳过该关键词")
                page.remove_listener("response", handle_response)
                continue

            print(f"  ▶️ 页面已恢复，继续采集...")
            time.sleep(4)

            scrolls = 0
            while collected < max_per_keyword and scrolls < 8:
                before = collected
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                time.sleep(2.5)
                if collected == before:
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(2.5)
                    if collected == before:
                        break
                scrolls += 1

            page.remove_listener("response", handle_response)

            if len(keyword_videos) > max_per_keyword:
                keyword_videos = keyword_videos[:max_per_keyword]
            print(f"  ✅ 关键词 '{keyword}' 采集到 {len(keyword_videos)} 条视频")
            all_videos.extend(keyword_videos)
            time.sleep(3)

    finally:
        browser.close()
        pw.stop()

    print(f"\n📊 搜索采集共 {len(all_videos)} 条爆款视频")
    return all_videos


# ─── 统一入口 ─────────────────────────────────────────────────────────────


def get_keywords_from_analysis() -> list[str]:
    """从账号分析结果中获取关键词。"""
    rows = query_all("SELECT top_keywords FROM account_analysis ORDER BY analyzed_at DESC LIMIT 1")
    if not rows or not rows[0]["top_keywords"]:
        return []
    try:
        keywords = json.loads(rows[0]["top_keywords"])
        return keywords if isinstance(keywords, list) else []
    except Exception:
        return []


def collect_trending(keywords: list = None, max_per_keyword: int = 10,
                     use_search: bool = True, headless: bool = False) -> list[dict]:
    """采集爆款视频统一入口。

    默认使用关键词搜索（按账号分析出的关键词），遇到验证码会暂停等待手动验证。
    如果指定 use_search=False，则回退到创作者中心热榜。
    """
    if use_search:
        if keywords is None:
            keywords = get_keywords_from_analysis()
        return collect_trending_by_search(keywords, max_per_keyword, headless)

    # 兜底：创作者中心热榜
    limit = max(max_per_keyword * 2, 20)
    return collect_trending_from_creator(limit=limit, headless=headless)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="抖音爆款视频采集")
    parser.add_argument("--keywords", nargs="+", help="搜索关键词列表（仅搜索模式有效）")
    parser.add_argument("--max", type=int, default=10, help="每个关键词/热榜最多采集多少条")
    parser.add_argument("--use-search", action="store_true", help="使用搜索页采集（可能遇到验证码）")
    parser.add_argument("--headless", action="store_true", help="无头模式")
    args = parser.parse_args()

    videos = collect_trending(
        keywords=args.keywords,
        max_per_keyword=args.max,
        use_search=args.use_search,
        headless=args.headless,
    )
    print(f"🎉 本次共采集 {len(videos)} 条视频数据")


if __name__ == "__main__":
    main()
