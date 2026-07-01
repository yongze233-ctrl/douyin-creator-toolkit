#!/usr/bin/env python3
"""
抖音每小时数据追踪 v3 - Windows 版
用 Playwright 替代 AppleScript 操控 Chrome，适配 Windows/macOS/Linux

使用方法：
  1. 安装依赖: pip install playwright openpyxl && playwright install chromium
  2. 确保已登录 creator.douyin.com
  3. python douyin_hourly_win.py

原版 (douyin_hourly.py) 仅支持 macOS，此版本支持全平台。
"""

import subprocess
import time
import sqlite3
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime
import sys
import glob as _glob

# 优先使用统一配置文件中的数据库路径
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
from src.config import get_config

_cfg_db_path = get_config().database.get("path", "data/douyin_stats.db")
_DB_PATH_OBJ = Path(_cfg_db_path)
if not _DB_PATH_OBJ.is_absolute():
    _DB_PATH_OBJ = PROJECT_ROOT / _DB_PATH_OBJ
_DB_PATH_OBJ.parent.mkdir(parents=True, exist_ok=True)

DB_PATH = str(_DB_PATH_OBJ)
LOG_PATH = os.path.expanduser("~/.hermes/logs/douyin_hourly.log")
ENV_PATH = os.path.expanduser("~/.hermes/.env")
_HOME = os.environ.get('HOME') or os.path.expanduser('~')
DOWNLOADS_DIR = os.path.join(_HOME, 'Downloads')

os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)


# ─── Playwright Chrome 控制 ─────────────────────────────────────────────

def _ensure_playwright():
    """确保 Playwright 可用，自动安装 chromium"""
    try:
        from playwright.sync_api import sync_playwright
        return sync_playwright
    except ImportError:
        log("📦 安装 playwright...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'playwright', '-q'])
        subprocess.check_call([sys.executable, '-m', 'playwright', 'install', 'chromium'])
        from playwright.sync_api import sync_playwright
        return sync_playwright


class DouyinChrome:
    """用 Playwright 控制 Chrome 连接已登录的抖音创作者中心"""

    def __init__(self):
        self._pw = None
        self._browser = None
        self._context = None
        self._page = None
        self._connected = False

    def connect(self):
        """启动新的 Chrome，用独立用户数据目录保持登录态"""
        pw_func = _ensure_playwright()

        user_data_dir = os.path.expanduser("~/.hermes/chrome-profile")
        os.makedirs(user_data_dir, exist_ok=True)

        self._pw = pw_func().start()
        self._browser = self._pw.chromium.launch_persistent_context(
            user_data_dir,
            headless=False,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-first-run',
                '--disable-features=ProcessSingleton',
                f'--download-default-directory={DOWNLOADS_DIR}',
            ],
            timeout=30000,
        )
        log("✅ Chrome 已启动")
        self._context = self._browser
        self._connected = True

    def get_page(self, url=None):
        """获取或创建 creator.douyin.com 页面"""
        # 先找已有标签
        for p in self._context.pages:
            if 'creator.douyin.com' in p.url:
                self._page = p
                p.bring_to_front()
                if url:
                    p.goto(url, wait_until='networkidle', timeout=60000)
                return p

        # 没有则新建
        target = url or 'https://creator.douyin.com/creator-micro/data-center/content'
        self._page = self._context.new_page()
        self._page.goto(target, wait_until='networkidle', timeout=60000)
        return self._page

    def run_js(self, js_code, timeout=15000):
        """在页面中执行 JavaScript"""
        if not self._page:
            raise RuntimeError("未连接页面，请先调用 get_page()")
        try:
            return self._page.evaluate(js_code)
        except Exception as e:
            log(f"⚠️ JS 执行失败: {e}")
            return None

    def wait_for_element(self, text_contains, timeout=30000):
        """等待包含指定文本的元素出现"""
        from playwright.sync_api import expect
        locator = self._page.get_by_text(text_contains, exact=False)
        try:
            locator.wait_for(state='visible', timeout=timeout)
            return locator
        except:
            return None

    def click_by_text(self, text, timeout=15000):
        """点击包含指定文本的按钮"""
        try:
            btn = self._page.get_by_text(text, exact=False)
            btn.wait_for(state='visible', timeout=timeout)
            btn.click(timeout=timeout)
            return True
        except Exception as e:
            log(f"⚠️ 点击 '{text}' 失败: {e}")
            return False

    def navigate(self, url):
        """导航到指定 URL"""
        if not self._page:
            self.get_page(url)
        else:
            self._page.goto(url, wait_until='networkidle', timeout=60000)

    def close(self):
        """关闭浏览器连接"""
        try:
            if self._context:
                self._context.close()
        except:
            pass
        try:
            if self._pw:
                self._pw.stop()
        except:
            pass


