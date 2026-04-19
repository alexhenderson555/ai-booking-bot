"""Tests for the pure text/heuristic predicates used by the AI chat loop."""

from __future__ import annotations

import pytest

from bot.services.ai_heuristics import (
    SMALLTALK_GREETING,
    SMALLTALK_THANKS,
    history_suggests_booking_context,
    looks_like_generic_bot_intro,
    message_looks_like_booking_followup,
    message_looks_like_booking_short_reply,
)


class TestSmalltalkRegexes:
    @pytest.mark.parametrize("msg", ["привет", "Здравствуйте!", "добрый день", "hi", "hello"])
    def test_greeting_matches(self, msg: str) -> None:
        assert SMALLTALK_GREETING.match(msg)

    @pytest.mark.parametrize("msg", ["хочу записаться", "привет и хочу...", "стрижка"])
    def test_greeting_does_not_match_booking_text(self, msg: str) -> None:
        assert not SMALLTALK_GREETING.match(msg)

    @pytest.mark.parametrize("msg", ["спасибо", "ок", "ладно", "thanks", "Понятно"])
    def test_thanks_matches(self, msg: str) -> None:
        assert SMALLTALK_THANKS.match(msg)


class TestBookingShortReply:
    @pytest.mark.parametrize("t", ["завтра", "сегодня", "да", "нет", "12.04", "понедельник"])
    def test_recognised(self, t: str) -> None:
        assert message_looks_like_booking_short_reply(t)

    @pytest.mark.parametrize("t", ["хочу записаться на стрижку", "может быть послезавтра"])
    def test_not_recognised(self, t: str) -> None:
        assert not message_looks_like_booking_short_reply(t)


class TestBookingFollowup:
    @pytest.mark.parametrize(
        "t",
        [
            "завтра",
            "мужская завтра",
            "1",
            "первый",
            "12.04",
            "женская, послезавтра",
        ],
    )
    def test_recognised(self, t: str) -> None:
        assert message_looks_like_booking_followup(t)

    def test_too_long_not_recognised(self) -> None:
        assert not message_looks_like_booking_followup("x" * 200)

    def test_empty_not_recognised(self) -> None:
        assert not message_looks_like_booking_followup("")


class TestHistoryBookingContext:
    def test_tool_call_turn_counts_as_booking(self) -> None:
        history = [{"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "x"}}]}]
        assert history_suggests_booking_context(history)

    def test_assistant_mentioning_date_counts(self) -> None:
        history = [{"role": "assistant", "content": "Какая дата подойдёт?"}]
        assert history_suggests_booking_context(history)

    def test_unrelated_history_does_not_count(self) -> None:
        history = [{"role": "assistant", "content": "Привет, чем помочь?"}]
        assert not history_suggests_booking_context(history)

    def test_only_last_12_turns_considered(self) -> None:
        """Booking context way in the past should not trigger."""
        filler = [{"role": "assistant", "content": "ok"} for _ in range(15)]
        booking_old = [{"role": "assistant", "content": "Какая дата?"}]
        history = booking_old + filler
        assert not history_suggests_booking_context(history)


class TestGenericIntroDetection:
    @pytest.mark.parametrize(
        "reply",
        [
            "Здравствуйте! Я бот салона.",
            "Добро пожаловать! Используйте меню.",
            "Я виртуальный администратор ...",
            "Hello, I am the bot for...",
        ],
    )
    def test_intro_detected(self, reply: str) -> None:
        assert looks_like_generic_bot_intro(reply)

    def test_real_answer_not_intro(self) -> None:
        reply = (
            "Для стрижки у Анны на завтра свободно 10:00, 11:30 и 14:00. "
            "Какое время удобнее?"
        )
        assert not looks_like_generic_bot_intro(reply)
