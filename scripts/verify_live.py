"""Run the CloudResolve demonstration against the configured live providers."""

import json
import sys

from src.config import load_settings
from src.pipeline import RAGPipeline
from src.schemas import ConversationTurn, PipelineStatus, Route


WORKERS = "What CPU, memory, and disk do Alder's Kubernetes worker nodes require?"
FOLLOW_UP = "Which production subnets should they use?"
ROLLBACK = "When do we abort a production canary and revert the image digest?"
PUBLIC_QUERIES = ("What causes the aurora borealis?", "Aurora borealis")


def show(result):
    print(json.dumps({
        "query": result.original_query,
        "transformed_query": result.rewritten_query,
        "route": result.route,
        "status": result.status,
        "threshold": result.threshold,
        "confidence": result.confidence,
        "telemetry": result.telemetry.model_dump(mode="json"),
        "answer": result.answer,
        "citations": [
            {
                "id": citation.citation_id,
                "url": str(citation.web_url) if citation.web_url else None,
                "internal": citation.internal_source.model_dump() if citation.internal_source else None,
            }
            for citation in result.citations
        ],
        "web_results": [hit.model_dump(mode="json") for hit in result.web_results],
        "note": result.message,
    }, ensure_ascii=False), flush=True)


def main() -> int:
    settings = load_settings()
    print(f"Web provider: {settings.web_search_provider}, DDGS engines: {settings.ddgs_backends}", flush=True)
    pipeline = RAGPipeline.from_settings(settings)
    workers = pipeline.run(WORKERS)
    show(workers)
    history = [ConversationTurn(original_query=WORKERS, rewritten_query=workers.rewritten_query or WORKERS)]
    follow_up = pipeline.run(FOLLOW_UP, history)
    show(follow_up)
    rollback = pipeline.run(ROLLBACK)
    show(rollback)

    external_cited = False
    for question in PUBLIC_QUERIES:
        external = pipeline.run(question, allow_web=True)
        show(external)
        external_cited = external.status == PipelineStatus.COMPLETE and any(
            citation.web_url for citation in external.citations
        )
        if external_cited:
            break

    checks = {
        "effective_threshold": settings.confidence_threshold == 0.50,
        "internal_retrieval_and_synthesis": workers.status == PipelineStatus.COMPLETE
        and workers.route == Route.INTERNAL_RAG
        and workers.telemetry.retrieved_count == workers.telemetry.scored_count == 20
        and workers.telemetry.retained_count == 5
        and any(citation.internal_source for citation in workers.citations),
        "contextual_follow_up": follow_up.status == PipelineStatus.COMPLETE
        and "worker nodes" in (follow_up.rewritten_query or "").lower(),
        "rollback_boundary": rollback.status == PipelineStatus.COMPLETE
        and "p95 latency reaches 400 ms" in rollback.answer,
        "public_fallback_with_live_citations": external_cited and external.route == Route.WEB_FALLBACK,
    }
    print(json.dumps(checks), flush=True)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
