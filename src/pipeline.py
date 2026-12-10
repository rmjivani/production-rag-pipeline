"""End-to-end CloudResolve orchestration."""

import logging
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from time import perf_counter

from src.config import DEFAULT_THRESHOLD, MAX_QUERY_LENGTH, Settings
from src.generator import AnswerGenerator
from src.reranker import Reranker, select_route
from src.retriever import ChromaRetriever
from src.rewriter import QueryRewriter
from src.schemas import ConversationTurn, PipelineStatus, RAGResponse, Route, Stage
from src.web_fallback import WebFallback


LOGGER = logging.getLogger(__name__)
FAILURE_MESSAGES = {
    Stage.REWRITE: "The query could not be rewritten. Check OpenAI access or try a complete standalone question.",
    Stage.RETRIEVE: "The knowledge index could not be searched. Check OpenAI embeddings and Chroma storage.",
    Stage.RERANK: "The reranker could not score the candidates. Check Hugging Face access or the model cache.",
    Stage.WEB_SEARCH: "The configured web search failed. Check its availability and credentials.",
    Stage.GENERATE: "A cited answer could not be produced. Try rephrasing the question or retry later.",
}


@contextmanager
def record_stage(response: RAGResponse, stage: Stage) -> Iterator[None]:
    started = perf_counter()
    try:
        yield
    finally:
        response.telemetry.stage_ms[stage] = (perf_counter() - started) * 1000


class RAGPipeline:
    def __init__(
        self,
        rewriter: QueryRewriter,
        retriever: ChromaRetriever,
        reranker: Reranker,
        web: WebFallback,
        generator: AnswerGenerator,
        threshold: float = DEFAULT_THRESHOLD,
    ) -> None:
        if not 0 <= threshold <= 1:
            raise ValueError("Confidence threshold must be between 0 and 1.")
        self.rewriter = rewriter
        self.retriever = retriever
        self.reranker = reranker
        self.web = web
        self.generator = generator
        self.threshold = threshold

    @classmethod
    def from_settings(cls, settings: Settings) -> "RAGPipeline":
        client = settings.openai_client()
        return cls(
            QueryRewriter(client),
            ChromaRetriever(client, settings.chroma_path),
            Reranker(),
            WebFallback(provider=settings.web_search_provider, backends=settings.ddgs_backends,
                        tavily_api_key=settings.tavily_api_key),
            AnswerGenerator(client),
            settings.confidence_threshold,
        )

    def run(
        self, query: str, history: Sequence[ConversationTurn] = (), *, allow_web: bool = False
    ) -> RAGResponse:
        started = perf_counter()
        response = RAGResponse(original_query=query, threshold=self.threshold)
        question = query.strip()
        stage = Stage.REWRITE
        try:
            if not question or len(question) > MAX_QUERY_LENGTH:
                response.status = PipelineStatus.INVALID_QUERY
                response.message = f"Enter a question with 1–{MAX_QUERY_LENGTH} characters."
                return response

            with record_stage(response, stage):
                rewritten = self.rewriter.rewrite(question, history)
                response.rewritten_query = rewritten

            stage = Stage.RETRIEVE
            with record_stage(response, stage):
                response.candidates = self.retriever.retrieve(rewritten)
                response.telemetry.retrieved_count = len(response.candidates)

            stage = Stage.RERANK
            with record_stage(response, stage):
                response.ranked_chunks = self.reranker.rerank(rewritten, response.candidates)
                response.telemetry.scored_count = len(response.candidates)
                response.telemetry.retained_count = len(response.ranked_chunks)
                if response.ranked_chunks:
                    response.confidence = response.ranked_chunks[0].normalized_score
                response.route = select_route(response.confidence, response.threshold)

            if response.route == Route.WEB_FALLBACK:
                if not allow_web:
                    response.status = PipelineStatus.WEB_CONSENT_REQUIRED
                    response.message = (
                        "Internal relevance is too low. Submit a standalone public question "
                        "with Allow web fallback to use the configured public search provider."
                    )
                    return response
                stage = Stage.WEB_SEARCH
                with record_stage(response, stage):
                    response.web_results = self.web.search(question)

            stage = Stage.GENERATE
            with record_stage(response, stage):
                response.paragraphs, response.citations = self.generator.generate(
                    rewritten if response.route == Route.INTERNAL_RAG else question,
                    ranked_chunks=response.ranked_chunks if response.route == Route.INTERNAL_RAG else (),
                    web_results=response.web_results,
                )
            if not response.paragraphs:
                response.status = PipelineStatus.INSUFFICIENT_EVIDENCE
                response.message = "The selected sources did not provide enough usable evidence to answer."
        except Exception as error:
            LOGGER.warning("CloudResolve stage %s failed (%s)", stage, type(error).__name__)
            response.status = PipelineStatus.FAILED
            response.failed_stage = stage
            response.message = FAILURE_MESSAGES[stage]
        finally:
            response.telemetry.total_ms = (perf_counter() - started) * 1000
        return response
