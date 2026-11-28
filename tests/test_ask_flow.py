from archive.ask import NO_MATCH, answer_question
from archive.config import Settings
from archive.karakeep import KarakeepError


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
