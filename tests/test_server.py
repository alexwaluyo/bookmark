from fastapi.testclient import TestClient

from archive.ask import Answer
from archive.config import Settings
from archive.heavy import Busy
from archive.ollama import OllamaError
from archive.server import create_app


def settings() -> Settings:
    return Settings(
        karakeep_base_url="http://karakeep:3000",
        karakeep_api_key="key",
        ollama_base_url="http://ollama:11434",
        ask_token="token",
        data_dir="/tmp",
    )


def test_ask_rejects_a_wrong_token():
    app = create_app(settings(), answerer=lambda question: Answer("no", []))
    client = TestClient(app)
    response = client.post("/ask", json={"question": "tunnels?"})
    assert response.status_code == 401


def test_ask_returns_the_local_answer_and_sources():
    def answerer(question: str) -> Answer:
        assert question == "how do tunnels work?"
        return Answer(
            "Use an ACL.",
            [{"bookmarkId": "1", "title": "Tunnels", "url": "https://example.com/t"}],
        )

    client = TestClient(create_app(settings(), answerer=answerer))
    response = client.post(
        "/ask",
        json={"question": "how do tunnels work?"},
        headers={"Authorization": "Bearer token"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Use an ACL."
    assert body["sources"][0]["url"] == "https://example.com/t"


def test_ask_reports_when_a_transcript_holds_the_machine():
    def answerer(_question: str) -> Answer:
        raise Busy("Another local model job is using the machine.")

    client = TestClient(create_app(settings(), answerer=answerer))
    response = client.post(
        "/ask",
        json={"question": "hello"},
        headers={"Authorization": "Bearer token"},
    )
    assert response.status_code == 503


def test_ask_says_when_the_model_times_out():
    def answerer(_question: str) -> Answer:
        raise OllamaError("POST /api/chat failed: timed out")

    client = TestClient(create_app(settings(), answerer=answerer))
    response = client.post(
        "/ask",
        json={"question": "hello"},
        headers={"Authorization": "Bearer token"},
    )
    assert response.status_code == 502
    assert response.json()["detail"] == (
        "The local model took too long. Wait a few minutes and ask again."
    )


def test_page_is_served():
    client = TestClient(create_app(settings(), answerer=lambda question: Answer("", [])))
    response = client.get("/")
    assert response.status_code == 200
    assert "Ask the library" in response.text
    assert 'id="question"' in response.text
