-- ============================================================
-- 抖音创作者工具包 · 数据库表结构
-- ============================================================

-- 视频统计数据（来自 douyin_hourly.py）
CREATE TABLE IF NOT EXISTS video_stats (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   DATETIME,              -- 抓取时间
    title       TEXT,                  -- 视频标题
    publish_date TEXT,                 -- 发布时间
    plays       INTEGER,               -- 播放量
    avg_duration_sec INTEGER,          -- 平均播放时长(秒)
    ctr         REAL,                  -- 5s完播率 (%)
    finish_rate REAL,                  -- 完播率 (%)
    likes       INTEGER,               -- 点赞
    comments    INTEGER,               -- 评论
    shares      INTEGER,               -- 分享
    favorites   INTEGER,               -- 收藏
    danmaku     INTEGER,               -- 弹幕
    status      TEXT,                  -- 审核状态
    profile_visits INTEGER,            -- 主页访问量
    follower_gain INTEGER,             -- 粉丝增量
    ctrcov      REAL                   -- 封面点击率 (%)
);

-- 账号统计（粉丝数据）
CREATE TABLE IF NOT EXISTS account_stats (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp    DATETIME,
    total_fans   INTEGER,              -- 总粉丝数
    today_new_fans INTEGER,            -- 今日新增粉丝
    total_following INTEGER,           -- 关注数
    total_likes  INTEGER               -- 获赞总数
);

-- 账号数据分析结果（导出数据时自动生成）
CREATE TABLE IF NOT EXISTS account_analysis (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    analyzed_at      DATETIME DEFAULT CURRENT_TIMESTAMP,  -- 分析时间
    total_videos     INTEGER,           -- 分析视频数
    avg_plays       REAL,              -- 平均播放
    avg_likes       REAL,              -- 平均点赞
    avg_finish_rate REAL,              -- 平均完播率
    avg_ctr5s       REAL,              -- 平均5s完播率
    top_keywords     TEXT,              -- 内容关键词 (JSON数组)
    content_summary  TEXT,              -- 内容总结
    top_video_titles TEXT              -- 表现最好的视频标题 (JSON数组)
);

-- 评论数据（来自评论导出）
CREATE TABLE IF NOT EXISTS comments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    work_title   TEXT NOT NULL,         -- 所属视频标题
    username     TEXT NOT NULL,         -- 评论用户
    comment_text TEXT NOT NULL,         -- 评论内容
    reply_message TEXT,                 -- AI生成的回复文案
    comment_time TEXT NOT NULL DEFAULT '',
    reply_count  INTEGER NOT NULL DEFAULT 0,  -- 已回复次数
    sentiment    TEXT,                  -- 情感分类 (praise/question/complain/promotion/other)
    is_read      INTEGER DEFAULT 0,    -- 是否已读
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(work_title, username, comment_text)
);

-- 爆款视频记录（来自热门采集模块）
CREATE TABLE IF NOT EXISTS trending_videos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id     TEXT UNIQUE,           -- 抖音视频ID
    title        TEXT,                  -- 标题
    author       TEXT,                  -- 作者
    author_id    TEXT,                  -- 作者ID
    plays        INTEGER,               -- 播放量
    likes        INTEGER,               -- 点赞
    comments     INTEGER,               -- 评论
    shares       INTEGER,               -- 分享
    hashtags     TEXT,                  -- 话题标签 (JSON数组)
    description  TEXT,                  -- 视频描述
    music        TEXT,                  -- 背景音乐
    duration     INTEGER,               -- 视频时长(秒)
    transcript   TEXT,                  -- 视频文案（ASR 或手动导入）
    collected_at DATETIME DEFAULT CURRENT_TIMESTAMP,  -- 采集时间
    category     TEXT,                  -- 分类
    reason       TEXT,                  -- 上热门原因
    is_analyzed  INTEGER DEFAULT 0     -- 是否已分析
);

-- 内容选题建议（来自AI建议模块）
CREATE TABLE IF NOT EXISTS content_ideas (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    generated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    topic        TEXT,                  -- 选题主题
    reason       TEXT,                  -- 推荐理由
    source_data  TEXT,                  -- 数据来源 (JSON, 参考的热门视频ID列表)
    script_outline TEXT,                -- 脚本大纲
    target_audience TEXT,               -- 目标受众
    estimated_hot_score REAL,           -- 预估热度评分
    status       TEXT DEFAULT 'pending', -- pending/draft/published/abandoned
    notes        TEXT                   -- 备注
);
