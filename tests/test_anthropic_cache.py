"""Tests for Anthropic prompt-cache helpers and their wiring into _chat_with_anthropic."""

from __future__ import annotations

from bot.utils.anthropic_compat import (
    with_cached_system,
    with_trailing_cache_control,
)


class TestWithCachedSystem:
    def test_wraps_text_with_cache_control(self) -> None:
        blocks = with_cached_system("You are a helpful assistant.")
        assert blocks == [
            {
                "type": "text",
                "text": "You are a helpful assistant.",
                "cache_control": {"type": "ephemeral"},
            }
        ]

    def test_empty_input_returns_empty_list(self) -> None:
        assert with_cached_system("") == []

    def test_whitespace_input_returns_empty_list(self) -> None:
        """Anthropic rejects whitespace-only system blocks; treat as 'no system'."""
        assert with_cached_system("   \n\t  ") == []


class TestWithTrailingCacheControl:
    def test_attaches_to_last_tool_only(self) -> None:
        tools = [
            {"name": "a", "description": "d1", "input_schema": {}},
            {"name": "b", "description": "d2", "input_schema": {}},
        ]
        out = with_trailing_cache_control(tools)
        assert "cache_control" not in out[0]
        assert out[-1]["cache_control"] == {"type": "ephemeral"}

    def test_does_not_mutate_input(self) -> None:
        tools = [{"name": "a", "description": "d", "input_schema": {}}]
        _ = with_trailing_cache_control(tools)
        assert "cache_control" not in tools[0], "input list must be untouched"

    def test_single_tool_gets_cache_control(self) -> None:
        tools = [{"name": "a", "description": "d", "input_schema": {}}]
        out = with_trailing_cache_control(tools)
        assert out[0]["cache_control"] == {"type": "ephemeral"}
        # Other keys preserved.
        assert out[0]["name"] == "a"

    def test_empty_list_stays_empty(self) -> None:
        assert with_trailing_cache_control([]) == []


class TestCacheUsageLogging:
    """_log_anthropic_cache_usage should only log when cache fields are populated."""

    def test_silent_when_usage_missing(self, caplog) -> None:
        from bot.services.ai_chat import _log_anthropic_cache_usage

        class _Resp:
            pass

        with caplog.at_level("DEBUG", logger="bot.services.ai_chat"):
            _log_anthropic_cache_usage(_Resp())
        assert not any("Anthropic cache" in r.message for r in caplog.records)

    def test_silent_when_no_cache_activity(self, caplog) -> None:
        from bot.services.ai_chat import _log_anthropic_cache_usage

        class _Usage:
            input_tokens = 100
            cache_creation_input_tokens = 0
            cache_read_input_tokens = 0

        class _Resp:
            usage = _Usage()

        with caplog.at_level("DEBUG", logger="bot.services.ai_chat"):
            _log_anthropic_cache_usage(_Resp())
        assert not any("Anthropic cache" in r.message for r in caplog.records)

    def test_logs_on_cache_write(self, caplog) -> None:
        from bot.services.ai_chat import _log_anthropic_cache_usage

        class _Usage:
            input_tokens = 100
            cache_creation_input_tokens = 2500
            cache_read_input_tokens = 0

        class _Resp:
            usage = _Usage()

        with caplog.at_level("DEBUG", logger="bot.services.ai_chat"):
            _log_anthropic_cache_usage(_Resp())
        assert any("Anthropic cache" in r.message for r in caplog.records)

    def test_logs_hit_ratio_on_cache_read(self, caplog) -> None:
        from bot.services.ai_chat import _log_anthropic_cache_usage

        class _Usage:
            input_tokens = 50
            cache_creation_input_tokens = 0
            cache_read_input_tokens = 2500

        class _Resp:
            usage = _Usage()

        with caplog.at_level("DEBUG", logger="bot.services.ai_chat"):
            _log_anthropic_cache_usage(_Resp())
        msgs = [r.message for r in caplog.records if "Anthropic cache" in r.message]
        assert msgs, "expected a cache log line"
        # hit ratio = read/(read+write) = 2500/2500 = 1.00
        assert "hit_ratio=1.00" in msgs[0]
