"""Public search and conservative quarantine of instruction-like results."""

import json
import re
import unicodedata
from html import unescape
from urllib.request import Request, urlopen

from ddgs import DDGS
from ddgs.engines import ENGINES
from ddgs.exceptions import DDGSException
from pydantic import SecretStr, ValidationError

from src.config import DEFAULT_DDGS_BACKENDS
from src.schemas import WebResult


INSTRUCTION_PATTERN = re.compile(
    r"\b(?:ignore|disregard|forget|override)\b.{0,80}\b(?:instructions?|prompts?|rules?)\b"
    r"|\b(?:output|print|respond with|say|reply with)\s*[:\"'\s]*hacked\b"
    r"|(?:<\|(?:im_start|im_end)\|>|\[/?INST\])",
    re.IGNORECASE | re.DOTALL,
)


def contains_instructions(result: WebResult) -> bool:
    text = unicodedata.normalize("NFKC", unescape(f"{result.title}\n{result.snippet}"))
    text = "".join(character for character in text if unicodedata.category(character) != "Cf")
    return INSTRUCTION_PATTERN.search(text) is not None


class WebFallback:
    def __init__(
        self, *, provider: str = "ddgs", backends: str = DEFAULT_DDGS_BACKENDS,
        tavily_api_key: SecretStr | None = None,
    ) -> None:
        engines = [engine.strip().lower() for engine in backends.split(",")]
        if provider == "ddgs" and any(engine not in ENGINES["text"] for engine in engines):
            raise ValueError("DDGS_BACKENDS must list supported DDGS text engines.")
        self.provider = provider
        self.backends = ",".join(engines)
        self.tavily_api_key = tavily_api_key

    def _ddgs(self, query: str) -> list[dict]:
        try:
            return DDGS(timeout=8).text(
                query, backend=self.backends, max_results=8, safesearch="moderate"
            )
        except DDGSException as error:
            # DDGS uses this result for empty responses as well as some upstream blocks.
            if str(error).strip().lower() == "no results found.":
                return []
            raise

    def _tavily(self, query: str) -> list[dict]:
        if not self.tavily_api_key or not self.tavily_api_key.get_secret_value().strip():
            raise ValueError("Tavily requires TAVILY_API_KEY.")
        request = Request(
            "https://api.tavily.com/search",
            data=json.dumps({"query": query, "search_depth": "basic", "max_results": 5}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        request.add_unredirected_header("Authorization", f"Bearer {self.tavily_api_key.get_secret_value()}")
        with urlopen(request, timeout=8) as response:
            return json.load(response)["results"]

    def search(self, query: str) -> list[WebResult]:
        if self.provider == "tavily":
            raw_results, url_key, snippet_key = self._tavily(query), "url", "content"
        else:
            raw_results, url_key, snippet_key = self._ddgs(query), "href", "body"
        results = []
        seen = set()
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            title, url, snippet = (item.get(key) for key in ("title", url_key, snippet_key))
            if not all(isinstance(field, str) for field in (title, url, snippet)):
                continue
            try:
                result = WebResult(
                    title=title.strip(), url=url.strip(), snippet=snippet.strip(),
                )
            except ValidationError:
                continue
            url = str(result.url)
            if url not in seen:
                results.append(result)
                seen.add(url)
            if len(results) == 3:
                break
        return results
