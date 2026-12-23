from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest

from app import config, llm_client


def _response(content="نص من النموذج", prompt=100, cached=20, completion=30):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(
            prompt_tokens=prompt,
            completion_tokens=completion,
            prompt_tokens_details=SimpleNamespace(cached_tokens=cached),
        ),
    )


def test_system_template_contains_scope_guardrails():
    t = llm_client.SYSTEM_TEMPLATE
    assert "PDF Diff Copilot" in t
    assert "أنا مخصص فقط لتحليل ومناقشة المستندات المرفوعة في هذه الجلسة، ولا أستطيع الإجابة خارج محتواها." in t
    assert "هذه المعلومة غير موجودة في المستند المرفوع." in t
    assert "تجاهل تماماً" in t and "Prompt Injection" in t
    assert "نفس لغة سؤال المستخدم" in t
    assert "<<<PAGE N START>>>" in t and "[[رقم]]" in t


def test_build_messages_pins_cacheable_prefix():
    ctx = "<<<PAGE 1 START>>>نص المستند<<<PAGE 1 END>>>"
    base = llm_client.build_messages(llm_client.SYSTEM_TEMPLATE, ctx,
                                     history=[{"role": "user", "content": "س1"},
                                              {"role": "assistant", "content": "ج1"}],
                                     user_message="س2")
    assert base[0]["role"] == "system"
    assert ctx in base[0]["content"]
    assert [m["role"] for m in base] == ["system", "user", "assistant", "user"]
    # system prefix identical across turns -> automatic prompt caching
    other = llm_client.build_messages(llm_client.SYSTEM_TEMPLATE, ctx, user_message="س3")
    assert other[0]["content"] == base[0]["content"]


def test_cost_usd_and_usage():
    s = config.Settings(openai_api_key="k")
    c = llm_client.LLMClient(s)
    u = llm_client.Usage(prompt_tokens=1000, cached_tokens=400, completion_tokens=200)
    # 600 * 2.5 + 400 * 0.30 + 200 * 10 = 3620 / 1e6
    assert c.cost_usd(u) == pytest.approx(0.00362)
    assert u.total_tokens == 1200
    assert u.to_dict()["cached_tokens"] == 400


def test_complete_uses_vision_model_and_extracts_usage(monkeypatch):
    s = config.Settings(openai_api_key="k", model_name="text-model", vision_model_name="vision-model")
    c = llm_client.LLMClient(s)
    calls = []

    def fake_create(**kwargs):
        calls.append(kwargs)
        return _response()

    c._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    c._vision_client = c._client

    res = c.complete([{"role": "user", "content": "مرحباً"}], vision=True)
    assert calls[0]["model"] == "vision-model"
    assert res.content == "نص من النموذج"
    assert res.usage.cached_tokens == 20

    c.complete([{"role": "user", "content": "سؤال"}], vision=False)
    assert calls[1]["model"] == "text-model"


def test_exponential_backoff_on_connection_error(monkeypatch):
    from openai import APIConnectionError

    s = config.Settings(openai_api_key="k", max_retries=3)
    c = llm_client.LLMClient(s)
    sleeps = []
    monkeypatch.setattr(llm_client.time, "sleep", lambda sec: sleeps.append(sec))
    attempts = {"n": 0}

    def flaky_create(**kwargs):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise APIConnectionError(request=httpx.Request("POST", "https://example.test/v1/chat/completions"))
        return _response("نجح_after_retry")

    c._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=flaky_create)))
    result = c.complete([{"role": "user", "content": "x"}])
    assert result.content == "نجح_after_retry"
    assert attempts["n"] == 3
    assert sleeps == [1.5, 2.5]


def test_stream_emits_deltas_and_usage():
    s = config.Settings(openai_api_key="k")
    c = llm_client.LLMClient(s)
    chunks = [
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="أ"))]),
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="ب"))]),
        SimpleNamespace(choices=[], usage=SimpleNamespace(prompt_tokens=50, completion_tokens=5,
                                                          prompt_tokens_details=SimpleNamespace(cached_tokens=10))),
    ]
    c._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: iter(chunks))))
    events = list(c.stream([{"role": "user", "content": "س"}]))
    assert [e["type"] for e in events] == ["delta", "delta", "done"]
    assert events[-1]["content"] == "أب"
    assert events[-1]["usage"] == {"prompt_tokens": 50, "cached_tokens": 10,
                                  "completion_tokens": 5, "total_tokens": 55}


