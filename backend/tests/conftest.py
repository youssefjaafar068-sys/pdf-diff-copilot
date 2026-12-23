"""Shared pytest fixtures: isolated SQLite/filesystem and a mocked LLM client."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from app import config, db, llm_client, main
from scripts.generate_sample_pdfs import generate_samples


@dataclass
class FakeUsage:
    prompt_tokens: int = 100
    cached_tokens: int = 20
    completion_tokens: int = 40

    def to_dict(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "cached_tokens": self.cached_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
        }


@dataclass
class FakeResult:
    content: str
    usage: FakeUsage = field(default_factory=FakeUsage)


class FakeLLMClient:
    """Deterministic stand-in for ``LLMClient``; no network requests."""

    def __init__(self, settings: config.Settings | None = None):
        self.settings = settings or config.settings
        self.available = True
        self.model = "fake-text-model"
        self.vision_model = "fake-vision-model"
        self.calls: list[dict[str, Any]] = []
        self.summary_text = "## النقاط الرئيسية\n- مدة العقد سنتان [[1]]\n- المبلغ 100,000 ريال [[1]]"
        self.entities_json = (
            '{"names": ["أحمد"], "organizations": ["شركة الأفق"], '
            '"amounts": ["100,000 ريال"], "dates": ["2025-01-15"], "clauses": ["المادة 2"]}'
        )
        self.stream_deltas = ["الإجابة ", "التحليلية «100,000 ريال» [[1]]."]

    def model_for(self, vision: bool = False) -> str:
        return self.vision_model if vision else self.model

    def cost_usd(self, usage: Any) -> float:
        prompt = usage.prompt_tokens - usage.cached_tokens
        return round(
            (prompt * self.settings.price_input_per_1m
             + usage.cached_tokens * self.settings.price_cached_input_per_1m
             + usage.completion_tokens * self.settings.price_output_per_1m) / 1_000_000,
            6,
        )

    def complete(self, messages: list[dict[str, Any]], temperature: float = 0.2,
                 max_tokens: int = 2048, vision: bool = False) -> FakeResult:
        self.calls.append({"method": "complete", "messages": messages, "vision": vision,
                           "temperature": temperature})
        user_text = str(messages[-1].get("content", "")) if messages else ""
        if "JSON فقط" in user_text or "استخرج الكيانات" in user_text:
            return FakeResult(self.entities_json)
        if "استخرج النص الكامل" in user_text:
            return FakeResult("نص مستخرج من الصورة [[1]]", FakeUsage(500, 0, 80))
        if "ملخصاً تنفيذياً" in user_text:
            return FakeResult(self.summary_text)
        return FakeResult("إجابة تجريبية حول المستند «مدة العقد سنتان» [[1]].")

    def stream(self, messages: list[dict[str, Any]], temperature: float = 0.3,
               max_tokens: int = 2048, vision: bool = False) -> Iterator[dict[str, Any]]:
        self.calls.append({"method": "stream", "messages": messages, "vision": vision})
        for delta in self.stream_deltas:
            yield {"type": "delta", "text": delta}
        yield {"type": "done", "content": "".join(self.stream_deltas), "usage": FakeUsage().to_dict()}


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point config paths to a fresh temporary directory and initialise the DB."""
    data_dir = tmp_path / "data"
    monkeypatch.setattr(config, "DATA_DIR", data_dir)
    monkeypatch.setattr(config, "UPLOAD_DIR", data_dir / "uploads")
    monkeypatch.setattr(config, "IMAGE_DIR", data_dir / "page_images")
    monkeypatch.setattr(config, "DB_PATH", data_dir / "pdf_diff.db")
    db.init_db()
    return data_dir


@pytest.fixture
def fake_llm(monkeypatch: pytest.MonkeyPatch) -> FakeLLMClient:
    client = FakeLLMClient()
    monkeypatch.setattr(llm_client, "get_client", lambda: client)
    return client


@pytest.fixture
def client(isolated_env: Path, fake_llm: FakeLLMClient,
           monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    # Run background processing synchronously for deterministic assertions.
    monkeypatch.setattr(main._executor, "submit", lambda fn, *a, **k: fn(*a, **k))
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def sample_pdfs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    out = tmp_path_factory.mktemp("sample_pdfs")
    return generate_samples(out)


@pytest.fixture
def uploaded_docs(client: TestClient, sample_pdfs: dict[str, Path]) -> dict[str, dict[str, Any]]:
    """Upload v1/v2/scanned samples and return their document payloads."""
    out: dict[str, dict[str, Any]] = {}
    for key in ("v1", "v2", "scanned"):
        with open(sample_pdfs[key], "rb") as f:
            resp = client.post("/api/documents/upload", files={"file": (f"{key}.pdf", f, "application/pdf")})
        assert resp.status_code == 200, resp.text
        assert resp.json()["document"]["status"] == "ready"
        out[key] = resp.json()["document"]
    return out
