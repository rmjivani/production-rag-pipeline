"""Streamlit interface for the CloudResolve baseline."""

from __future__ import annotations

from html import escape
from typing import TYPE_CHECKING

import streamlit as st

from src.config import MAX_QUERY_LENGTH, load_settings
from src.schemas import Citation, ConversationTurn, PipelineStatus, RAGResponse, Stage

if TYPE_CHECKING:
    from src.pipeline import RAGPipeline


CITATION_CSS = """
<style>
.cloudresolve-answer > div { position: relative; margin-bottom: 0.85rem; white-space: pre-line; }
.cloudresolve-citation { display: inline-block; margin-inline: 0.12rem; }
.cloudresolve-citation > summary {
    cursor: pointer; display: inline; text-decoration: underline; font-weight: 600;
}
.cloudresolve-citation[open] > summary { outline: 1px solid currentColor; border-radius: 0.2rem; }
.cloudresolve-evidence {
    position: absolute; z-index: 10; inset-inline-start: 0;
    margin-top: 0.35rem; padding: 0.75rem; width: min(36rem, 100%); box-sizing: border-box;
    background: var(--st-background-color, Canvas);
    border: 1px solid currentColor; border-radius: 0.5rem; white-space: pre-wrap;
    line-height: 1.5; overflow-wrap: anywhere; max-height: 18rem; overflow-y: auto;
}
</style>
"""


@st.cache_resource(show_spinner=False)
def get_pipeline() -> RAGPipeline:
    from src.pipeline import RAGPipeline

    return RAGPipeline.from_settings(load_settings())


def submit(question: str, history: list[ConversationTurn], *, allow_web: bool) -> RAGResponse | None:
    with st.spinner("Retrieving evidence and preparing a cited answer…"):
        try:
            pipeline = get_pipeline()
        except ValueError as error:
            st.error(str(error))
            return None
        return pipeline.run(question, history, allow_web=allow_web)


def citation_html(citation: Citation) -> str:
    label = escape(f"[{citation.citation_id}]")
    if citation.internal_source is not None:
        source = citation.internal_source
        heading = escape(f"{source.title} · {source.section}")
        filename = escape(source.document)
        return (
            '<details class="cloudresolve-citation">'
            f'<summary aria-label="Open source {label}">{label}</summary>'
            f'<span class="cloudresolve-evidence"><strong>{heading}</strong><br>'
            f'{filename}<br><br>{escape(citation.text)}</span></details>'
        )
    url = escape(str(citation.web_url), quote=True)
    title = escape(citation.web_title or "Web source", quote=True)
    return f' <a href="{url}" title="{title}" target="_blank" rel="noopener noreferrer">{label}</a>'


def show_answer(response: RAGResponse) -> None:
    citations = {citation.citation_id: citation for citation in response.citations}
    paragraphs = []
    for paragraph in response.paragraphs:
        references = "".join(citation_html(citations[label]) for label in paragraph.citation_ids)
        paragraphs.append(f"<div>{escape(paragraph.text)} {references}</div>")
    st.html('<div class="cloudresolve-answer">' + "".join(paragraphs) + "</div>")