# ─── 原 AppleScript 函数替换 ──────────────────────────────────────────────

def _load_env_var(key):
    try:
        with open(ENV_PATH) as f:
            for line in f:
                line = line.strip()
                if line.startswith(key + "="):
                    return line.split("=", 1)[1].strip()
    except:
        pass
    return os.environ.get(key, "")


TELEGRAM_BOT_TOKEN = _load_env_var("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _load_env_var("TELEGRAM_HOME_CHANNEL") or "5422098786"


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        # Windows 子进程继承句柄可能导致偶发的 Bad file descriptor，
        # 单独捕获避免日志写入失败中断整个导出流程。
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
    except OSError as e:
        try:
            print(f"⚠️ 日志写入失败: {e}", flush=True)
        except Exception:
            pass


def send_telegram(text):
    if not TELEGRAM_BOT_TOKEN:
        log("ℹ️ 未配置 TELEGRAM_BOT_TOKEN，跳过 Telegram 推送")
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        data = urllib.parse.urlencode({
            "chat_id": TELEGRAM_CHAT_ID,
            "text": text,
            "parse_mode": "HTML"
        }).encode()
        req = urllib.request.Request(url, data=data)
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read())
            if result.get("ok"):
                log("✅ Telegram 消息发送成功")
            else:
                log(f"⚠️ Telegram 发送失败: {result}")
    except Exception as e:
        log(f"❌ Telegram 发送异常: {e}")


# ─── 核心采集流程（替代 AppleScript RPA） ────────────────────────────────

DY_CREATOR_URL = "https://creator.douyin.com/creator-micro/data-center/content"


def health_check(dc: DouyinChrome):
    """验证页面可访问"""
    try:
        result = dc.run_js("(function(){ return document.title; })()")
        if result:
            log(f"✅ 页面标题: {result[:60]}")
            return True, "ok"
        return False, "页面无响应"
    except Exception as e:
        return False, f"连接失败: {e}"


def reload_page(dc: DouyinChrome):
    """刷新抖音创作者中心页面"""
    try:
        dc.navigate(DY_CREATOR_URL)
        log("✅ 页面已刷新")
        return True
    except Exception as e:
        log(f"❌ 刷新失败: {e}")
        return False


def switch_to_list_tab(dc):
    """切换到投稿列表标签"""
    # 先试 exact match
    try:
        dc._page.get_by_text("投稿列表", exact=True).click(timeout=3000)
        log("切换投稿列表: switched")
        return True
    except:
        pass
    # 再试 contains
    try:
        dc._page.get_by_text("投稿列表", exact=False).first.click(timeout=3000)
        log("切换投稿列表: switched (contains)")
        return True
    except Exception as e:
        log(f"切换投稿列表: {e}")
        return False


def click_refresh_data(dc):
    """点击刷新数据按钮"""
    try:
        # 尝试找"刷新数据"按钮
        js = """
(function(){
    var btns = Array.from(document.querySelectorAll('button'));
    var found = btns.filter(function(b){
        var t = (b.innerText || '').trim();
        return t.charCodeAt(0)===21047 && t.charCodeAt(1)===26032 && t.charCodeAt(2)===25968 && t.charCodeAt(3)===25454;
    });
    if(found.length > 0) { found[0].click(); return 'refreshed'; }
    return 'refresh btn not found';
})()
"""
        result = dc.run_js(js)
        log(f"点击刷新数据: {result}")
        return str(result) == 'refreshed'
    except:
        return False


def click_export_button(dc):
    """点击导出数据按钮"""
    # 用 Playwright 的文本选择器优先
    try:
        btn = dc._page.get_by_role("button", name="导出数据").first
        btn.wait_for(state="visible", timeout=8000)
        btn.click()
        log("点击导出: clicked")
        return True
    except:
        pass
    # 兜底: JS 方式
    js = """
(function(){
    var btns = Array.from(document.querySelectorAll('button'));
    var exportBtns = btns.filter(function(b){
        var t = (b.innerText || '').trim();
        return t.charCodeAt(0)===23548 && t.charCodeAt(1)===20986 && t.charCodeAt(2)===25968 && t.charCodeAt(3)===25454;
    });
    if(exportBtns.length > 0) {
        exportBtns[0].click();
        return 'clicked:' + exportBtns.length;
    }
    return 'not found, total buttons:' + btns.length;
})()
"""
    result = dc.run_js(js)
    log(f"点击导出: {result}")
    return bool(result and str(result).startswith('clicked'))


