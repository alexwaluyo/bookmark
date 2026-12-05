"""Process settings. The 16 GB plan is the default for every model choice."""

from __future__ import annotations

import os
from dataclasses import dataclass


# Q4_K_M weights are about 4.7 GB. A 4096-token context keeps the cache
# small enough that this model, the embedding model, and Chromium can
# coexist in 16 GB. A transcript unloads this model before Whisper starts.
ANSWER_MODEL = "qwen2.5:7b-instruct"
EMBED_MODEL = "embeddinggemma"
EMBED_DIMENSIONS = 768
ANSWER_NUM_CTX = 4096
WHISPER_MODEL = "small"
WHISPER_COMPUTE = "int8"


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if not raw:
        return default
    return int(raw)


@dataclass(frozen=True)
class Settings:
    karakeep_base_url: str
    karakeep_api_key: str
    ollama_base_url: str
    ask_token: str
    answer_model: str = ANSWER_MODEL
    embed_model: str = EMBED_MODEL
    answer_num_ctx: int = ANSWER_NUM_CTX
    data_dir: str = "/data"
    ask_lock_wait_sec: int = 5
    transcript_interval_sec: int = 60
    x_sync_interval_sec: int = 86_400
    x_max_bookmarks: int = 2_000
    whisper_model: str = WHISPER_MODEL
    whisper_compute: str = WHISPER_COMPUTE
    whisper_language: str = ""
    x_api_key: str = ""
    x_api_secret: str = ""
    x_access_token: str = ""
    x_access_token_secret: str = ""
    x_user_id: str = ""

    @property
    def heavy_lock_path(self) -> str:
        return os.path.join(self.data_dir, "heavy.lock")

    @property
    def state_path(self) -> str:
        return os.path.join(self.data_dir, "state.sqlite")

    @property
    def whisper_dir(self) -> str:
        return os.path.join(self.data_dir, "whisper")

    @property
    def x_configured(self) -> bool:
        return bool(
            self.x_api_key
            and self.x_api_secret
            and self.x_access_token
            and self.x_access_token_secret
        )


def load_settings() -> Settings:
    return Settings(
        karakeep_base_url=_env("KARAKEEP_BASE_URL", "http://localhost:3000"),
        karakeep_api_key=_env("KARAKEEP_API_KEY"),
        ollama_base_url=_env("OLLAMA_BASE_URL", "http://localhost:11434"),
        ask_token=_env("ASK_TOKEN"),
        answer_model=_env("ANSWER_MODEL", ANSWER_MODEL),
        embed_model=_env("EMBED_MODEL", EMBED_MODEL),
        answer_num_ctx=_env_int("ANSWER_NUM_CTX", ANSWER_NUM_CTX),
        data_dir=_env("DATA_DIR", "/data"),
        ask_lock_wait_sec=_env_int("ASK_LOCK_WAIT_SEC", 5),
        transcript_interval_sec=_env_int("TRANSCRIPT_INTERVAL_SEC", 60),
        x_sync_interval_sec=_env_int("X_SYNC_INTERVAL_SEC", 86_400),
        x_max_bookmarks=_env_int("X_MAX_BOOKMARKS", 2_000),
        whisper_model=_env("WHISPER_MODEL", WHISPER_MODEL),
        whisper_compute=_env("WHISPER_COMPUTE", WHISPER_COMPUTE),
        whisper_language=_env("WHISPER_LANGUAGE"),
        x_api_key=_env("X_API_KEY"),
        x_api_secret=_env("X_API_SECRET"),
        x_access_token=_env("X_ACCESS_TOKEN"),
        x_access_token_secret=_env("X_ACCESS_TOKEN_SECRET"),
        x_user_id=_env("X_USER_ID"),
    )
