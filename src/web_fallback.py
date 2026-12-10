"""DuckDuckGo search and conservative quarantine of instruction-like results."""

import re
import unicodedata
from html import unescape

from ddgs import DDGS
from ddgs.exceptions import DDGSException
from pydantic import ValidationError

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
    def search(self, query: str) -> list[WebResult]:
        try:
            raw_results = DDGS(timeout=8).text(
                query, backend="duckduckgo", max_results=8, safesearch="moderate"
            )
        except DDGSException as error:
            # DDGS reports a successful search with zero results as this exception.
            if str(error).strip().lower() == "no results found.":
                return []
            raise

        results = []
        seen = set()
        for item in raw_results:
            try:
                result = WebResult(
                    title=(item.get("title") or "").strip(),
                    url=item.get("href") or "",
                    snippet=(item.get("body") or "").strip(),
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