def wait_for_download(dc, before_ts=None, timeout=40):
    """等待下载完成 - 用 Playwright 的 download 事件捕获"""
    if not dc._page:
        return None

    # 用 Playwright 监听下载事件
    try:
        with dc._page.expect_download(timeout=timeout * 1000) as download_info:
            # 如果还没点击导出，等点击触发下载
            pass
        download = download_info.value

        # 保存到目标目录
        os.makedirs(DOWNLOADS_DIR, exist_ok=True)
        suggested = download.suggested_filename or "作品列表.xlsx"
        target_path = os.path.join(DOWNLOADS_DIR, suggested)
        download.save_as(target_path)

        log(f"✅ 下载完成: {suggested}")
        return target_path
    except Exception as e:
        log(f"下载事件超时: {e}")
        return None


def parse_xlsx(filepath):
    """解析 Excel，返回所有视频数据"""
    try:
        import openpyxl
    except ImportError:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'openpyxl', '-q'])
        import openpyxl

    try:
        wb = openpyxl.load_workbook(filepath)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            log("❌ Excel 文件为空")
            return []

        headers = [str(h).strip() if h else '' for h in rows[0]]
        log(f"Excel 表头: {headers}")
        data_rows = [r for r in rows[1:] if any(r)]

        def col(keywords):
            for kw in keywords:
                for i, h in enumerate(headers):
                    if kw in h:
                        return i
            return None

        title_idx   = col(['作品名称', '名称', '标题']) or 0
        date_idx    = col(['发布时间', '时间']) or 1
        play_idx    = col(['播放量', '播放']) or 4
        finish_idx  = col(['完播率'])
        ctr5s_idx   = col(['5s完播'])
        ctrcov_idx  = col(['封面点击'])
        bounce_idx  = col(['2s跳出', '跳出'])
        dur_idx     = col(['平均播放时长', '时长'])
        status_idx  = col(['审核状态', '状态'])
        like_idx    = col(['点赞量', '点赞'])
        share_idx   = col(['分享量', '分享'])
        comment_idx = col(['评论量', '评论'])
        fav_idx     = col(['收藏量', '收藏'])
        profile_idx = col(['主页访问量', '主页访问'])
        follower_idx= col(['粉丝增量', '涨粉'])

        def safe_float(row, idx, default=0.0):
            if idx is None: return default
            try:
                v = row[idx]
                if v is None or str(v).strip() in ('-', '', 'None'): return default
                return float(str(v).replace('%', '').replace(',', '').strip())
            except:
                return default

        def safe_int(row, idx, default=0):
            return int(safe_float(row, idx, default))

        videos = []
        for row in data_rows:
            title    = str(row[title_idx]).strip() if row[title_idx] else 'Unknown'
            pub_date = str(row[date_idx]).strip() if row[date_idx] else ''
            plays    = safe_int(row, play_idx)
            ctr5s    = round(safe_float(row, ctr5s_idx) * 100, 2) if ctr5s_idx and safe_float(row, ctr5s_idx) < 1 else safe_float(row, ctr5s_idx)
            ctrcov   = round(safe_float(row, ctrcov_idx) * 100, 2) if ctrcov_idx and safe_float(row, ctrcov_idx) < 1 else safe_float(row, ctrcov_idx)
            bounce   = round(safe_float(row, bounce_idx) * 100, 2) if bounce_idx and safe_float(row, bounce_idx) < 1 else safe_float(row, bounce_idx)
            finish   = round(safe_float(row, finish_idx) * 100, 2) if finish_idx and safe_float(row, finish_idx) < 1 else safe_float(row, finish_idx)
            duration = round(safe_float(row, dur_idx), 1)
            likes    = safe_int(row, like_idx)
            shares   = safe_int(row, share_idx)
            comments = safe_int(row, comment_idx)
            favorites= safe_int(row, fav_idx)

            status   = str(row[status_idx]).strip() if status_idx is not None and row[status_idx] else ''
            profile_visits = safe_int(row, profile_idx)
            follower_gain  = safe_int(row, follower_idx)
            videos.append({
                'title': title, 'pub_date': pub_date, 'status': status,
                'plays': plays, 'ctr5s': ctr5s, 'ctrcov': ctrcov,
                'bounce': bounce, 'duration': duration, 'finish': finish,
                'likes': likes, 'shares': shares,
                'comments': comments, 'favorites': favorites,
                'profile_visits': profile_visits, 'follower_gain': follower_gain,
            })

        log(f"解析到 {len(videos)} 条视频")
        return videos

    except Exception as e:
        log(f"❌ 解析 Excel 失败: {e}")
        import traceback; traceback.print_exc()
        return []


