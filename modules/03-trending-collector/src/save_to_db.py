"""把手动导入的爆款视频数据写入 trending_videos 表。"""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from src.database import execute


def save_trending_videos(videos: list[dict]) -> int:
    """批量保存/更新爆款视频数据。"""
    count = 0
    for v in videos:
        execute(
            """
            INSERT INTO trending_videos
            (video_id, title, author, author_id, plays, likes, comments, shares,
             hashtags, description, music, duration, transcript, collected_at,
             category, reason, is_analyzed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(video_id) DO UPDATE SET
                title=excluded.title,
                author=excluded.author,
                author_id=excluded.author_id,
                plays=excluded.plays,
                likes=excluded.likes,
                comments=excluded.comments,
                shares=excluded.shares,
                hashtags=excluded.hashtags,
                description=excluded.description,
                music=excluded.music,
                duration=excluded.duration,
                transcript=excluded.transcript,
                collected_at=excluded.collected_at,
                category=excluded.category,
                reason=excluded.reason,
                is_analyzed=excluded.is_analyzed
            """,
            (
                v.get("video_id", ""),
                v.get("title", ""),
                v.get("author", ""),
                v.get("author_id", ""),
                v.get("plays", 0),
                v.get("likes", 0),
                v.get("comments", 0),
                v.get("shares", 0),
                json.dumps(v.get("hashtags", []), ensure_ascii=False),
                v.get("description", ""),
                v.get("music", ""),
                v.get("duration", 0),
                v.get("transcript", ""),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                v.get("category", "hot"),
                v.get("reason", ""),
                1 if v.get("transcript") else 0,
            ),
        )
        count += 1
    return count
