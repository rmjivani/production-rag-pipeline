"""Typed data exchanged by the CloudResolve pipeline."""

from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl, field_validator


class Route(StrEnum):
    INTERNAL_RAG = "INTERNAL_RAG"
    WEB_FALLBACK = "WEB_FALLBACK"


class Stage(StrEnum):
    REWRITE = "Rewrite"
    RETRIEVE = "Vector retrieval"
    RERANK = "Cross-encoder reranking"
    WEB_SEARCH = "Web search"
    GENERATE = "Answer synthesis"


class PipelineStatus(StrEnum):
    COMPLETE = "complete"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    WEB_CONSENT_REQUIRED = "web_consent_required"
    INVALID_QUERY = "invalid_query"
    FAILED = "failed"


class ConversationTurn(BaseModel):
    original_query: str
    rewritten_query: str


class SourceMetadata(BaseModel):
    document: str
    title: str
    section: str


class RetrievedChunk(BaseModel):
    chunk_id: str
    text: str
    source: SourceMetadata
    distance: float = Field(allow_inf_nan=False)
    original_rank: int = Field(ge=1)


class RankedChunk(RetrievedChunk):
    raw_logit: float = Field(allow_inf_nan=False)
    normalized_score: float = Field(ge=0, le=1)
    new_rank: int = Field(ge=1)

    @property
    def rank_movement(self) -> int:
        """Positive movement means that the candidate moved up."""
        return self.original_rank - self.new_rank


class WebResult(BaseModel):
    title: str = Field(min_length=1)
    url: HttpUrl
    snippet: str = Field(min_length=1)

    @field_validator("url")
    @classmethod
    def reject_credentials(cls, url: HttpUrl) -> HttpUrl:
        if url.username is not None or url.password is not None:
            raise ValueError("Source URLs cannot contain credentials.")
        return url


class Citation(BaseModel):
    citation_id: str
    text: str
    internal_source: SourceMetadata | None = None
    web_url: HttpUrl | None = None
    web_title: str | None = None


class AnswerParagraph(BaseModel):
    text: str
    citation_ids: list[str]


class RetrievalTelemetry(BaseModel):
    distance_metric: str = "cosine"
    retrieved_count: int = 0
    scored_count: int = 0
    retained_count: int = 0
    stage_ms: dict[Stage, float] = Field(default_factory=dict)
    total_ms: float = 0.0


class RAGResponse(BaseModel):
    original_query: str
    rewritten_query: str | None = None
    route: Route | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    threshold: float = Field(ge=0, le=1)
    candidates: list[RetrievedChunk] = Field(default_factory=list)
    ranked_chunks: list[RankedChunk] = Field(default_factory=list)
    web_results: list[WebResult] = Field(default_factory=list)
    paragraphs: list[AnswerParagraph] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    telemetry: RetrievalTelemetry = Field(default_factory=RetrievalTelemetry)
    status: PipelineStatus = PipelineStatus.COMPLETE
    message: str | None = None
    failed_stage: Stage | None = None

    @property
    def answer(self) -> str:
        """Plain-text answer with inline citation labels for non-UI callers."""
        return "\n\n".join(
            paragraph.text + "".join(f" [{label}]" for label in paragraph.citation_ids)
            for paragraph in self.paragraphs
        )