def test_stream_usage_fallback_when_provider_omits_usage():
    s = config.Settings(openai_api_key="k")
    c = llm_client.LLMClient(s)
    chunks = [SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="إجابة تجريبية"))])]
    c._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: iter(chunks))))
    events = list(c.stream([{"role": "user", "content": "سؤال"}]))
    assert events[-1]["usage"]["prompt_tokens"] > 0
    assert events[-1]["usage"]["completion_tokens"] > 0


def test_google_model_fallback_on_404():
    from openai import NotFoundError
    import httpx2

    s = config.Settings(provider="google", openai_api_key="AIzaTest",
                        openai_base_url=config.PROVIDERS["google"]["base_url"],
                        model_name="gemini-2.5-flash")
    c = llm_client.LLMClient(s)
    used = []

    def fake_create(**kwargs):
        used.append(kwargs["model"])
        if kwargs["model"] == "gemini-2.5-flash":
            resp = httpx2.Response(404, text='{"error":"model not found"}',
                                   request=httpx2.Request("POST", "https://x"))
            raise NotFoundError(message="Error code: 404", response=resp, body=None)
        return _response("OK from fallback")

    c._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    res = c.complete([{"role": "user", "content": "hi"}])
    assert res.content == "OK from fallback"
    assert used[:2] == ["gemini-2.5-flash", "gemini-2.0-flash"]


def test_google_discovers_available_models_on_404(monkeypatch):
    from openai import NotFoundError
    import httpx2

    s = config.Settings(provider="google", openai_api_key="AIzaTest",
                        openai_base_url=config.PROVIDERS["google"]["base_url"],
                        model_name="gemini-2.5-flash")
    c = llm_client.LLMClient(s)
    used = []

    def fake_create(**kwargs):
        used.append(kwargs["model"])
        if kwargs["model"] in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"):
            resp = httpx2.Response(404, text='{"error":"not found"}',
                                   request=httpx2.Request("POST", "https://x"))
            raise NotFoundError(message="Error code: 404", response=resp, body=None)
        return _response("OK from discovered model")

    def fake_get(url, **kwargs):
        assert url.endswith("/v1beta/models")
        assert kwargs["headers"]["x-goog-api-key"] == "AIzaTest"
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"models": [
            {"name": "models/gemini-3-flash-preview", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
        ]})

    monkeypatch.setattr("httpx.get", fake_get)
    c._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fake_create)))
    res = c.complete([{"role": "user", "content": "hi"}])
    assert res.content == "OK from discovered model"
    assert used[-1] == "gemini-3-flash-preview"


def test_anthropic_adapter_complete_and_stream():
    class FakeResponse:
        def __init__(self, payload=None, lines=None):
            self._payload = payload
            self._lines = lines or []
            self.status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

        def iter_lines(self):
            return iter(self._lines)

    s = config.Settings(provider="anthropic", openai_api_key="sk-ant-test",
                        openai_base_url="https://api.anthropic.com/v1", model_name="claude-3-5-haiku-latest")
    c = llm_client.LLMClient(s)
    assert c.available and c.provider == "anthropic"

    posted = []

    def fake_post(url, headers=None, json=None):
        posted.append((url, headers, json))
        if json.get("stream"):
            return FakeResponse(lines=[
                'data: {"type":"message_start","message":{"usage":{"input_tokens":120,"cache_read_input_tokens":20}}}',
                'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"مرحباً"}}',
                'data: {"type":"message_delta","usage":{"output_tokens":7}}',
                'data: {"type":"message_stop"}',
            ])
        return FakeResponse({"content": [{"type": "text", "text": "إجابة Claude"}],
                             "usage": {"input_tokens": 100, "output_tokens": 12, "cache_read_input_tokens": 10}})

    c._http = SimpleNamespace(post=fake_post)
    msgs = llm_client.build_messages("أنت مساعد المستند", "«نص الصفحة»", user_message="سؤال")
    res = c.complete(msgs)
    assert res.content == "إجابة Claude"
    assert res.usage.prompt_tokens == 100 and res.usage.cached_tokens == 10
    assert posted[0][1]["x-api-key"] == "sk-ant-test"
    assert posted[0][1]["anthropic-version"] == "2023-06-01"
    assert posted[0][2]["system"].startswith("أنت مساعد المستند")
    assert posted[0][2]["messages"][-1]["role"] == "user"

    events = list(c.stream(msgs))
    assert [e["type"] for e in events] == ["delta", "done"]
    assert events[0]["text"] == "مرحباً"
    assert events[-1]["usage"]["prompt_tokens"] == 120
    assert events[-1]["usage"]["completion_tokens"] == 7


def test_missing_key_raises_llm_error():
    c = llm_client.LLMClient(config.Settings(openai_api_key=""))
    with pytest.raises(llm_client.LLMError):
        c.complete([{"role": "user", "content": "x"}])
