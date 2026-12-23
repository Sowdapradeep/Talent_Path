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


def test_second_groq_key_backs_up_the_tutor_and_writes_content_first(monkeypatch):
    s = dataclasses.replace(llm.settings, llm_provider="live", groq_api_key="g1", groq_api_key_2="g2",
                            xai_api_key="", gemini_api_key="gm")
    monkeypatch.setattr(llm, "settings", s)
    assert [b.name for b in llm.backends_from_settings()] == ["groq", "groq-2", "gemini"]

    used: list[str] = []

    def groq(key):
        def handler(request: httpx.Request) -> httpx.Response:
            used.append(request.headers["authorization"])
            return httpx.Response(200, json={"choices": [{"message": {"content": "{\"from\": \"" + key + "\"}"}}]})
        b = llm.GroqBackend(key, "m", client=httpx.Client(transport=httpx.MockTransport(handler)))
        return b

    first, second = groq("g1"), groq("g2")
    second.name, second.bulk_first = "groq-2", True
    m = llm.ModelLLM([first, second, _gemini(gemini_ok)])
    m.tutor_reply(CTX, "why?")                     # the tutor answers with the first key
    m.catalog_json("sys", "write a curriculum")    # long content generation starts with the second key
    assert used == ["Bearer g1", "Bearer g2"]
    first.client = httpx.Client(transport=httpx.MockTransport(down))
    assert m.hint(CTX, 1) == "{\"from\": \"g2\"}" and m.last_backend == "groq-2"  # and backs the tutor up


def test_the_ai_tutor_teaches_one_short_step_and_falls_back_to_the_template_step():
    import json
    prompts = []

    def grok_records(request: httpx.Request) -> httpx.Response:
        prompts.append(json.loads(request.content)["messages"][-1]["content"])
        return httpx.Response(200, json={"choices": [{"message": {"content": "step from grok"}}]})

    ctx = {**CTX, "learner": {"name": "Asha"}, "lesson": {}}
    m = llm.ModelLLM([_grok(grok_records)])
    assert m.lesson_step(ctx, {"kind": "idea"}, 1, 4) == "step from grok"
    assert "step 1 of 4" in prompts[0] and "at most 90 words" in prompts[0] and "No code yet" in prompts[0]
    assert "Next step" in prompts[0]
    m.lesson_step(ctx, {"kind": "task", "task": {}}, 4, 4)
    assert "Next step" not in prompts[1]  # the last step hands over the task instead
    offline = llm.ModelLLM([_grok(down)]).lesson_step(ctx, {"kind": "idea"}, 1, 4)
    assert offline.startswith("Hi Asha! Let's start") and "4 short steps" in offline


def test_an_answer_cut_off_at_the_token_limit_falls_through():
    cut = lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "age = \"21\"  # a str"},  # noqa: E731
                                                            "finish_reason": "length"}]})
    m = llm.ModelLLM([_grok(cut), _gemini(gemini_ok)])
    assert m.tutor_reply(CTX, "why?") == "from gemini"
    gem_cut = lambda r: httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "half"}]},  # noqa: E731
                                                                  "finishReason": "MAX_TOKENS"}]})
    m = llm.ModelLLM([_gemini(gem_cut)])
    assert m.hint(CTX, 1) == llm.FakeLLM().hint(CTX, 1) and m.last_backend == "curated"


def test_groq_reasoning_model_gets_room_to_think_before_a_short_answer():
    """gpt-oss reasons first and the reasoning counts against max_tokens: a 60-token viva mark came back empty."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(__import__("json").loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{\"score\": 0.5}"}, "finish_reason": "stop"}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    m = llm.ModelLLM([llm.GroqBackend("g", "openai/gpt-oss-120b", client=client)])
    assert m.viva_mark("Why?", [["zero"]], "zero") == 0.5
    assert seen["reasoning_effort"] == "low" and seen["max_tokens"] == 60 + 1024
    seen.clear()
    llm.GroqBackend("g", "llama-3.3-70b", client=client).generate("s", "p", max_tokens=60)
    assert "reasoning_effort" not in seen and seen["max_tokens"] == 60
