from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_sixteen_gigabyte_env_uses_the_local_7b_plan():
    env = (ROOT / ".env.example").read_text()
    assert "INFERENCE_TEXT_MODEL=qwen2.5:7b-instruct" in env
    assert "EMBEDDING_TEXT_MODEL=embeddinggemma" in env
    assert "EMBEDDING_DIMENSIONS=768" in env
    assert "EMBEDDING_ENABLE_AUTO_INDEXING=true" in env
    assert "INFERENCE_ENABLE_AUTO_SUMMARIZATION=true" in env
    assert "INFERENCE_CONTEXT_LENGTH=4096" in env
    assert "INFERENCE_NUM_WORKERS=1" in env
    assert "INFERENCE_JOB_TIMEOUT_SEC=300" in env
