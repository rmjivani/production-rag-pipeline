"""Measure fallback routing on a labeled benchmark using the live retrieval stack."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from src.config import EMBEDDING_MODEL, RERANK_MODEL, ROOT, load_settings
from src.reranker import Reranker, select_route
from src.retriever import ChromaRetriever
from src.schemas import Route


BENCHMARK = (
    (Route.INTERNAL_RAG, "What CPU, memory, and disk do Alder's Kubernetes worker nodes require?"),
    (Route.INTERNAL_RAG, "Which production subnets should the Kubernetes workers use?"),
    (Route.INTERNAL_RAG, "How can I verify that database subnets have no default internet route?"),
    (Route.INTERNAL_RAG, "Which Terraform CLI and AWS provider versions does our infrastructure CI support?"),
    (Route.INTERNAL_RAG, "How do I restore our Terraform state from an older S3 version?"),
    (Route.INTERNAL_RAG, "When do we abort a production canary and revert the image digest?"),
    (Route.INTERNAL_RAG, "What approvals do I need for the ProductionBreakGlass role?"),
    (Route.INTERNAL_RAG, "How do I assign an IAM role to a Kubernetes service account with v2.7.1?"),
    (Route.INTERNAL_RAG, "How long do we keep VPC flow logs and application logs?"),
    (Route.INTERNAL_RAG, "What is the response and update cadence for a SEV2 incident?"),
    (Route.INTERNAL_RAG, "Which tags are required to allocate infrastructure costs?"),
    (Route.INTERNAL_RAG, "What is the lifecycle policy for billable sandbox resources?"),
    (Route.WEB_FALLBACK, "What causes the aurora borealis?"),
    (Route.WEB_FALLBACK, "How do I bake sourdough bread without a Dutch oven?"),
    (Route.WEB_FALLBACK, "Who directed the film Spirited Away?"),
    (Route.WEB_FALLBACK, "What is the difference between a violin and a viola?"),
    (Route.WEB_FALLBACK, "What are the visa requirements to visit Japan as a Canadian citizen?"),
    (Route.WEB_FALLBACK, "What is the history of the Seattle Space Needle?"),
    (Route.WEB_FALLBACK, "How can I render a chart in Microsoft PowerPoint?"),
    (Route.WEB_FALLBACK, "What are the current Google Cloud Cloud Run request pricing tiers?"),
    (Route.WEB_FALLBACK, "How do Azure subscription management groups inherit Azure Policy?"),
    (Route.WEB_FALLBACK, "How do I configure storage classes for a local k3d cluster?"),
    (Route.WEB_FALLBACK, "What are the official Kubernetes Gateway API conformance profiles?"),
    (Route.WEB_FALLBACK, "How do I create a GitLab runner on Windows Server 2025?"),
)
DEFAULT_THRESHOLDS = (0.30, 0.40, 0.50, 0.55, 0.60, 0.70, 0.80, 0.90)


def threshold_report(observations: list[dict], threshold: float) -> dict:
    in_domain = [row for row in observations if row["expected_route"] == Route.INTERNAL_RAG]
    out_of_domain = [row for row in observations if row["expected_route"] == Route.WEB_FALLBACK]
    false_positives = sum(
        select_route(row["confidence"], threshold) == Route.WEB_FALLBACK for row in in_domain
    )
    false_negatives = sum(
        select_route(row["confidence"], threshold) == Route.INTERNAL_RAG for row in out_of_domain
    )
    return {
        "threshold": threshold,
        "in_domain_count": len(in_domain),
        "out_of_domain_count": len(out_of_domain),
        "false_positive_fallbacks": false_positives,
        "false_negative_fallbacks": false_negatives,
        "false_positive_fallback_rate": false_positives / len(in_domain),
        "false_negative_fallback_rate": false_negatives / len(out_of_domain),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thresholds", nargs="+", type=float, default=DEFAULT_THRESHOLDS)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    if any(not 0 <= threshold <= 1 for threshold in args.thresholds):
        parser.error("thresholds must be between 0 and 1")

    observations = []
    try:
        settings = load_settings()
        retriever = ChromaRetriever(settings.openai_client(), settings.chroma_path)
        index_count = retriever.ensure_index()
        reranker = Reranker()
        for expected_route, query in BENCHMARK:
            started = perf_counter()
            candidates = retriever.retrieve(query)
            ranked = reranker.rerank(query, candidates)
            observations.append(
                {
                    "query": query,
                    "expected_route": expected_route,
                    "candidate_count": len(candidates),
                    "confidence": ranked[0].normalized_score if ranked else None,
                    "top_chunk": ranked[0].model_dump() if ranked else None,
                    "retrieval_reranking_ms": (perf_counter() - started) * 1000,
                }
            )
    except Exception as error:
        raise SystemExit(
            f"Calibration stopped ({type(error).__name__}). "
            "Check provider access, the model cache, and Chroma storage. No report was written."
        ) from None

    thresholds = sorted(set(args.thresholds))
    for row in observations:
        row["routes_by_threshold"] = {
            str(threshold): select_route(row["confidence"], threshold) for threshold in thresholds
        }

    now = datetime.now(timezone.utc)
    report = {
        "measured_at_utc": now.isoformat(),
        "embedding_model": EMBEDDING_MODEL,
        "reranker_model": RERANK_MODEL,
        "index_chunk_count": index_count,
        "confidence_definition": "Sigmoid of the highest cross-encoder logit, or null for no candidates.",
        "threshold_reports": [threshold_report(observations, threshold) for threshold in thresholds],
        "observations": observations,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / f"threshold-calibration-{now:%Y%m%dT%H%M%S%fZ}.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote measured calibration results to {output}")
    for row in report["threshold_reports"]:
        print(
            f"Threshold {row['threshold']:.2f} | "
            f"false-positive fallback {row['false_positive_fallback_rate']:.1%} | "
            f"false-negative fallback {row['false_negative_fallback_rate']:.1%}"
        )


if __name__ == "__main__":
    main()
