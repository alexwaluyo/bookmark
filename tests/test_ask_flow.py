from archive.ask import EMBED_BATCH, EMBED_CAP, NO_MATCH, answer_question
from archive.config import Settings
from archive.karakeep import KarakeepError
from archive.ollama import OllamaError


class EmptyLibrary:
    def search(self, query, mode="hybrid", limit=6):
        if mode == "hybrid":
            raise KarakeepError("semantic index is not ready")
        assert mode == "fts"
        return []


class UnusedModel:
    def embed(self, model, texts):
        raise AssertionError("embeddings should not run when nothing matched")

    def chat(self, *args, **kwargs):
        raise AssertionError("the answer model should not run when nothing matched")


def test_empty_library_does_not_call_the_model(tmp_path):
    settings = Settings(
        karakeep_base_url="http://karakeep",
        karakeep_api_key="key",
        ollama_base_url="http://ollama",
        ask_token="token",
        data_dir=str(tmp_path),
    )
    result = answer_question(
        settings,
        "where did I read about tunnels?",
        karakeep=EmptyLibrary(),
        ollama=UnusedModel(),
    )
    assert result.text == NO_MATCH
    assert result.sources == []


class LongTranscript:
    def __init__(self, pages: int) -> None:
        self.pages = pages
        self.calls = 0

    def search(self, query, mode="hybrid", limit=6):
        return [
            {
                "id": "transcript",
                "title": "Transcript qXQ1WzNxicE",
                "content": {
                    "type": "text",
                    "sourceUrl": "https://youtu.be/qXQ1WzNxicE",
                },
            }
        ]

    def readable(self, bookmark_id, max_chars, cursor=None):
        self.calls += 1
        done = self.calls >= self.pages
        return {
            "content": "design critique " * 600,
            "truncated": not done,
            "nextCursor": None if done else str(self.calls),
        }


def test_long_transcript_is_embedded_in_small_batches(tmp_path):
    class RecordingModel:
        def __init__(self) -> None:
            self.batches: list[list[str]] = []
            self.unloaded_before_chat = False
            self._chatted = False

        def embed(self, model, texts):
            self.batches.append(list(texts))
            return [[1.0, 0.0]] * len(texts)

        def unload(self, model):
            self.unloaded_before_chat = model == "embeddinggemma" and not self._chatted

        def chat(self, model, messages, num_ctx):
            self._chatted = True
            return "Ship smaller slices."

    model = RecordingModel()
    result = answer_question(
        Settings(
            karakeep_base_url="http://karakeep",
            karakeep_api_key="key",
            ollama_base_url="http://ollama",
            ask_token="token",
            data_dir=str(tmp_path),
        ),
        "What are the key takeaways?",
        karakeep=LongTranscript(pages=3),
        ollama=model,
    )
    assert result.text == "Ship smaller slices."
    assert result.sources[0]["title"] == "Transcript qXQ1WzNxicE"
    assert model.batches
    assert all(len(batch) <= EMBED_BATCH for batch in model.batches)
    embedded = [text for batch in model.batches for text in batch]
    assert len(embedded) - 1 <= EMBED_CAP
    assert len(embedded) - 1 > 5
    assert model.unloaded_before_chat


def test_embed_timeout_still_answers_from_the_opening(tmp_path):
    class TimeoutModel:
        def embed(self, model, texts):
            raise OllamaError("POST /api/embed failed: timed out")

        def unload(self, model):
            return None

        def chat(self, model, messages, num_ctx):
            self.messages = messages
            return "The first hurdle was time."

    model = TimeoutModel()
    result = answer_question(
        Settings(
            karakeep_base_url="http://karakeep",
            karakeep_api_key="key",
            ollama_base_url="http://ollama",
            ask_token="token",
            data_dir=str(tmp_path),
        ),
        "What are the key takeaways?",
        karakeep=LongTranscript(pages=1),
        ollama=model,
    )
    assert result.text == "The first hurdle was time."
    assert "design critique" in model.messages[1]["content"]
    assert result.sources[0]["url"] == "https://youtu.be/qXQ1WzNxicE"
