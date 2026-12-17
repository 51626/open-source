"""模型层：Ollama /api/chat 直连（httpx），并在可用时提供 LangChain 适配。"""
from __future__ import annotations

import json
import os
from typing import Any

import httpx

from .config import DEFAULT_MODEL, DEFAULT_OLLAMA_BASE


def ollama_base() -> str:
    return os.environ.get("OLLAMA_BASE", DEFAULT_OLLAMA_BASE).rstrip("/")


def ollama_model() -> str:
    return os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL)


def ollama_available(timeout: float = 2.0) -> bool:
    try:
        r = httpx.get(f"{ollama_base()}/api/tags", timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False


def chat(messages: list[dict[str, Any]], *, tools: list[dict] | None = None, timeout: float = 120.0) -> dict:
    """调用 Ollama chat；返回 {'content','tool_calls','raw'}。

    失败时抛出异常，由上层降级为规则回答。
    """
    payload: dict[str, Any] = {
        "model": ollama_model(),
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0.2},
    }
    if tools:
        payload["tools"] = tools
    with httpx.Client(timeout=timeout) as client:
        r = client.post(f"{ollama_base()}/api/chat", json=payload)
        r.raise_for_status()
        data = r.json()
    msg = data.get("message", {})
    return {"content": msg.get("content", ""), "tool_calls": msg.get("tool_calls", []), "raw": data}


def langchain_chat(messages: list[dict[str, Any]]) -> str | None:
    """可选的 LangChain 适配；未安装 langchain 时返回 None。"""
    try:
        from langchain_ollama import ChatOllama  # type: ignore
    except Exception:
        return None
    try:
        llm = ChatOllama(model=ollama_model(), base_url=ollama_base(), temperature=0.2)
        resp = llm.invoke(messages)
        return getattr(resp, "content", None)
    except Exception:
        return None
