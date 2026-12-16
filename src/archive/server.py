"""Ask page. Questions are answered on this machine."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from archive.ask import Answer, answer_question
from archive.config import Settings, load_settings
from archive.heavy import Busy
from archive.karakeep import Karakeep
from archive.ollama import Ollama, OllamaError

log = logging.getLogger(__name__)

PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ask the library</title>
  <style>
    :root { color-scheme: light dark; }
    body { margin: 0; font: 16px/1.5 ui-sans-serif, system-ui, sans-serif; }
    main { max-width: 42rem; margin: 0 auto; padding: 2rem 1.25rem 4rem; }
    h1 { font-size: 1.5rem; font-weight: 600; margin: 0 0 0.5rem; }
    p.note { color: #555; margin-top: 0; }
    label { display: block; font-size: 0.85rem; margin: 1rem 0 0.35rem; }
    textarea, input[type=password] { width: 100%; box-sizing: border-box; font: inherit; padding: 0.6rem 0.7rem; }
    textarea { min-height: 7rem; resize: vertical; }
    button { margin-top: 0.9rem; font: inherit; padding: 0.45rem 0.9rem; }
    #status { min-height: 1.4rem; margin-top: 1rem; }
    article { white-space: pre-wrap; margin-top: 1rem; }
    ul { padding-left: 1.2rem; }
    a { color: inherit; }
  </style>
</head>
<body>
  <main>
    <h1>Ask the library</h1>
    <p class="note">Answers come from what you have saved, using the local model. A question about a long save can take up to ten minutes on a CPU. Leave this tab open.</p>
    <form id="ask">
      <label for="token">Access token</label>
      <input id="token" name="token" type="password" autocomplete="current-password" required>
      <label for="question">Question</label>
      <textarea id="question" name="question" required maxlength="2000"></textarea>
      <button type="submit">Ask</button>
    </form>
    <p id="status" role="status"></p>
    <article id="answer"></article>
    <ul id="sources"></ul>
  </main>
  <script>
    const token = document.querySelector("#token");
    const saved = sessionStorage.getItem("ask-token");
    if (saved) token.value = saved;
    const form = document.querySelector("#ask");
    const status = document.querySelector("#status");
    const answer = document.querySelector("#answer");
    const sources = document.querySelector("#sources");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      sessionStorage.setItem("ask-token", token.value);
      status.textContent = "Looking through the library…";
      answer.textContent = "";
      sources.replaceChildren();
      const response = await fetch("/ask", {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "authorization": "Bearer " + token.value
        },
        body: JSON.stringify({ question: document.querySelector("#question").value })
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        status.textContent = body.detail || "The question could not be answered.";
        return;
      }
      status.textContent = "";
      answer.textContent = body.answer || "";
      for (const source of body.sources || []) {
        const item = document.createElement("li");
        if (source.url) {
          const link = document.createElement("a");
          link.href = source.url;
          link.textContent = source.title || source.url;
          item.append(link);
        } else {
          item.textContent = source.title || "Untitled";
        }
        sources.append(item);
      }
    });
  </script>
</body>
</html>
"""


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2_000)


def create_app(
    settings: Settings,
    *,
    answerer=None,
) -> FastAPI:
    app = FastAPI(title="Archive ask")

    def require_token(authorization: str | None) -> None:
        if not settings.ask_token:
            raise HTTPException(status_code=503, detail="ASK_TOKEN is not configured.")
        expected = f"Bearer {settings.ask_token}"
        if authorization != expected:
            raise HTTPException(status_code=401, detail="The access token is wrong.")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return PAGE

    def run(question: str) -> Answer:
        if answerer is not None:
            return answerer(question)
        karakeep = Karakeep(settings.karakeep_base_url, settings.karakeep_api_key)
        ollama = Ollama(settings.ollama_base_url)
        try:
            return answer_question(settings, question, karakeep=karakeep, ollama=ollama)
        finally:
            karakeep.close()
            ollama.close()

    @app.post("/ask")
    def ask(body: AskRequest, authorization: str | None = Header(default=None)):
        require_token(authorization)
        if not settings.karakeep_api_key:
            raise HTTPException(
                status_code=503,
                detail="KARAKEEP_API_KEY is empty. Create one in Karakeep settings.",
            )
        try:
            result = run(body.question)
        except Busy as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except OllamaError as exc:
            log.exception("Ask failed")
            detail = "The local model could not answer."
            if "timed out" in str(exc).lower():
                detail = "The local model took too long. Wait a few minutes and ask again."
            raise HTTPException(status_code=502, detail=detail) from exc
        except Exception as exc:
            log.exception("Ask failed")
            raise HTTPException(status_code=502, detail="The local model could not answer.") from exc
        return JSONResponse(
            {"answer": result.text, "sources": result.sources}
        )

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = load_settings()
    uvicorn.run(create_app(settings), host="0.0.0.0", port=8088)


if __name__ == "__main__":
    main()
