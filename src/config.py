"""统一配置加载模块。"""
import os
from pathlib import Path
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


def _expand(value: Any) -> Any:
    """递归展开路径和环境变量。"""
    if isinstance(value, str):
        if value.startswith("${") and value.endswith("}"):
            env_name = value[2:-1]
            return os.environ.get(env_name, "")
        if value.startswith("~/"):
            return os.path.expanduser(value)
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand(v) for v in value]
    return value


class Config:
    """基于 dict 的扁平化配置访问器。"""

    def __init__(self, data: dict):
        self._data = _expand(data)

    def get(self, key_path: str, default: Any = None) -> Any:
        """通过点号路径获取配置，如 ai.model。"""
        parts = key_path.split(".")
        node = self._data
        for part in parts:
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return default
        return node

    @property
    def ai(self) -> dict:
        return self._data.get("ai", {})

    @property
    def database(self) -> dict:
        return self._data.get("database", {})

    @property
    def chrome(self) -> dict:
        return self._data.get("chrome", {})

    @property
    def douyin(self) -> dict:
        return self._data.get("douyin", {})

    @property
    def trending(self) -> dict:
        return self._data.get("trending", {})

    @property
    def comment_reply(self) -> dict:
        return self._data.get("comment_reply", {})

    @property
    def content_advisor(self) -> dict:
        return self._data.get("content_advisor", {})

    @property
    def web(self) -> dict:
        return self._data.get("web", {})

    @property
    def telegram(self) -> dict:
        return self._data.get("telegram", {})


_config: Config | None = None


def load_config(path: Path | str | None = None) -> Config:
    """加载配置文件。"""
    global _config
    target = Path(path) if path else CONFIG_PATH
    if not target.exists():
        raise FileNotFoundError(f"配置文件不存在: {target}")
    with open(target, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    _config = Config(data)
    return _config


def save_config(data: dict, path: Path | str | None = None) -> None:
    """保存配置到 YAML 文件，并刷新内存缓存。"""
    global _config
    target = Path(path) if path else CONFIG_PATH
    with open(target, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    _config = Config(_expand(data))


def get_config() -> Config:
    """获取已加载的配置。"""
    if _config is None:
        return load_config()
    return _config
