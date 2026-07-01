"""FastAPI 前端服务。"""
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from src.config import get_config, load_config, save_config
from src.database import query_all, rows_to_dicts, execute, init_db


class NoCacheStaticFiles(StaticFiles):
    """禁用浏览器缓存的静态文件服务，避免前端更新后客户端仍使用旧版本。"""

    def file_response(self, full_path: str, stat_result, scope: Scope, status_code: int = 200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response


app = FastAPI(title="抖音创作者工具包")
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", NoCacheStaticFiles(directory=FRONTEND_DIR), name="static")


async def _run_subprocess(script_path: Path, *args) -> dict:
    """异步后台调用脚本，避免长时间任务阻塞 Web 服务事件循环。

    将 stdout/stderr 重定向到临时文件而非 PIPE，避免 Windows 上 Playwright
    启动 GUI 浏览器时因 PIPE 句柄导致冲突。
    """
    import tempfile
    stdout_fd, stdout_path = tempfile.mkstemp(suffix=".log", prefix="export_stdout_")
    stderr_fd, stderr_path = tempfile.mkstemp(suffix=".log", prefix="export_stderr_")
    proc = None
    try:
        with os.fdopen(stdout_fd, "w", encoding="utf-8", errors="replace") as so, \
             os.fdopen(stderr_fd, "w", encoding="utf-8", errors="replace") as se:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, str(script_path), *args,
                stdout=so,
                stderr=se,
            )
            try:
                await asyncio.wait_for(proc.wait(), timeout=300)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return {"success": False, "error": "任务超时（超过5分钟）"}

        with open(stdout_path, "r", encoding="utf-8", errors="replace") as f:
            stdout_text = f.read()[-1000:]
        with open(stderr_path, "r", encoding="utf-8", errors="replace") as f:
            stderr_text = f.read()[-500:]

        return {
            "success": proc.returncode == 0,
            "stdout": stdout_text,
            "stderr": stderr_text,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        try:
            os.remove(stdout_path)
        except Exception:
            pass
        try:
            os.remove(stderr_path)
        except Exception:
            pass


@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/stats")
def stats():
    """视频统计数据。"""
    videos = rows_to_dicts(query_all("SELECT * FROM video_stats ORDER BY timestamp DESC LIMIT 100"))
    total_plays = sum(v.get("plays", 0) or 0 for v in videos)
    return {
        "count": len(videos),
        "total_plays": total_plays,
        "videos": videos,
    }


@app.get("/api/analysis")
def account_analysis():
    """账号数据分析结果。"""
    rows = query_all("SELECT * FROM account_analysis ORDER BY analyzed_at DESC LIMIT 1")
    if not rows:
        return {"count": 0, "analysis": None}
    import json
    row = dict(rows[0])
    for key in ["top_keywords", "top_video_titles", "content_pillars", "improvement_suggestions"]:
        try:
            row[key] = json.loads(row.get(key) or "[]")
        except Exception:
            row[key] = []
    return {"count": 1, "analysis": row}


@app.get("/api/comments")
def comments():
    """评论数据。"""
    rows = rows_to_dicts(query_all("SELECT * FROM comments ORDER BY created_at DESC LIMIT 100"))
    return {"count": len(rows), "comments": rows}


@app.get("/api/trending")
def trending():
    """爆款视频数据。"""
    rows = rows_to_dicts(query_all("SELECT * FROM trending_videos ORDER BY likes DESC LIMIT 100"))
    for row in rows:
        try:
            row["hashtags"] = json.loads(row.get("hashtags", "[]") or "[]")
        except Exception:
            row["hashtags"] = []
    return {"count": len(rows), "videos": rows}


@app.get("/api/ideas")
def ideas():
    """选题建议。"""
    rows = rows_to_dicts(query_all("SELECT * FROM content_ideas ORDER BY generated_at DESC LIMIT 100"))
    return {"count": len(rows), "ideas": rows}


@app.post("/api/run/export")
async def run_export():
    """触发数据导出。"""
    script = Path(__file__).resolve().parent.parent / "modules" / "01-data-export" / "src" / "douyin_hourly.py"
    return await _run_subprocess(script)


@app.post("/api/run/trending")
async def run_trending():
    """触发爆款采集。"""
    script = Path(__file__).resolve().parent.parent / "modules" / "03-trending-collector" / "src" / "run_trending.py"
    return await _run_subprocess(script)


@app.post("/api/run/advise")
async def run_advise():
    """触发素材分析。"""
    script = Path(__file__).resolve().parent.parent / "modules" / "04-content-advisor" / "src" / "advisor.py"
    return await _run_subprocess(script)


# 项目根目录，用于调用 main.py
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAIN_SCRIPT = PROJECT_ROOT / "main.py"


@app.post("/api/comments/export")
async def export_comments_api(body: dict = None):
    """导出评论（从抖音创作者中心）。在独立子进程中运行 Playwright，避免在 asyncio loop 中调用 Sync API。"""
    work_title = (body or {}).get("work_title", "") if body else ""
    result = await _run_subprocess(MAIN_SCRIPT, "reply-export", "--work-title", work_title)
    if result["success"]:
        # 从 stdout 提取导出数量
        import re
        match = re.search(r"(?:已导出|已保存|成功导出)\s*(\d+)\s*条|exported\s+(\d+)", result.get("stdout", ""))
        count = int(match.group(1) or match.group(2) or 0) if match else 0
        return {"success": True, "count": count, "message": f"已导出 {count} 条评论"}
    return result


_generate_replies_module = None


def _load_generate_replies_module():
    """动态加载评论生成模块（兼容数字开头的目录名），结果缓存。"""
    global _generate_replies_module
    if _generate_replies_module is not None:
        return _generate_replies_module

    import importlib.util
    path = Path(__file__).resolve().parent.parent / "modules" / "02-comment-reply" / "src" / "generate_replies.py"
    name = "generate_replies_module"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    _generate_replies_module = mod
    return mod


@app.post("/api/comments/generate/{comment_id}")
async def generate_single_reply(comment_id: int):
    """为单条评论生成回复文案，结合视频与账号上下文。"""
    from src.llm import LLMClient

    gen = _load_generate_replies_module()

    rows = query_all("SELECT id, work_title, comment_text FROM comments WHERE id = ?", (comment_id,))
    if not rows:
        return {"success": False, "error": "评论不存在"}

    cfg = get_config().comment_reply
    llm = LLMClient()

    comment_text = rows[0]["comment_text"]
    work_title = rows[0]["work_title"] or ""

    sentiment = gen.classify_comment(llm, comment_text)
    account_ctx = gen._get_account_context()
    video_ctx = gen._get_video_context(work_title)
    reply = gen.generate_reply(llm, comment_text, sentiment, work_title, cfg, account_ctx, video_ctx)

    execute("UPDATE comments SET reply_message = ?, sentiment = ? WHERE id = ?",
            (reply, sentiment, comment_id))

    return {"success": True, "reply": reply, "sentiment": sentiment}


@app.post("/api/comments/generate-all")
async def generate_all_replies(body: dict = None):
    """批量生成所有未回复评论的回复文案。"""
    work_title = (body or {}).get("work_title", "") if body else ""
    script = Path(__file__).resolve().parent.parent / "modules" / "02-comment-reply" / "src" / "generate_replies.py"
    args = ["--work-title", work_title]
    result = await _run_subprocess(script, *args)
    if result["success"]:
        import re
        match = re.search(r"已生成\s*(\d+)\s*条|生成\s*(\d+)\s*条", result.get("stdout", ""))
        count = int(match.group(1) or match.group(2) or 0) if match else 0
        return {"success": True, "count": count, "message": f"已生成 {count} 条回复文案"}
    return result


@app.get("/api/config/prompt")
def get_custom_prompt():
    """获取当前评论回复自定义提示词。"""
    cfg = get_config().comment_reply
    return {
        "success": True,
        "custom_prompt": cfg.get("custom_prompt", ""),
        "placeholders": ["persona", "product_info", "comment", "sentiment", "work_title", "video_context", "account_keywords"],
    }


@app.post("/api/config/prompt")
async def save_custom_prompt(body: dict):
    """保存评论回复自定义提示词到 config.yaml。"""
    from src.config import CONFIG_PATH
    new_prompt = (body.get("custom_prompt") or "").strip()
    # 重新加载原始 YAML，避免覆盖其他字段
    import yaml
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if "comment_reply" not in data:
        data["comment_reply"] = {}
    data["comment_reply"]["custom_prompt"] = new_prompt
    save_config(data)
    return {"success": True, "message": "提示词已保存"}


@app.post("/api/comments/reply/{comment_id}")
async def reply_single_comment(comment_id: int):
    """发送单条评论回复。在独立子进程中运行 Playwright，避免在 asyncio loop 中调用 Sync API。"""
    rows = query_all("SELECT id, work_title, username, comment_text, reply_message FROM comments WHERE id = ?", (comment_id,))
    if not rows:
        return {"success": False, "error": "评论不存在"}

    row = rows[0]
    if not row.get("reply_message"):
        return {"success": False, "error": "回复文案为空，请先生成回复"}

    work_title = row["work_title"] or ""
    result = await _run_subprocess(MAIN_SCRIPT, "reply-send", "--work-title", work_title, "--max", "1")
    if result["success"]:
        execute("UPDATE comments SET reply_count = 1 WHERE id = ?", (comment_id,))
        return {"success": True, "message": "回复发送成功"}
    return result


@app.post("/api/comments/reply-all")
async def reply_all_comments(body: dict = None):
    """一键回复所有未回复评论。在独立子进程中运行 Playwright，避免在 asyncio loop 中调用 Sync API。"""
    work_title = (body or {}).get("work_title", "") if body else ""
    result = await _run_subprocess(MAIN_SCRIPT, "reply-all", "--work-title", work_title, "--max", "50")
    if result["success"]:
        import re
        match = re.search(r"成功回复\s*(\d+)\s*条|成功发送\s*(\d+)\s*条|sent\s+(\d+)", result.get("stdout", ""))
        count = int(match.group(1) or match.group(2) or match.group(3) or 0) if match else 0
        return {"success": True, "count": count, "message": f"成功回复 {count} 条评论"}
    return result


@app.post("/api/reset")
async def reset_all_data():
    """清空所有数据表（保留表结构）。"""
    import sqlite3
    tables = [
        "video_stats",
        "account_stats",
        "account_analysis",
        "trending_videos",
        "comments",
        "content_ideas",
    ]
    try:
        # 先确保所有表都存在（兼容旧数据库）
        init_db()
        for table in tables:
            try:
                execute(f"DELETE FROM {table}")
            except sqlite3.OperationalError:
                pass
        return {"success": True, "message": "已清空所有数据"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def main():
    load_config()
    init_db()
    cfg = get_config().web
    import uvicorn
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=cfg.get("port", 8080))


if __name__ == "__main__":
    main()
