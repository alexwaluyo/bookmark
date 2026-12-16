import httpx

from archive.ollama import Ollama, OllamaError


def test_a_read_timeout_becomes_an_ollama_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    ollama = Ollama("http://ollama:11434", client=client)
    try:
        ollama.embed("embeddinggemma", ["a passage"])
    except OllamaError as exc:
        assert "timed out" in str(exc).lower()
    else:
        raise AssertionError("a timeout must not escape as an httpx error")
