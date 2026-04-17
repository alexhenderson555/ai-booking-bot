"""Groq OPENAI_MODEL=auto — выбор id из списка моделей."""

from bot.services import ai_chat


def test_pick_prefers_preferred_llama_id():
    ids = ["allam-2-7b", "llama-3.1-8b-instant", "z-other"]
    assert ai_chat._pick_groq_model_id(ids) == "llama-3.1-8b-instant"


def test_pick_skips_allam_when_other_ids_exist():
    ids = ["allam-2-7b", "zebra-chat"]
    assert ai_chat._pick_groq_model_id(ids) == "zebra-chat"


def test_pick_fallback_when_only_whisper():
    ids = ["whisper-large-v3"]
    assert ai_chat._pick_groq_model_id(ids) == "whisper-large-v3"
