"""AI 素材分析 Prompt 模板。"""

SYSTEM_CONTENT_EXPERT = "你是一位资深的抖音内容策略专家，擅长拆解爆款短视频的文案结构、开头钩子、节奏设计和用户心理。"


def trend_summary_prompt(transcripts: list[dict], own_videos: list[dict] | None = None) -> str:
    """
    Step 1: 基于爆款文案总结趋势。

    transcripts: [{video_id, title, transcript, likes, comments, shares}]
    """
    blocks = []
    for i, item in enumerate(transcripts, 1):
        blocks.append(
            f"视频{i}:\n"
            f"标题：{item.get('title', '无标题')}\n"
            f"点赞：{item.get('likes', 0)}  评论：{item.get('comments', 0)}  分享：{item.get('shares', 0)}\n"
            f"文案：\n{item.get('transcript', '无文案')}\n"
        )
    own_block = ""
    if own_videos:
        own_block = "\n\n以下是我自己的账号视频数据（用于对比）：\n"
        for v in own_videos:
            own_block += (
                f"- 标题：{v.get('title', '')} | 播放：{v.get('plays', 0)} | "
                f"完播率：{v.get('finish_rate', 0)}% | 互动率：{v.get('ctr', 0)}%\n"
            )

    return (
        "请对以下爆款短视频文案进行深度拆解，并总结可复用的内容规律。\n\n"
        + "\n".join(blocks)
        + own_block
        + "\n\n请按以下结构输出：\n"
        "1. 内容趋势总结（3个方向，每个方向 2-3 句话）\n"
        "2. 高完播开头钩子 Top5（给出具体句式模板）\n"
        "3. 爆款文案常见结构（如：钩子→痛点→方案→引导）\n"
        "4. 目标受众情绪洞察（他们在焦虑什么、渴望什么）\n"
        "5. 可复用的金句/话术库（5-8条）\n"
    )


def idea_generation_prompt(
    trend_summary: str,
    persona: str,
    own_videos: list[dict] | None = None,
    n_ideas: int = 3,
) -> str:
    """Step 2: 基于趋势生成选题。"""
    own_block = ""
    if own_videos:
        own_block = "\n\n我近期视频表现：\n" + "\n".join(
            f"- {v.get('title', '')}（播放{v.get('plays', 0)}）" for v in own_videos
        )
    return (
        f"账号定位：{persona}\n\n"
        "以下是当前赛道爆款规律总结：\n"
        f"{trend_summary}\n"
        f"{own_block}\n\n"
        f"请基于以上规律，为这个账号生成 {n_ideas} 个爆款选题。\n"
        "每个选题请按 JSON 对象输出，整体是一个数组，字段如下：\n"
        "- topic: 选题标题（15字以内，抓眼球）\n"
        "- reason: 推荐理由（结合爆款规律，2-3句话）\n"
        "- target_audience: 目标受众\n"
        "- estimated_hot_score: 预估热度（1-10）\n"
        "- hook: 前3秒钩子文案\n"
        "- keywords: 推荐话题标签（数组）\n"
        "只输出 JSON 数组，不要任何额外说明。"
    )


def script_outline_prompt(topic: str, hook: str, trend_summary: str) -> str:
    """Step 3: 为单个选题生成脚本大纲。"""
    return (
        f"选题：{topic}\n"
        f"前3秒钩子：{hook}\n\n"
        "爆款规律参考：\n"
        f"{trend_summary}\n\n"
        "请为上述选题写一个 15-30 秒的短视频脚本大纲，按以下结构输出：\n"
        "1. 0-3s 钩子（具体文案）\n"
        "2. 3-10s 核心内容（分2-3段，每段给出画面建议）\n"
        "3. 10-15s 互动引导（具体文案 + 引导动作）\n"
        "4. 完整口播文案（口语化，适合直接念）\n"
        "5. 画面/剪辑建议\n"
        "6. 推荐背景音乐风格\n"
    )
