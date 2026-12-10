"""Build and query the persistent OpenAI-embedded Chroma index."""

import hashlib
import re
from pathlib import Path
from threading import Lock

import chromadb
from chromadb.api.models.Collection import Collection
from openai import OpenAI

from src.config import EMBEDDING_MODEL, RETRIEVAL_LIMIT, ROOT, load_settings
from src.schemas import RetrievedChunk, SourceMetadata


COLLECTION_NAME = "cloudresolve_openai_small_v1"
KNOWLEDGE_BASE = ROOT / "knowledge_base"
SECTION_HEADING = re.compile(r"^## (.+)$", re.MULTILINE)


def load_chunks(directory: Path) -> dict[str, tuple[str, SourceMetadata]]:
    if not directory.is_dir():
        raise ValueError("The knowledge base directory does not exist.")
    chunks = {}
    for path in sorted(directory.glob("*.md")):
        markdown = path.read_text(encoding="utf-8")
        first_line = markdown.partition("\n")[0]
        title = first_line.removeprefix("# ").strip()
        if not first_line.startswith("# ") or not title:
            raise ValueError(f"{path.name} requires a document title.")
        if not SECTION_HEADING.search(markdown):
            raise ValueError(f"{path.name} requires at least one section.")
        parts = SECTION_HEADING.split(markdown)
        for section, body in zip(parts[1::2], parts[2::2], strict=True):
            section = section.strip()
            if not section or not body.strip():
                raise ValueError(f"{path.name} contains an empty section.")
            chunk_id = hashlib.sha256(f"{path.name}\n{section}".encode()).hexdigest()
            if chunk_id in chunks:
                raise ValueError(f"{path.name} contains a duplicate section title.")
            source = SourceMetadata(document=path.name, title=title, section=section)
            text = f"Fictional CloudResolve documentation | {title} | {section}\n\n{body.strip()}"
            chunks[chunk_id] = (text, source)
    return chunks


class ChromaRetriever:
    def __init__(
        self, client: OpenAI, chroma_path: Path, knowledge_base: Path = KNOWLEDGE_BASE
    ) -> None:
        self.client = client
        self.chroma_path = chroma_path
        self.knowledge_base = knowledge_base
        self._lock = Lock()
        self._collection: Collection | None = None

    def _embed(self, texts: list[str]) -> list[list[float]]:
        response = self.client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
        ordered = sorted(response.data, key=lambda item: item.index)
        if [item.index for item in ordered] != list(range(len(texts))):
            raise ValueError("The embedding provider returned an incomplete batch.")
        return [item.embedding for item in ordered]

    def ensure_index(self) -> int:
        """Refresh changed chunks once per retriever and prune obsolete IDs after upsert."""
        with self._lock:
            if self._collection is not None:
                return self._collection.count()

            chunks = load_chunks(self.knowledge_base)
            database = chromadb.PersistentClient(
                path=str(self.chroma_path),
                settings=chromadb.Settings(anonymized_telemetry=False),
            )
            collection = database.get_or_create_collection(
                name=COLLECTION_NAME,
                embedding_function=None,
                configuration={"hnsw": {"space": "cosine"}},
            )
            stored = collection.get(include=["metadatas"])
            checksums = {
                chunk_id: metadata.get("content_sha256")
                for chunk_id, metadata in zip(
                    stored["ids"], stored["metadatas"] or [], strict=True
                )
            }
            pending = []
            for chunk_id, (text, source) in chunks.items():
                checksum = hashlib.sha256(text.encode()).hexdigest()
                if checksums.get(chunk_id) != checksum:
                    metadata = source.model_dump() | {"content_sha256": checksum}
                    pending.append((chunk_id, text, metadata))

            for offset in range(0, len(pending), 64):
                ids, documents, metadatas = zip(*pending[offset : offset + 64], strict=True)
                collection.upsert(
                    ids=list(ids),
                    documents=list(documents),
                    metadatas=list(metadatas),
                    embeddings=self._embed(list(documents)),
                )
            stale_ids = list(checksums.keys() - chunks.keys())
            if stale_ids:
                collection.delete(ids=stale_ids)
            self._collection = collection
            return collection.count()

    def retrieve(self, query: str) -> list[RetrievedChunk]:
        if self._collection is None:
            self.ensure_index()
        collection = self._collection
        assert collection is not None
        count = collection.count()
        if count == 0:
            return []
        result = collection.query(
            query_embeddings=self._embed([query]),
            n_results=min(RETRIEVAL_LIMIT, count),
            include=["documents", "metadatas", "distances"],
        )
        rows = zip(
            result["ids"][0],
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
            strict=True,
        )
        return [
            RetrievedChunk(
                chunk_id=chunk_id,
                text=document,
                source=SourceMetadata.model_validate(metadata),
                distance=distance,
                original_rank=rank,
            )
            for rank, (chunk_id, document, metadata, distance) in enumerate(rows, start=1)
        ]


def main() -> None:
    try:
        settings = load_settings()
        retriever = ChromaRetriever(settings.openai_client(), settings.chroma_path)
        count = retriever.ensure_index()
    except Exception as error:
        raise SystemExit(
            f"Index preparation failed ({type(error).__name__}). "
            "Check OpenAI configuration, connectivity, the knowledge base, and Chroma storage."
        ) from None
    print(f"Chroma index ready with {count} fictional documentation chunks.")


if __name__ == "__main__":
    main()
