"""Unit tests for bot.services.ai_errors classification helpers."""

from __future__ import annotations

import logging

import pytest
from openai import (
    APIConnectionError as OpenAIConnectionError,
    APIError as OpenAIAPIError,
    APITimeoutError as OpenAITimeoutError,
    AuthenticationError as OpenAIAuthError,
    InternalServerError as OpenAIServerError,
    RateLimitError as OpenAIRateLimitError,
)

from bot.services import ai_errors


# ── Test doubles ──────────────────────────────────────────────────────────────
# Real openai exceptions require an httpx Request/Response to construct. For
# classification we only care about isinstance checks, so we subclass and bypass
# the heavy parent __init__ while keeping the type identity intact.


class _StubAuth(OpenAIAuthError):
    def __init__(self) -> None:
        Exception.__init__(self, "stub auth")


class _StubRate(OpenAIRateLimitError):
    def __init__(self) -> None:
        Exception.__init__(self, "stub rate")


class _StubTimeout(OpenAITimeoutError):
    def __init__(self) -> None:
        Exception.__init__(self, "stub timeout")


class _StubConnection(OpenAIConnectionError):
    def __init__(self) -> None:
        Exception.__init__(self, "stub connection")


class _StubServer(OpenAIServerError):
    def __init__(self) -> None:
        Exception.__init__(self, "stub server")


class _StubAPI(OpenAIAPIError):
    def __init__(self) -> None:
        Exception.__init__(self, "stub api")


class TestClassify:
    def test_auth_error(self) -> None:
        assert ai_errors.classify(_StubAuth()) == ai_errors.AUTH

    def test_rate_limit(self) -> None:
        assert ai_errors.classify(_StubRate()) == ai_errors.RATE_LIMIT

    def test_timeout(self) -> None:
        assert ai_errors.classify(_StubTimeout()) == ai_errors.TIMEOUT

    def test_connection(self) -> None:
        assert ai_errors.classify(_StubConnection()) == ai_errors.NETWORK

    def test_server_specific(self) -> None:
        assert ai_errors.classify(_StubServer()) == ai_errors.SERVER

    def test_generic_api_error_falls_to_server(self) -> None:
        assert ai_errors.classify(_StubAPI()) == ai_errors.SERVER

    def test_unknown_exception_is_unknown(self) -> None:
        assert ai_errors.classify(ValueError("oops")) == ai_errors.UNKNOWN

    def test_narrower_subclass_wins(self) -> None:
        """RateLimitError is itself an APIError — make sure it's classified as RATE_LIMIT,
        not the generic SERVER bucket."""
        assert ai_errors.classify(_StubRate()) != ai_errors.SERVER


class TestUserMessage:
    def test_retriable_categories_have_copy(self) -> None:
        for cat in (ai_errors.RATE_LIMIT, ai_errors.TIMEOUT, ai_errors.NETWORK, ai_errors.SERVER):
            msg = ai_errors.user_message_for(cat)
            assert isinstance(msg, str) and msg.strip()

    def test_auth_has_no_user_message(self) -> None:
        """Auth failures are operator problems; we don't surface them to users."""
        assert ai_errors.user_message_for(ai_errors.AUTH) is None

    def test_unknown_has_no_user_message(self) -> None:
        assert ai_errors.user_message_for(ai_errors.UNKNOWN) is None


class TestLogExceptionLevels:
    def test_auth_logs_critical(self, caplog: pytest.LogCaptureFixture) -> None:
        with caplog.at_level(logging.CRITICAL, logger="bot.services.ai_errors"):
            ai_errors.log_exception(ai_errors.AUTH, _StubAuth(), "test")
        assert any(r.levelno == logging.CRITICAL for r in caplog.records)

    def test_transient_logs_warning(self, caplog: pytest.LogCaptureFixture) -> None:
        with caplog.at_level(logging.WARNING, logger="bot.services.ai_errors"):
            ai_errors.log_exception(ai_errors.TIMEOUT, _StubTimeout(), "test")
        levels = {r.levelno for r in caplog.records}
        assert logging.WARNING in levels and logging.CRITICAL not in levels

    def test_unknown_logs_with_traceback(self, caplog: pytest.LogCaptureFixture) -> None:
        try:
            raise ValueError("boom")
        except ValueError as e:
            with caplog.at_level(logging.ERROR, logger="bot.services.ai_errors"):
                ai_errors.log_exception(ai_errors.UNKNOWN, e, "test")
        assert any(r.exc_info for r in caplog.records)