def save_to_db(videos):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS video_stats (
            timestamp DATETIME,
            title TEXT,
            publish_date TEXT,
            plays INTEGER,
            avg_duration_sec INTEGER,
            ctr REAL,
            finish_rate REAL,
            likes INTEGER,
            comments INTEGER,
            shares INTEGER,
            favorites INTEGER,
            danmaku INTEGER,
            status TEXT,
            profile_visits INTEGER,
            follower_gain INTEGER
        )
    """)
    for col in ['status', 'profile_visits', 'follower_gain']:
        try:
            cursor.execute(f"ALTER TABLE video_stats ADD COLUMN {col} {'TEXT' if col == 'status' else 'INTEGER'}")
        except:
            pass
    # 每次导出前清空旧数据，避免不同账号/历史数据混用
    cursor.execute("DELETE FROM video_stats")
    log("🧹 已清空 video_stats 历史数据")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for v in videos:
        cursor.execute(
            "INSERT INTO video_stats (timestamp, title, publish_date, plays, avg_duration_sec, ctr, finish_rate, likes, comments, shares, favorites, danmaku, status, profile_visits, follower_gain) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now, v['title'], v['pub_date'],
             v['plays'], int(v['duration']), v['ctr5s'], v.get('finish', 0),
             v['likes'], v['comments'], v['shares'],
             v['favorites'], 0, v.get('status', ''),
             v.get('profile_visits', 0), v.get('follower_gain', 0))
        )
    conn.commit()
    conn.close()
    return len(videos)


def analyze_account():
    """
    使用 LLM 分析本账号数据，提取关键词、内容总结、受众画像、内容支柱和改进建议。
    在 save_to_db 之后调用，将分析结果存入 account_analysis 表。
    如果 LLM 调用失败，回退到本地规则提取。
    """
    import json
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 建表（兼容旧库，新增 LLM 字段）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS account_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analyzed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            total_videos INTEGER,
            avg_plays REAL,
            avg_likes REAL,
            avg_finish_rate REAL,
            avg_ctr5s REAL,
            top_keywords TEXT,
            content_summary TEXT,
            top_video_titles TEXT,
            audience TEXT,
            content_pillars TEXT,
            improvement_suggestions TEXT
        )
    """)
    for col in ['audience', 'content_pillars', 'improvement_suggestions']:
        try:
            cursor.execute(f"ALTER TABLE account_analysis ADD COLUMN {col} TEXT")
        except sqlite3.OperationalError:
            pass

    # 读取最新一批视频数据
    cursor.execute("""
        SELECT title, plays, likes, comments, shares, favorites, finish_rate, ctr,
               profile_visits, follower_gain, publish_date, status
        FROM video_stats ORDER BY timestamp DESC LIMIT 100
    """)
    rows = cursor.fetchall()
    if not rows:
        conn.close()
        return None

    videos = []
    for r in rows:
        videos.append({
            'title': r[0] or '',
            'plays': r[1] or 0,
            'likes': r[2] or 0,
            'comments': r[3] or 0,
            'shares': r[4] or 0,
            'favorites': r[5] or 0,
            'finish_rate': r[6] or 0,
            'ctr5s': r[7] or 0,
            'profile_visits': r[8] or 0,
            'follower_gain': r[9] or 0,
            'publish_date': r[10] or '',
            'status': r[11] or '',
        })

    total = len(videos)
    plays_list = [v['plays'] for v in videos]
    likes_list = [v['likes'] for v in videos]
    finish_list = [v['finish_rate'] for v in videos]
    ctr5s_list = [v['ctr5s'] for v in videos]

    avg_plays = sum(plays_list) / total if total else 0
    avg_likes = sum(likes_list) / total if total else 0
    avg_finish = sum(finish_list) / total if total else 0
    avg_ctr5s = sum(ctr5s_list) / total if total else 0

    # 播放量 Top5 / Bottom5
    sorted_by_plays = sorted(videos, key=lambda x: x['plays'], reverse=True)
    top5 = sorted_by_plays[:5]
    bottom5 = sorted_by_plays[-5:]

    def fmt_video(v):
        return (f"标题：{v['title']} | 播放：{v['plays']} | 点赞：{v['likes']} | "
                f"评论：{v['comments']} | 分享：{v['shares']} | 收藏：{v['favorites']} | "
                f"完播率：{v['finish_rate']:.1f}% | 5s完播：{v['ctr5s']:.1f}% | "
                f"主页访问：{v['profile_visits']} | 涨粉：{v['follower_gain']}")

    video_lines = "\n".join([fmt_video(v) for v in videos])
    top5_lines = "\n".join([fmt_video(v) for v in top5])
    bottom5_lines = "\n".join([fmt_video(v) for v in bottom5])

    system_prompt = """你是一名抖音内容策略专家。请根据账号近期视频数据，深度分析内容定位、关键词、受众画像、内容支柱和改进建议。
必须严格返回 JSON，不要输出任何额外文字。JSON 格式如下：
{
  "top_keywords": ["关键词1", "关键词2", ...最多10个],
  "content_summary": "用1-2句话总结账号内容定位和整体表现",
  "top_video_titles": ["表现最好的视频标题1", "标题2", ...最多5条],
  "audience": "目标受众画像（年龄/性别/兴趣/痛点）",
  "content_pillars": ["内容支柱1", "内容支柱2", ...3-5个],
  "improvement_suggestions": ["建议1", "建议2", ...3-5条]
}"""

    user_prompt = f"""请分析以下抖音账号数据：

账号总览：
- 视频总数：{total}
- 平均播放：{avg_plays:.0f}
- 平均点赞：{avg_likes:.0f}
- 平均完播率：{avg_finish:.1f}%
- 平均5s完播：{avg_ctr5s:.1f}%

全部视频数据（按导出顺序）：
{video_lines}

播放量 Top 5：
{top5_lines}

播放量 Bottom 5：
{bottom5_lines}

请输出 JSON。"""

    # 默认回退结果
    fallback = _fallback_analyze(videos, avg_plays, avg_likes, avg_finish)
    result = fallback.copy()

    try:
        from src.llm import LLMClient
        llm = LLMClient()
        resp = llm.chat_json(user_prompt, system=system_prompt, temperature=0.3)
        if isinstance(resp, dict):
            result['top_keywords'] = resp.get('top_keywords') or fallback['top_keywords']
            result['content_summary'] = resp.get('content_summary') or fallback['content_summary']
            result['top_video_titles'] = resp.get('top_video_titles') or fallback['top_video_titles']
            result['audience'] = resp.get('audience', '')
            result['content_pillars'] = resp.get('content_pillars', [])
            result['improvement_suggestions'] = resp.get('improvement_suggestions', [])
            log(f"🤖 LLM 账号分析完成，关键词：{result['top_keywords'][:5]}")
        else:
            log("⚠️ LLM 返回非 JSON，使用本地规则兜底")
    except Exception as e:
        log(f"⚠️ LLM 分析失败，使用本地规则兜底：{e}")

    # 入库（每次导出一新记录）
    cursor.execute(
        """INSERT INTO account_analysis
           (total_videos, avg_plays, avg_likes, avg_finish_rate, avg_ctr5s,
            top_keywords, content_summary, top_video_titles, audience,
            content_pillars, improvement_suggestions)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (total, avg_plays, avg_likes, avg_finish, avg_ctr5s,
         json.dumps(result['top_keywords'], ensure_ascii=False),
         result['content_summary'],
         json.dumps(result['top_video_titles'], ensure_ascii=False),
         result.get('audience', ''),
         json.dumps(result.get('content_pillars', []), ensure_ascii=False),
         json.dumps(result.get('improvement_suggestions', []), ensure_ascii=False))
    )
    conn.commit()
    conn.close()

    log(f"📊 账号分析完成：{total} 视频，平均播放 {avg_plays:.0f}，关键词 {result['top_keywords'][:5]}")
    return result['top_keywords']


def _fallback_analyze(videos, avg_plays, avg_likes, avg_finish):
    """本地规则兜底：从标题提取关键词并生成基础总结。"""
    import json
    stop_words = {"视频", "分享", "教程", "方法", "技巧", "讲解", "介绍", "展示", "体验",
                  "怎么", "如何", "什么", "为什么", "吗", "呢", "吧", "啊", "哦",
                  "自己", "一个", "这个", "那个", "可以", "没有", "什么"}

    keywords_count = {}
    for v in videos:
        title = v.get('title', '')
        if not title:
            continue
        parts = title.replace('｜', ' ').replace('|', ' ').replace('/', ' ').replace('·', ' ').split()
        for part in parts:
            part = part.strip()
            if not part:
                continue
            start = 0
            while start < len(part):
                is_cjk = ord(part[start]) >= 0x4e00 if start < len(part) else False
                if is_cjk:
                    end = start
                    while end < len(part) and ord(part[end]) >= 0x4e00:
                        end += 1
                    word = part[start:end]
                    if 2 <= len(word) <= 8 and word not in stop_words:
                        keywords_count[word] = keywords_count.get(word, 0) + 1
                    start = end
                else:
                    start += 1

    sorted_kw = sorted(keywords_count.items(), key=lambda x: -x[1])[:10]
    top_keywords = [k for k, _ in sorted_kw]

    indexed = sorted(videos, key=lambda x: x.get('plays', 0), reverse=True)
    top_video_titles = [v['title'] for v in indexed[:3] if v.get('title')]

    if top_keywords:
        kw_str = "、".join(top_keywords[:5])
        summary = f"账号内容主要集中在「{kw_str}」等主题，平均播放{avg_plays:.0f}，平均点赞{avg_likes:.0f}，平均完播率{avg_finish:.1f}%"
    else:
        summary = f"共{len(videos)}条视频，平均播放{avg_plays:.0f}，平均点赞{avg_likes:.0f}"

    return {
        'top_keywords': top_keywords,
        'content_summary': summary,
        'top_video_titles': top_video_titles,
        'audience': '',
        'content_pillars': [],
        'improvement_suggestions': [],
    }


def build_report(videos, total_inserted, now_str):
    public_videos = [v for v in videos if v.get('status', '') not in ('私密', '自见')]
    top3 = public_videos[:3]
    lines = [
        f"📊 <b>抖音数据更新</b>",
        f"🕐 {now_str}",
        f"✅ 共入库 <b>{total_inserted}</b> 条记录",
        "",
    ]
    for i, v in enumerate(top3, 1):
        title = v['title']
        if len(title) > 22:
            title = title[:22] + '…'
        lines.append(
            f"<b>{i}. {title}</b>\n"
            f"   📅 {v['pub_date']}\n"
            f"   ▶️ 播放 <b>{v['plays']:,}</b> | 封面点击 {v['ctrcov']}%\n"
            f"   ✅ 5s完播 {v['ctr5s']}% | 完播率 {v.get('finish', 'N/A')}% | 均时长 {v['duration']}s\n"
            f"   ❤️ 点赞 {v['likes']:,} | 💬 评论 {v['comments']:,} | 🔁 分享 {v['shares']:,}"
        )
        if i < len(top3):
            lines.append("")
    return "\n".join(lines)


def scrape_total_followers(dc: DouyinChrome):
    """导航到首页提取粉丝数"""
    try:
        dc.navigate("https://creator.douyin.com/creator-micro/home")
        time.sleep(6)  # 等待页面加载

        js = """
(function(){
    // 在首页各种可能的位置找粉丝数
    var texts = document.body.innerText;
    var match = texts.match(/粉丝[：: ]*([0-9,.]+[万w]?)/i);
    if(match) return {fans: match[1], bodyHead: texts.substring(0, 100)};

    // 找包含"粉丝"的元素
    var all = Array.from(document.querySelectorAll('*'));
    for(var i=0; i<all.length; i++) {
        var t = (all[i].innerText || '').trim();
        if(t.indexOf('粉丝') >= 0) {
            var m = t.match(/([0-9]+)/);
            if(m) return {fans: parseInt(m[1]), bodyHead: t.substring(0, 80)};
        }
    }
    return {fans: 0, bodyHead: texts.substring(0, 100)};
})()
"""
        raw = dc.run_js(js)
        if raw and isinstance(raw, dict):
            fans_val = raw.get('fans', 0)
            if isinstance(fans_val, str):
                if '万' in fans_val or 'w' in fans_val.lower():
                    fans_val = float(fans_val.replace('万', '').replace('w', '').replace(',', '')) * 10000
                else:
                    fans_val = float(fans_val.replace(',', ''))
            fans = int(fans_val)
            log(f"粉丝: {fans} | head={str(raw.get('bodyHead',''))[:80]}")
            return {'fans': fans}
    except Exception as e:
        log(f"粉丝抓取失败: {e}")
    return None


def save_account_stats(data):
    if not data:
        return
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS account_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME,
            total_fans INTEGER,
            today_new_fans INTEGER,
            total_following INTEGER,
            total_likes INTEGER
        )
    """)
    # 切换账号时避免粉丝数据混用
    cur.execute("DELETE FROM account_stats")
    log("🧹 已清空 account_stats 历史数据")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    current_fans = data['fans']

    today_start = datetime.now().strftime("%Y-%m-%d") + " 00:00:00"
    first_today = cur.execute(
        "SELECT total_fans FROM account_stats WHERE timestamp >= ? AND total_fans > 0 ORDER BY timestamp ASC LIMIT 1",
        (today_start,)
    ).fetchone()

    if first_today and first_today[0] > 0:
        today_new = current_fans - first_today[0]
    else:
        yesterday_end = datetime.now().strftime("%Y-%m-%d") + " 00:00:00"
        last_yesterday = cur.execute(
            "SELECT total_fans FROM account_stats WHERE timestamp < ? AND total_fans > 0 ORDER BY timestamp DESC LIMIT 1",
            (yesterday_end,)
        ).fetchone()
        if last_yesterday and last_yesterday[0] > 0:
            today_new = current_fans - last_yesterday[0]
        else:
            today_new = 0

    cur.execute(
        "INSERT INTO account_stats (timestamp, total_fans, today_new_fans, total_following, total_likes) VALUES (?, ?, ?, ?, ?)",
        (now, current_fans, today_new, 0, 0)
    )
    conn.commit()
    conn.close()
    log(f"💾 粉丝数据已入库: {current_fans} (+{today_new})")


