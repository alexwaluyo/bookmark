"""Local model calls. One instruct model is loaded at a time."""

from __future__ import annotations

import httpx


class OllamaError(RuntimeError):
    pass


class Ollama:
    def __init__(self, base_url: str, client: httpx.Client | None = None) -> None:
        self.base = base_url.rstrip("/")
        self._owns_client = client is None
        self.client = client or httpx.Client(timeout=600)

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def _post(self, path: str, payload: dict, timeout: float) -> dict:
        try:
            response = self.client.post(self.base + path, json=payload, timeout=timeout)
        except httpx.HTTPError as exc:
            raise OllamaError(f"POST {path} failed: {exc}") from exc
        if response.status_code >= 400:
            raise OllamaError(
                f"POST {path} returned {response.status_code}: {response.text[:300]}"
            )
        return response.json()

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        num_ctx: int,
        keep_alive: str = "5m",
    ) -> str:
        body = self._post(
            "/api/chat",
            {
                "model": model,
                "messages": messages,
                "stream": False,
                "keep_alive": keep_alive,
                "options": {"temperature": 0.2, "num_ctx": num_ctx},
            },
            # A cold load of the 7B model on this CPU can exceed five minutes.
            timeout=600,
        )
        message = body.get("message") or {}
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise OllamaError("The answer model returned an empty message.")
        return content.strip()

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        body = self._post(
            "/api/embed",
            {"model": model, "input": texts, "keep_alive": "30m"},
            timeout=180,
        )
        vectors = body.get("embeddings")
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise OllamaError("The embedding model returned an unexpected payload.")
        return vectors

    def unload(self, model: str) -> None:
        """Drop a model from RAM. A transcript needs this before Whisper starts."""
        try:
            self.client.post(
                self.base + "/api/generate",
                json={"model": model, "keep_alive": 0},
                timeout=30,
            )
        except httpx.HTTPError:
            return
