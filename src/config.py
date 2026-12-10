"""Runtime configuration shared by the application and command-line tools."""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field, SecretStr


ROOT = Path(__file__).resolve().parents[1]
CHAT_MODEL = "gpt-4o-mini"
EMBEDDING_MODEL = "text-embedding-3-small"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RERANK_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
DEFAULT_THRESHOLD = 0.50
DEFAULT_DDGS_BACKENDS = "duckduckgo,yahoo,wikipedia"
RETRIEVAL_LIMIT = 20
RERANK_LIMIT = 5
MAX_QUERY_LENGTH = 1500


class Settings(BaseModel):
    openai_api_key: SecretStr
    chroma_path: Path = ROOT / "chroma_data"
    confidence_threshold: float = Field(default=DEFAULT_THRESHOLD, ge=0, le=1)
    web_search_provider: Literal["ddgs", "tavily"] = "ddgs"
    ddgs_backends: str = DEFAULT_DDGS_BACKENDS
    tavily_api_key: SecretStr | None = None

    def openai_client(self) -> OpenAI:
        return OpenAI(
            api_key=self.openai_api_key.get_secret_value(), timeout=30.0, max_retries=1
        )


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env", override=False)
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise ValueError("Set OPENAI_API_KEY to use CloudResolve.")
    try:
        return Settings(
            openai_api_key=SecretStr(key),
            chroma_path=Path(os.environ.get("CHROMA_PATH", ROOT / "chroma_data")),
            confidence_threshold=os.environ.get("CONFIDENCE_THRESHOLD", DEFAULT_THRESHOLD),
            web_search_provider=os.environ.get("WEB_SEARCH_PROVIDER", "ddgs"),
            ddgs_backends=os.environ.get("DDGS_BACKENDS", DEFAULT_DDGS_BACKENDS),
            tavily_api_key=os.environ.get("TAVILY_API_KEY") or None,
        )
    except ValueError:
        raise ValueError("Check CHROMA_PATH, CONFIDENCE_THRESHOLD (0 to 1), and WEB_SEARCH_PROVIDER (ddgs or tavily).") from None
