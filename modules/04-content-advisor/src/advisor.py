"""AI 素材分析与选题建议模块。"""
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

# 兼容数字开头的模块目录，用 importlib 加载同级 prompts.py
_module_dir = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("prompts", _module_dir / "prompts.py")
_prompts = importlib.util.module_from_spec(_spec)
sys.modules["prompts"] = _prompts
_spec.loader.exec_module(_prompts)
SYSTEM_CONTENT_EXPERT = _prompts.SYSTEM_CONTENT_EXPERT
idea_generation_prompt = _prompts.idea_generation_prompt
script_outline_prompt = _prompts.script_outline_prompt
trend_summary_prompt = _prompts.trend_summary_prompt

sys.path.insert(0, str(_module_dir.parents[2]))
from src.config import get_config
from src.database import execute, query_all, rows_to_dicts
from src.llm import LLMClient


class ContentAdvisor:
    """基于爆款文案和自身数据生成选题建议。"""

    def __init__(self):
        self.cfg = get_config().content_advisor
        self.llm = LLMClient()
        self.output_dir = Path(self.cfg.get("output_dir"))
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _get_trending_transcripts(self, top_n: int | None = None) -> list[dict]:
        """从 trending_videos 表读取已提取文案的爆款视频。"""
        n = top_n or self.cfg.get("top_n_trending", 10)
        rows = query_all(
            """
            SELECT video_id, title, description, transcript,
                   plays, likes, comments, shares, hashtags, author
            FROM trending_videos
            WHERE transcript IS NOT NULL AND transcript != ''
            ORDER BY likes DESC
            LIMIT ?
            """,
            (n,),
        )
        return rows_to_dicts(rows)

    def _get_own_recent_videos(self, limit: int = 10) -> list[dict]:
        """读取本账号近期视频数据。"""
        rows = query_all(
            """
            SELECT title, plays, finish_rate, ctr, likes, comments, shares
            FROM video_stats
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (limit,),
        )
        return rows_to_dicts(rows)

    def analyze_trends(self, transcripts: list[dict], own_videos: list[dict] | None = None) -> str:
        """Step 1: 总结趋势。"""
        if not transcripts:
            raise ValueError("没有可用的爆款文案，请先运行爆款采集和文案提取")
        prompt = trend_summary_prompt(transcripts, own_videos)
        return self.llm.chat(prompt, system=SYSTEM_CONTENT_EXPERT)

    def generate_ideas(
        self,
        trend_summary: str,
        persona: str,
        own_videos: list[dict] | None = None,
        n_ideas: int | None = None,
    ) -> list[dict]:
        """Step 2: 生成选题。"""
        n = n_ideas or self.cfg.get("ideas_per_run", 3)
        prompt = idea_generation_prompt(trend_summary, persona, own_videos, n)
        result = self.llm.chat_json(prompt, system=SYSTEM_CONTENT_EXPERT, temperature=0.8)
        if isinstance(result, list):
            ideas = result
        elif isinstance(result, dict) and "ideas" in result:
            ideas = result["ideas"]
        else:
            ideas = [result]
        # 补全字段
        for idea in ideas:
            idea.setdefault("topic", "")
            idea.setdefault("reason", "")
            idea.setdefault("target_audience", "")
            idea.setdefault("estimated_hot_score", 0)
            idea.setdefault("hook", "")
            idea.setdefault("keywords", [])
        return ideas[:n]

    def generate_script(self, topic: str, hook: str, trend_summary: str) -> str:
        """Step 3: 生成单个选题脚本大纲。"""
        prompt = script_outline_prompt(topic, hook, trend_summary)
        return self.llm.chat(prompt, system=SYSTEM_CONTENT_EXPERT)

    def run(self, persona: str | None = None, dry_run: bool = False) -> dict:
        """运行完整分析流程并输出报告。"""
        persona = persona or get_config().comment_reply.get("persona", "抖音创作者")
        transcripts = self._get_trending_transcripts()
        own_videos = self._get_own_recent_videos()

        print(f"📊 读取到 {len(transcripts)} 条爆款文案，{len(own_videos)} 条本账号数据")

        trend_summary = self.analyze_trends(transcripts, own_videos)
        ideas = self.generate_ideas(trend_summary, persona, own_videos)

        # 为每个选题生成脚本
        for i, idea in enumerate(ideas, 1):
            hook = idea.get("hook") or idea.get("topic") or ""
            print(f"  📝 正在为选题 {i}/{len(ideas)} 生成脚本: {idea['topic'][:20]}...")
            outline = self.generate_script(idea["topic"], hook, trend_summary)
            if not outline or not outline.strip():
                print(f"    ⚠️ 选题 {i} 脚本为空，使用默认提示")
                outline = "（该选题脚本生成失败，请稍后重试或手动补充）"
            idea["script_outline"] = outline

        report = self._build_report(trend_summary, ideas)
        report_path = self.output_dir / f"advisor_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        report_path.write_text(report, encoding="utf-8")
        print(f"✅ 报告已保存: {report_path}")

        if not dry_run:
            self._save_to_db(ideas, [t["video_id"] for t in transcripts])

        return {
            "trend_summary": trend_summary,
            "ideas": ideas,
            "report_path": str(report_path),
        }

    def _build_report(self, trend_summary: str, ideas: list[dict]) -> str:
        """生成 Markdown 报告。"""
        lines = [
            f"# 抖音内容选题建议报告\n",
            f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n",
            "---\n",
            "## 一、爆款趋势总结\n",
            trend_summary,
            "\n---\n",
            f"## 二、推荐选题（共 {len(ideas)} 个）\n",
        ]
        for i, idea in enumerate(ideas, 1):
            lines.extend([
                f"### 选题 {i}：{idea['topic']}\n",
                f"- **预估热度**：{idea['estimated_hot_score']}/10\n",
                f"- **目标受众**：{idea['target_audience']}\n",
                f"- **推荐理由**：{idea['reason']}\n",
                f"- **前3秒钩子**：{idea['hook']}\n",
                f"- **推荐话题**：{', '.join(idea['keywords'])}\n",
                "\n#### 脚本大纲\n",
                idea["script_outline"],
                "\n---\n",
            ])
        return "\n".join(lines)

    def _save_to_db(self, ideas: list[dict], source_video_ids: list[str]) -> None:
        """保存选题到 content_ideas 表。"""
        for idea in ideas:
            execute(
                """
                INSERT INTO content_ideas
                (topic, reason, source_data, script_outline, target_audience,
                 estimated_hot_score, status, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    idea["topic"],
                    idea["reason"],
                    json.dumps({"source_video_ids": source_video_ids}, ensure_ascii=False),
                    idea["script_outline"],
                    idea["target_audience"],
                    idea["estimated_hot_score"],
                    "pending",
                    ",".join(idea["keywords"]),
                ),
            )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--persona", default="", help="账号定位/人设")
    parser.add_argument("--dry-run", action="store_true", help="不写入数据库")
    args = parser.parse_args()
    advisor = ContentAdvisor()
    advisor.run(persona=args.persona or None, dry_run=args.dry_run)
