"""Offline QA for raw logit processing using a deterministic cross-encoder double."""

from unittest.mock import Mock

import pytest
from torch.nn import Identity

from src.config import RERANK_MODEL, RERANK_REVISION
from src.reranker import Reranker, select_route, sigmoid
from src.schemas import RetrievedChunk, Route, SourceMetadata


@pytest.mark.parametrize(
    ("logit", "expected"),
    [(-2.0, 0.119202922), (0.0, 0.5), (2.0, 0.880797078), (-1000, 0.0), (1000, 1.0)],
)
def test_sigmoid_normalizes_positive_and_negative_logits(logit, expected):
    assert sigmoid(logit) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0.42, Route.WEB_FALLBACK),
        (0.549999, Route.WEB_FALLBACK),
        (0.55, Route.INTERNAL_RAG),
        (0.81, Route.INTERNAL_RAG),
        (None, Route.WEB_FALLBACK),
    ],
)
def test_routing_threshold_boundary(score, expected):
    assert select_route(score, 0.55) == expected


def test_reranker_scores_all_twenty_and_retains_top_five(monkeypatch):
    model = Mock()
    model.predict.return_value = [-1.0] * 15 + [0.0, 2.0, 2.0, 3.0, 5.0]
    loader = Mock(return_value=model)
    monkeypatch.setattr("src.reranker.CrossEncoder", loader)
    source = SourceMetadata(document="workers.md", title="Kubernetes", section="Requirements")
    candidates = [
        RetrievedChunk(
            chunk_id=f"chunk-{rank}", text=f"Chunk {rank}", source=source,
            distance=rank / 20, original_rank=rank,
        )
        for rank in range(1, 21)
    ]

    results = Reranker().rerank("Worker requirements", candidates)

    loader.assert_called_once_with(
        RERANK_MODEL, revision=RERANK_REVISION, device="cpu", max_length=512
    )
    assert model.predict.call_args.args == (
        [("Worker requirements", candidate.text) for candidate in candidates],
    )
    assert isinstance(model.predict.call_args.kwargs["activation_fn"], Identity)
    assert model.predict.call_args.kwargs["apply_softmax"] is False
    assert [result.original_rank for result in results] == [20, 19, 17, 18, 16]
    assert [(result.new_rank, result.rank_movement) for result in results] == [
        (1, 19), (2, 17), (3, 14), (4, 14), (5, 11),
    ]
    assert results[0].raw_logit == 5.0
    assert results[0].normalized_score == pytest.approx(0.993307149)
    assert results[-1].distance == candidates[15].distance


def test_reranker_does_not_load_model_for_empty_candidates(monkeypatch):
    loader = Mock()
    monkeypatch.setattr("src.reranker.CrossEncoder", loader)
    assert Reranker().rerank("question", []) == []
    loader.assert_not_called()
