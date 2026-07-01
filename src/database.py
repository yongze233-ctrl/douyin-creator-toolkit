"""SQLite 数据库连接与基础操作。"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from src.config import get_config


def get_db_path() -> Path:
    """获取数据库路径，支持相对项目根目录。"""
    cfg_path = get_config().database.get("path", "data/douyin-stats.db")
    path = Path(cfg_path)
    if not path.is_absolute():
        from src.config import PROJECT_ROOT
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_connection():
    """获取数据库连接上下文。"""
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """执行 schema.sql 初始化数据库表，并兼容 schema 升级。"""
    from src.config import PROJECT_ROOT
    schema_path = PROJECT_ROOT / "data" / "schema.sql"
    if not schema_path.exists():
        raise FileNotFoundError(f"数据库 schema 不存在: {schema_path}")
    with schema_path.open("r", encoding="utf-8") as f:
        sql = f.read()
    with get_connection() as conn:
        conn.executescript(sql)
        # 兼容旧表：补充后续新增的字段
        _ensure_column(conn, "trending_videos", "transcript", "TEXT")
        _ensure_column(conn, "trending_videos", "shares", "INTEGER")
        _ensure_column(conn, "trending_videos", "author_id", "TEXT")
        _ensure_column(conn, "trending_videos", "reason", "TEXT")
        _ensure_column(conn, "trending_videos", "is_analyzed", "INTEGER DEFAULT 0")
        conn.commit()


def _ensure_column(conn, table: str, column: str, dtype: str) -> None:
    """如果表不存在该字段则添加。"""
    try:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {dtype}")
    except sqlite3.OperationalError:
        pass


def execute(sql: str, params: tuple | list | None = None) -> None:
    """执行写操作。"""
    with get_connection() as conn:
        conn.execute(sql, params or ())
        conn.commit()


def query_one(sql: str, params: tuple | list | None = None) -> sqlite3.Row | None:
    """查询单条。"""
    with get_connection() as conn:
        cur = conn.execute(sql, params or ())
        return cur.fetchone()


def query_all(sql: str, params: tuple | list | None = None) -> list[sqlite3.Row]:
    """查询多条。"""
    with get_connection() as conn:
        cur = conn.execute(sql, params or ())
        return cur.fetchall()


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    """把 sqlite3.Row 列表转为 dict 列表。"""
    return [dict(row) for row in rows]
