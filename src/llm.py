"""LLM 客户端，兼容 OpenAI 格式。"""
import json
import time
from typing import Any

from openai import OpenAI

from src.config import get_config


class LLMClient:
    """OpenAI 兼容的 LLM 客户端封装。"""

    def __init__(self):
        cfg = get_config().ai
        self.client = OpenAI(
            api_key=cfg.get("api_key"),
            base_url=cfg.get("base_url"),
            timeout=120,
            max_retries=2,
        )
        self.model = cfg.get("model", "deepseek-v4-flash")
        self.temperature = cfg.get("temperature", 0.7)
        self.max_tokens = cfg.get("max_tokens", 4096)

    def chat(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        retries: int = 2,
    ) -> str:
        """单次对话调用。"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": self.max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        last_error: Exception | None = None
        for attempt in range(retries + 1):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                return resp.choices[0].message.content or ""
            except Exception as e:
                last_error = e
                if attempt < retries:
                    time.sleep(2 ** attempt)
                continue
        raise RuntimeError(f"LLM 调用失败（重试 {retries} 次）: {last_error}")

    def chat_json(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float | None = None,
    ) -> dict[str, Any]:
        """以 JSON 模式调用并解析结果。"""
        raw = self.chat(prompt, system=system, temperature=temperature, json_mode=True)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM 返回非 JSON 内容: {raw[:200]}") from e
