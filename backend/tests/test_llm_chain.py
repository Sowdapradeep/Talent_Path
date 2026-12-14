"""C17: Grok is the main model, Gemini the backup, curated content the last resort. No real API calls."""
import dataclasses

import httpx

from app.ai import llm

CTX = {"concept": {"id": "python.lists", "name": "Lists", "notes": "A list is an ordered, changeable sequence."}}


def _grok(handler):
    return llm.GrokBackend("xai-test", "grok-test", client=httpx.Client(transport=httpx.MockTransport(handler)))


def _gemini(handler):
    return llm.GeminiBackend("gem-test", "gemini-test", client=httpx.Client(transport=httpx.MockTransport(handler)))


def grok_ok(request: httpx.Request) -> httpx.Response:
    assert request.url == "https://api.x.ai/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer xai-test"
    body = __import__("json").loads(request.content)
    assert body["model"] == "grok-test" and body["messages"][0]["role"] == "system"
    return httpx.Response(200, json={"choices": [{"message": {"content": "from grok"}}]})


def gemini_ok(request: httpx.Request) -> httpx.Response:
    assert "models/gemini-test:generateContent" in str(request.url)
    assert request.headers["x-goog-api-key"] == "gem-test" and "key=" not in str(request.url)
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "from gemini"}]}}]})


def down(request: httpx.Request) -> httpx.Response:
    return httpx.Response(503, json={"error": "unavailable"})


def test_grok_answers_first():
    m = llm.ModelLLM([_grok(grok_ok), _gemini(gemini_ok)])
    assert m.tutor_reply(CTX, "why?") == "from grok" and m.last_backend == "grok"


def test_gemini_is_the_backup_when_grok_fails():
    m = llm.ModelLLM([_grok(down), _gemini(gemini_ok)])
    assert m.hint(CTX, 1) == "from gemini" and m.last_backend == "gemini"


def test_empty_grok_answer_also_falls_through_to_gemini():
    empty = lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "  "}}]})  # noqa: E731
    m = llm.ModelLLM([_grok(empty), _gemini(gemini_ok)])
    assert m.explain(CTX, "simpler_explanation") == "from gemini"


def test_curated_content_when_every_model_fails():
    m = llm.ModelLLM([_grok(down), _gemini(down)])
    assert m.hint(CTX, 1) == llm.FakeLLM().hint(CTX, 1) and m.last_backend == "curated"
    assert m.rephrase_question("What does your loop do?", "for x in y: pass") == "What does your loop do?"


def test_settings_order_grok_then_gemini(monkeypatch):
    s = dataclasses.replace(llm.settings, llm_provider="live", xai_api_key="x", gemini_api_key="g")
    monkeypatch.setattr(llm, "settings", s)
    assert [b.name for b in llm.backends_from_settings()] == ["grok", "gemini"]
    monkeypatch.setattr(llm, "settings", dataclasses.replace(s, xai_api_key=""))
    assert [b.name for b in llm.backends_from_settings()] == ["gemini"]
    monkeypatch.setattr(llm, "settings", dataclasses.replace(s, xai_api_key="", gemini_api_key=""))
    assert llm.backends_from_settings() == []
