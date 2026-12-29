"""可选 AI 摘要：调用本地 Ollama 或任意 OpenAI 兼容接口（BYOK）。

默认关闭（AI_SUMMARY_ENABLED=False）。只有显式开启并配置后才联网。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from . import config


def summarize(text: str) -> str:
    """把某天转录总结成要点 + 待办。

    优先使用 OpenAI 兼容接口（含 BYOK），否则回退到本地 Ollama。
    未配置时抛 RuntimeError。
    """
    if not text.strip():
        raise ValueError("文本为空，无需摘要")

    system = (
        "你是一个简洁的日记助手。把用户的一天语音记录总结成：\n"
        "1) 3 条以内要点\n2) 待办事项（如有）\n"
        "用中文，语言精炼。"
    )
    if config.OPENAI_BASE_URL and config.OPENAI_API_KEY:
        return _openai_chat(system, text)
    if config.OLLAMA_BASE_URL:
        return _ollama_chat(system, text)
    raise RuntimeError("未配置 AI：请设置 OPENAI_BASE_URL/API_KEY 或本地 Ollama")


def _openai_chat(system: str, user: str) -> str:
    payload = {
        "model": config.OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    req = urllib.request.Request(
        f"{config.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.OPENAI_API_KEY}",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


def _ollama_chat(system: str, user: str) -> str:
    payload = {
        "model": config.OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
    }
    req = urllib.request.Request(
        f"{config.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8"))
        return data["message"]["content"].strip()
    except urllib.error.URLError as e:
        raise RuntimeError(f"无法连接 Ollama：{e}") from e
