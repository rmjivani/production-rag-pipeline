"""Rerank every retrieved candidate using the CPU cross-encoder."""

import math
from collections.abc import Sequence
from threading import Lock

from sentence_transformers import CrossEncoder
from torch.nn import Identity

from src.config import RERANK_LIMIT, RERANK_MODEL, RERANK_REVISION
from src.schemas import RankedChunk, RetrievedChunk, Route


def sigmoid(logit: float) -> float:
    """Apply sigmoid to a raw logit without overflowing on extreme inputs."""
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    exp_logit = math.exp(logit)
    return exp_logit / (1.0 + exp_logit)


def select_route(confidence: float | None, threshold: float) -> Route:
    if confidence is not None and confidence >= threshold:
        return Route.INTERNAL_RAG
    return Route.WEB_FALLBACK


class Reranker:
    def __init__(self) -> None:
        self._model: CrossEncoder | None = None
        self._lock = Lock()

    def rerank(self, query: str, candidates: Sequence[RetrievedChunk]) -> list[RankedChunk]:
        if not candidates:
            return []
        pairs = [(query, candidate.text) for candidate in candidates]
        with self._lock:
            if self._model is None:
                self._model = CrossEncoder(
                    RERANK_MODEL, revision=RERANK_REVISION, device="cpu", max_length=512
                )
            logits = self._model.predict(
                pairs,
                batch_size=16,
                show_progress_bar=False,
                activation_fn=Identity(),
                apply_softmax=False,
                convert_to_numpy=True,
            )

        scored = [(candidate, float(logit)) for candidate, logit in zip(candidates, logits, strict=True)]
        if any(not math.isfinite(logit) for _, logit in scored):
            raise ValueError("The cross-encoder returned a non-finite logit.")
        scored.sort(key=lambda pair: (-pair[1], pair[0].original_rank))
        return [
            RankedChunk(
                **candidate.model_dump(),
                raw_logit=logit,
                normalized_score=sigmoid(logit),
                new_rank=new_rank,
            )
            for new_rank, (candidate, logit) in enumerate(scored[:RERANK_LIMIT], start=1)
        ]