# ─── 主流程 ─────────────────────────────────────────────────────────────

def main():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log("=" * 50)
    log(f"🚀 开始抓取抖音数据 - {now_str}")
    log(f"系统: {sys.platform} Downloads={DOWNLOADS_DIR}")

    # 并发锁
    lock_file = os.path.expanduser("~/.hermes/.douyin_scrape.lock")
    lock_fd = None
    try:
        import fcntl
        lock_fd = open(lock_file, 'w')
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("⚠️ 已有抓取进程在运行，跳过本次")
            send_telegram(f"⏭️ <b>跳过本次抓取</b>\n🕐 {now_str}\n上一个抓取进程尚未完成")
            return
    except ImportError:
        # Windows 没有 fcntl，用文件存在性做简单锁
        if os.path.exists(lock_file):
            try:
                mtime = os.path.getmtime(lock_file)
                if time.time() - mtime < 300:
                    log("⚠️ 已有抓取进程在运行（锁文件），跳过本次")
                    return
                # 锁文件超过 5 分钟，视为残留，强制删除
                os.remove(lock_file)
                log("🧹 已删除残留锁文件")
            except Exception as e:
                log(f"⚠️ 锁文件处理失败: {e}")
        try:
            lock_fd = open(lock_file, 'w')
            lock_fd.write(str(os.getpid()))
            lock_fd.flush()
        except Exception as e:
            log(f"⚠️ 锁文件创建失败: {e}，继续执行")

    try:
        # 连接 Chrome
        dc = DouyinChrome()
        log("🔄 启动 Chrome...")
        dc.connect()
        log("✅ Chrome 已启动")

        # 1. 导航到页面
        dc.get_page(DY_CREATOR_URL)
        log("✅ 已导航到抖音创作者中心")

        # 2. 健康检查
        ok, reason = health_check(dc)
        if not ok:
            send_telegram(f"❌ <b>抖音数据抓取失败</b>\n🕐 {now_str}\n{reason}")
            return

        # 3. 刷新页面
        log("等待页面加载 (10秒)...")
        time.sleep(10)

        # 4. 切换到投稿列表/投稿作品标签
        if not switch_to_list_tab(dc):
            log("⚠️ 切换投稿列表失败，尝试点'投稿作品'标签...")
            try:
                dc._page.get_by_text("投稿作品", exact=True).first.click(timeout=5000)
                time.sleep(3)
                log("✅ 已切换到投稿作品")
            except:
                pass
            time.sleep(3)
            switch_to_list_tab(dc)

        # 5. 点击"刷新数据"
        click_refresh_data(dc)
        time.sleep(4)

        # 6. 点击导出并等待下载
        log("等待页面加载完成...")
        time.sleep(5)

        log("点击导出并下载...")
        xlsx_path = None

        # 找到所有"导出数据"按钮，逐个试
        export_buttons = dc.run_js("""
        (function(){
            var btns = Array.from(document.querySelectorAll('button'));
            var result = [];
            for(var i=0; i<btns.length; i++) {
                var t = (btns[i].innerText || '').trim();
                if(t.charCodeAt(0)===23548 && t.charCodeAt(1)===20986 && t.charCodeAt(2)===25968 && t.charCodeAt(3)===25454) {
                    result.push(i);
                }
            }
            return result;
        })()
        """)
        log(f"找到 {len(export_buttons) if isinstance(export_buttons, list) else 0} 个导出按钮")

        # 逐个试点击
        for btn_idx in range(3):  # 最多试3次
            try:
                with dc._page.expect_download(timeout=20000) as download_info:
                    # 用 Playwright 定位器找导出按钮
                    btns = dc._page.get_by_role("button", name="导出数据")
                    count = btns.count()
                    if count > 0:
                        idx = min(btn_idx, count - 1)
                        btns.nth(idx).click(timeout=5000)
                        log(f"点击导出按钮 #{idx}")
                    else:
                        log("没有找到导出按钮")
                        break
                download = download_info.value
                os.makedirs(DOWNLOADS_DIR, exist_ok=True)
                suggested = download.suggested_filename or "作品列表.xlsx"
                xlsx_path = os.path.join(DOWNLOADS_DIR, suggested)
                download.save_as(xlsx_path)
                size = os.path.getsize(xlsx_path)
                log(f"✅ 下载完成: {suggested} ({size} bytes)")
                # 验证是真正的 xlsx
                with open(xlsx_path, 'rb') as f:
                    if f.read(2) == b'PK':
                        break  # 真Excel，搞定
                    else:
                        log("⚠️ 不是 Excel 文件，试下一个按钮")
                        os.remove(xlsx_path)
                        xlsx_path = None
            except Exception as e:
                log(f"下载尝试 #{btn_idx} 失败: {type(e).__name__}")
                time.sleep(3)

        if not xlsx_path:
            log("❌ 所有导出按钮都试过了，未获取到 Excel")

        if not xlsx_path:
            log("❌ 未获取到 Excel 文件，尝试从页面提取数据...")
            # 兜底：从页面文字解析
            try:
                body_text = dc._page.evaluate("document.body.innerText")
                import re
                # 找视频列表
                lines = body_text.split('\n')
                video_entries = []
                current = {}
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    # 检测视频标题行（通常是第一个非空行）
                    if line.startswith('播放量') or line.startswith('均值'):
                        continue
                # 简单起见，从"投稿表现"区域提取
                if '周期内投稿量' in body_text:
                    match = re.search(r'周期内投稿量\s*(\d+)', body_text)
                    if match:
                        total = int(match.group(1))
                        log(f"页面显示有 {total} 条投稿")
            except Exception as e:
                log(f"页面提取也失败: {e}")
            videos = []

        # 8. 解析数据
        if xlsx_path:
            videos = parse_xlsx(xlsx_path)
        if not videos:
            send_telegram(f"⚠️ <b>抖音数据解析失败</b>\n🕐 {now_str}\nExcel 解析失败")
            return

        # 9. 存入数据库
        inserted = save_to_db(videos)
        log(f"已入库 {inserted} 条")

        # 9.5 分析本账号数据，提取关键词
        try:
            top_kw = analyze_account()
            if top_kw:
                log(f"📊 提取到内容关键词: {top_kw[:5]}")
        except Exception as e:
            log(f"⚠️ 账号分析失败: {e}")

        # 10. 删除临时文件
        if xlsx_path:
            try:
                os.remove(xlsx_path)
                log(f"已删除临时文件: {os.path.basename(xlsx_path)}")
            except:
                pass

        # 11. Telegram 汇报
        report = build_report(videos, inserted, now_str)
        send_telegram(report)

        # 12. 抓取粉丝数据
        try:
            follower_data = scrape_total_followers(dc)
            if follower_data:
                save_account_stats(follower_data)
        except Exception as e:
            log(f"粉丝抓取跳过: {e}")

        log("✅ 完成")
    finally:
        try:
            lock_fd.close()
        except:
            pass
        try:
            os.remove(lock_file)
        except:
            pass


if __name__ == '__main__':
    main()
