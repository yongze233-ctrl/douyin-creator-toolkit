"""基于 LLM 生成评论回复文案。

增强点：
1. 结合评论所属视频数据 + 账号整体分析结果生成回复，避免脱离上下文。
2. 支持用户在 config 或前端自定义提示词，覆盖默认生成逻辑。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.config import get_config
from src.database import execute, query_all, query_one
from src.llm import LLMClient


PROMPT_CLASSIFY = """请判断以下抖音评论的情感意图，只输出以下类别之一：
praise（表扬/支持）, question（提问）, complain（吐槽/负面）, promotion（带货/广告）, other（其他）。

评论："{text}"
情感类别："""


DEFAULT_PROMPT_REPLY = """你是抖音创作者，人设：{persona}。

当前回复的是视频《{work_title}》下的评论。该视频相关信息：
{video_context}

账号整体内容风格与关键词：{account_keywords}
产品信息（可选）：{product_info}

待回复评论："{comment}"
情感类别：{sentiment}

请生成一条自然、真诚、口语化的回复，要求：
1. 直接回应评论内容，不要答非所问
2. 结合视频主题和账号风格，让回复看起来是创作者本人写的
3. 简洁，不超过 30 字
4. 不要过度热情或营销感
5. 不要出现敏感词
6. 只输出回复文案，不要解释

回复："""


def classify_comment(llm: LLMClient, text: str) -> str:
    """情感分类。"""
    try:
        result = llm.chat(PROMPT_CLASSIFY.format(text=text)).strip().lower()
        valid = {"praise", "question", "complain", "promotion", "other"}
        return result if result in valid else "other"
    except Exception:
        return "other"


def _get_account_context() -> dict:
    """获取账号整体分析上下文。"""
    row = query_one(
        """
        SELECT top_keywords, content_summary, top_video_titles
        FROM account_analysis
        ORDER BY analyzed_at DESC
        LIMIT 1
        """
    )
    if not row:
        return {"keywords": "未获取到账号分析数据", "summary": "", "top_titles": []}

    try:
        keywords = json.loads(row["top_keywords"] or "[]")
    except Exception:
        keywords = []
    try:
        top_titles = json.loads(row["top_video_titles"] or "[]")
    except Exception:
        top_titles = []

    return {
        "keywords": ", ".join(keywords) if keywords else "暂无关键词",
        "summary": row["content_summary"] or "",
        "top_titles": top_titles,
    }


def _get_video_context(work_title: str) -> dict:
    """根据作品标题获取视频数据上下文。"""
    if not work_title:
        return {"found": False, "text": "未提供作品标题"}

    # 优先精确匹配，再模糊匹配
    row = query_one(
        "SELECT * FROM video_stats WHERE title = ? ORDER BY timestamp DESC LIMIT 1",
        (work_title,),
    )
    if not row:
        row = query_one(
            "SELECT * FROM video_stats WHERE title LIKE ? ORDER BY timestamp DESC LIMIT 1",
            (f"%{work_title}%",),
        )

    if not row:
        return {"found": False, "text": f"数据库中未找到视频《{work_title}》的详细数据"}

    parts = []
    title = row.get("title")
    if title:
        parts.append(f"标题：{title}")
    if row.get("plays"):
        parts.append(f"播放量：{row['plays']}")
    if row.get("likes"):
        parts.append(f"点赞：{row['likes']}")
    if row.get("comments"):
        parts.append(f"评论数：{row['comments']}")
    if row.get("shares"):
        parts.append(f"分享：{row['shares']}")
    if row.get("finish_rate"):
        parts.append(f"完播率：{row['finish_rate']}%")

    return {
        "found": True,
        "text": "；".join(parts) if parts else "暂无详细数据",
        "row": dict(row),
    }


def build_prompt(
    comment: str,
    sentiment: str,
    work_title: str,
    cfg: dict,
    account_ctx: dict | None = None,
    video_ctx: dict | None = None,
) -> str:
    """构建最终 prompt，支持用户自定义提示词。"""
    custom = (cfg.get("custom_prompt") or "").strip()

    if account_ctx is None:
        account_ctx = _get_account_context()
    if video_ctx is None:
        video_ctx = _get_video_context(work_title)

    video_context_text = video_ctx.get("text", "")
    account_keywords_text = account_ctx.get("keywords", "")
    if account_ctx.get("summary"):
        account_keywords_text += "；内容总结：" + account_ctx["summary"]

    placeholders = {
        "persona": cfg.get("persona", "一个认真做内容的抖音创作者"),
        "product_info": cfg.get("product_info") or "无",
        "comment": comment,
        "sentiment": sentiment,
        "work_title": work_title or "未指定作品",
        "video_context": video_context_text,
        "account_keywords": account_keywords_text,
    }

    if custom:
        try:
            return custom.format(**placeholders)
        except KeyError as e:
            # 如果用户写的占位符非法，回退到默认提示词并提示
            print(f"⚠️ 自定义提示词包含未知占位符 {e}，已使用默认提示词")

    return DEFAULT_PROMPT_REPLY.format(**placeholders)


def generate_reply(
    llm: LLMClient,
    comment: str,
    sentiment: str,
    work_title: str,
    cfg: dict,
    account_ctx: dict | None = None,
    video_ctx: dict | None = None,
) -> str:
    """生成单条回复。"""
    prompt = build_prompt(comment, sentiment, work_title, cfg, account_ctx, video_ctx)
    return llm.chat(prompt).strip().strip('"')


def fill_unreplied_comments(work_title: str = "", limit: int | None = None) -> int:
    """为数据库中未回复的评论生成回复文案。

    参数：
        work_title: 为空则处理所有未回复评论；否则只处理匹配该标题的评论。
        limit: 单批最大处理数量。
    """
    cfg = get_config().comment_reply
    llm = LLMClient()

    sql = """
        SELECT id, work_title, username, comment_text
        FROM comments
        WHERE (reply_count = 0 OR reply_count IS NULL)
          AND (reply_message IS NULL OR reply_message = '')
    """
    params: list = []
    if work_title:
        sql += " AND work_title LIKE ?"
        params.append(f"%{work_title}%")
    sql += " ORDER BY created_at DESC"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)

    rows = query_all(sql, tuple(params))
    print(f"📝 找到 {len(rows)} 条待回复评论")
    if not rows:
        return 0

    # 预加载账号上下文（全局复用）
    account_ctx = _get_account_context()

    count = 0
    current_work = None
    video_ctx = None

    for row in rows:
        # 同一作品的 video_context 复用，减少数据库查询
        if row["work_title"] != current_work:
            current_work = row["work_title"]
            video_ctx = _get_video_context(current_work or "")

        sentiment = classify_comment(llm, row["comment_text"])
        reply = generate_reply(
            llm,
            row["comment_text"],
            sentiment,
            current_work or "",
            cfg,
            account_ctx,
            video_ctx,
        )
        execute(
            "UPDATE comments SET reply_message = ?, sentiment = ? WHERE id = ?",
            (reply, sentiment, row["id"]),
        )
        count += 1
        print(f"  [{sentiment}] {row['comment_text'][:20]}... -> {reply[:20]}...")

    print(f"✅ 已生成 {count} 条回复文案")
    return count


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-title", default="", help="作品标题关键词（留空处理全部）")
    parser.add_argument("--limit", type=int, default=None, help="最多处理多少条")
    args = parser.parse_args()
    fill_unreplied_comments(args.work_title, args.limit)