def show_response(response: RAGResponse) -> None:
    route_col, confidence_col, latency_col = st.columns(3)
    route_col.metric("Route", response.route.value if response.route else "Pending")
    confidence_col.metric(
        "Normalized confidence",
        f"{response.confidence:.3f}" if response.confidence is not None else "Unavailable",
    )
    latency_col.metric("Pipeline latency", f"{response.telemetry.total_ms:,.0f} ms")
    if response.confidence is not None:
        st.progress(response.confidence, text=f"Internal routing threshold {response.threshold:.2f}")
    else:
        st.caption(f"Internal routing threshold {response.threshold:.2f}")

    if response.status in (PipelineStatus.FAILED, PipelineStatus.INVALID_QUERY):
        st.error(response.message)
    elif response.status in (PipelineStatus.INSUFFICIENT_EVIDENCE, PipelineStatus.WEB_CONSENT_REQUIRED):
        st.warning(response.message)
    else:
        show_answer(response)

    with st.expander("Original and transformed queries"):
        st.caption("Original query")
        st.text(response.original_query)
        st.caption("Transformed query")
        st.text(response.rewritten_query or "Unavailable")

    if response.candidates:
        with st.expander(f"Stage 1 · {len(response.candidates)} vector candidates"):
            st.dataframe(
                [
                    {
                        "Rank": chunk.original_rank,
                        "Document": chunk.source.title,
                        "Section": chunk.source.section,
                        "Cosine distance": chunk.distance,
                    }
                    for chunk in response.candidates
                ],
                column_config={"Cosine distance": st.column_config.NumberColumn(format="%.8f")},
                hide_index=True,
            )

    if response.ranked_chunks:
        with st.expander(f"Stage 2 · Top {len(response.ranked_chunks)} reranked candidates"):
            st.dataframe(
                [
                    {
                        "New rank": chunk.new_rank,
                        "Original rank": chunk.original_rank,
                        "Rank movement": chunk.rank_movement,
                        "Document": chunk.source.title,
                        "Section": chunk.source.section,
                        "Raw logit": chunk.raw_logit,
                        "Normalized score": chunk.normalized_score,
                    }
                    for chunk in response.ranked_chunks
                ],
                column_config={
                    "Raw logit": st.column_config.NumberColumn(format="%.8f"),
                    "Normalized score": st.column_config.NumberColumn(format="%.8f"),
                },
                hide_index=True,
            )
            st.caption("Positive movement means the candidate moved up.")

    if Stage.WEB_SEARCH in response.telemetry.stage_ms:
        with st.expander(f"Web fallback snippets · {len(response.web_results)}"):
            if not response.web_results:
                st.caption("No usable search results were returned.")
            for result in response.web_results:
                url = escape(str(result.url), quote=True)
                title = escape(result.title)
                st.html(f'<a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a>')
                st.text(result.snippet)

    with st.expander("Stage latency"):
        if response.telemetry.stage_ms:
            st.dataframe(
                [
                    {"Stage": stage.value, "Latency (ms)": latency}
                    for stage, latency in response.telemetry.stage_ms.items()
                ],
                column_config={"Latency (ms)": st.column_config.NumberColumn(format="%.2f")},
                hide_index=True,
            )
        else:
            st.caption("No provider stages ran.")


def question_form(key: str, label: str) -> tuple[str, bool, bool]:
    with st.form(key, clear_on_submit=True):
        question = st.text_input(label, max_chars=MAX_QUERY_LENGTH)
        internal = st.form_submit_button("Search", type="primary")
        public = st.form_submit_button(
            "Allow web fallback",
            help="If internal confidence is low, send this exact question to public search. Use public text only.",
        )
    return question, internal or public, public


def main() -> None:
    st.set_page_config(page_title="CloudResolve", page_icon="☁️", layout="wide")
    st.html(CITATION_CSS)
    st.title("CloudResolve")
    st.caption("Infrastructure knowledge assistant · Fictional enterprise demonstration")
    mode = st.sidebar.radio("Mode", ["Standard search", "Conversation"])
    st.sidebar.caption("Allow web fallback sends only the typed question to public search when internal confidence is low.")

    if mode == "Standard search":
        question, submitted, allow_web = question_form("standard_search", "Infrastructure question")
        if submitted:
            st.session_state.standard_response = submit(question, [], allow_web=allow_web)
        if response := st.session_state.get("standard_response"):
            show_response(response)
        return

    if "conversation" not in st.session_state:
        st.session_state.conversation = []
    if st.sidebar.button("Reset conversation"):
        st.session_state.conversation = []
    conversation: list[RAGResponse] = st.session_state.conversation
    for response in conversation:
        with st.chat_message("user"):
            st.text(response.original_query)
        with st.chat_message("assistant"):
            show_response(response)
    question, submitted, allow_web = question_form("conversation_search", "Ask an infrastructure question")
    if submitted:
        history = [
            ConversationTurn(
                original_query=response.original_query, rewritten_query=response.rewritten_query
            )
            for response in conversation
            if response.rewritten_query is not None
        ][-6:]
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            if response := submit(question, history, allow_web=allow_web):
                conversation.append(response)
                show_response(response)


if __name__ == "__main__":
    main()
