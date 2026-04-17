"""Преобразование OpenAI-формата в Anthropic Messages API (прокси без /v1/chat/completions)."""

from __future__ import annotations

import json
from typing import Any


def anthropic_messages_base_url(openai_base_url: str) -> str:
    """OPENAI_BASE_URL вида http://host:8787/v1 → http://host:8787 для клиента Anthropic."""
    u = (openai_base_url or "").strip().rstrip("/")
    if u.endswith("/v1"):
        return u[:-3]
    return u


def openai_messages_to_anthropic(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Сообщения как в OpenAI chat (system + user/assistant/tool) → system + messages для Anthropic."""
    system = ""
    rest: list[dict[str, Any]] = []
    i = 0
    while i < len(messages):
        m = messages[i]
        role = m.get("role")
        if role == "system":
            system = str(m.get("content") or "")
            i += 1
            continue
        if role == "tool":
            blocks: list[dict[str, Any]] = []
            while i < len(messages) and messages[i].get("role") == "tool":
                tm = messages[i]
                blocks.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": str(tm.get("tool_call_id") or ""),
                        "content": str(tm.get("content") or ""),
                    }
                )
                i += 1
            rest.append({"role": "user", "content": blocks})
            continue
        if role == "assistant":
            tcs = m.get("tool_calls") or []
            content = m.get("content")
            if tcs:
                parts: list[dict[str, Any]] = []
                if content:
                    parts.append({"type": "text", "text": str(content)})
                for tc in tcs:
                    fn = tc.get("function") or {}
                    name = str(fn.get("name") or "")
                    raw_args = fn.get("arguments") or "{}"
                    try:
                        inp = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                    except json.JSONDecodeError:
                        inp = {}
                    if not isinstance(inp, dict):
                        inp = {}
                    parts.append(
                        {
                            "type": "tool_use",
                            "id": str(tc.get("id") or ""),
                            "name": name,
                            "input": inp,
                        }
                    )
                rest.append({"role": "assistant", "content": parts})
            else:
                rest.append({"role": "assistant", "content": str(content or "")})
            i += 1
            continue
        if role == "user":
            rest.append({"role": "user", "content": str(m.get("content") or "")})
            i += 1
            continue
        i += 1
    return system, rest


def openai_tool_definitions_to_anthropic(defs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for t in defs:
        fn = t.get("function") or {}
        name = fn.get("name")
        if not name:
            continue
        out.append(
            {
                "name": str(name),
                "description": str(fn.get("description") or "")[:4096],
                "input_schema": fn.get("parameters") or {"type": "object", "properties": {}},
            }
        )
    return out


# ── Prompt-caching helpers (Anthropic) ────────────────────────────────────────
# Anthropic supports marking stable prefix blocks with ``cache_control``; the
# provider then reuses previously computed KV-cache for those blocks on the
# next request. For a tool-calling agent with a big system prompt + tool list,
# the two things that stay fixed across turns are (a) the system prompt and
# (b) the tool definitions. Marking only the LAST tool is enough — the cache
# breakpoint applies to everything up to and including that block.


def with_cached_system(system_text: str) -> list[dict[str, Any]]:
    """Wrap a system prompt string as Anthropic system-block list with cache_control.

    Returns ``[]`` for empty/whitespace input so callers can pass it through
    without the SDK complaining about an empty block.
    """
    if not system_text or not system_text.strip():
        return []
    return [
        {
            "type": "text",
            "text": system_text,
            "cache_control": {"type": "ephemeral"},
        }
    ]


def with_trailing_cache_control(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return a copy of ``tools`` with ``cache_control`` on the last entry.

    Leaves the input list untouched. If ``tools`` is empty, returns ``[]``.
    """
    if not tools:
        return []
    out = [dict(t) for t in tools]
    out[-1] = {**out[-1], "cache_control": {"type": "ephemeral"}}
    return out
