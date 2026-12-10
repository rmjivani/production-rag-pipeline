# CloudResolve

CloudResolve is a CPU-based infrastructure knowledge assistant with a fictional Alder Systems knowledge base. It uses OpenAI for query rewriting, embeddings, and answer generation, ChromaDB for persistent retrieval, and a local cross-encoder for reranking. When internal relevance falls below the configured threshold, the user can authorize a public search for that question.

## Architecture

```mermaid
flowchart TD
    UI["Streamlit search or conversation"] --> Rewrite["GPT-4o-mini standalone rewrite"]
    KB["Fictional Alder Systems documentation"] --> Index["Persistent ChromaDB cosine index"]
    Rewrite --> Retrieve["OpenAI embedding and 20 Chroma candidates"]
    Index --> Retrieve
    Retrieve --> Rerank["CPU MiniLM cross-encoder scores all candidates"]
    Rerank --> Gate{"Best sigmoid score meets threshold?"}
    Gate -->|Yes| Internal["INTERNAL_RAG · Top five internal chunks"]
    Gate -->|No or no candidates| Consent{"Public search authorized for this question?"}
    Consent -->|Yes| Web["WEB_FALLBACK · DDGS or Tavily snippets"]
    Consent -->|No| UI
    Web --> Screen["Quarantine instruction-like snippets"]
    Screen --> Generate["GPT-4o-mini grounded synthesis"]
    Internal --> Generate
    Generate --> Cite["Validate source IDs and render selected evidence verbatim"]
    Cite --> UI
```

- ChromaDB returns cosine distances, where lower values indicate a closer vector match. Stage 1 shows every candidate Chroma returns, up to 20.
- The cross-encoder scores every candidate on CPU. The application applies sigmoid once to each raw logit, keeps the top five, and uses the highest normalized score as its route confidence. The score expresses ranking relevance and should be interpreted separately from answer correctness.
- A best score equal to or greater than the threshold selects `INTERNAL_RAG`. A lower score or an empty candidate list selects `WEB_FALLBACK`. A provider failure stops the pipeline at the failed stage.
- Select **Search** for an internal-only request. Select **Allow web fallback** for a standalone public question. Authorized fallback sends only the typed question to the configured provider. Conversational rewrites and retrieved context stay out of that request.
- For quantities and operational conditions, the generator selects numbered source sentences. CloudResolve reproduces those sentences with their citations and rejects recognized quantitative or conditional paraphrases.
- The UI shows both queries, route, confidence, candidate ranks and distances, web snippets when applicable, stage timings, and cited answers. Internal references open excerpt popovers in the answer. External references open the URLs returned by search.

## Prerequisites

- Python 3.11 and [uv](https://docs.astral.sh/uv/getting-started/installation/). The locked macOS PyTorch wheel requires Apple silicon and macOS 14 or later.
- An OpenAI API key with access to `gpt-4o-mini` and `text-embedding-3-small`. Embedding and generation calls use the account's quota.
- Network access to OpenAI, Hugging Face for the first download of `cross-encoder/ms-marco-MiniLM-L-6-v2`, and the configured public search provider when web fallback runs.
- Docker with the Compose plugin for container use. The lockfile uses PyTorch's CPU index on Linux and Windows and the standard CPU-compatible wheel on macOS.

## Local installation and execution

Run from the repository root. The environment setup command creates a template only in a fresh checkout. Set an API key in that new file or export it in the shell. An existing `.env` can be used as-is.

```bash
uv python install 3.11
uv sync --locked --python 3.11
test -e .env || cp .env.example .env
uv run --locked python -m src.retriever
uv run --locked streamlit run src/app.py --server.address 127.0.0.1 --server.port 8521 --browser.gatherUsageStats false
```

Open [http://localhost:8521](http://localhost:8521). The explicit index command is optional. The app builds or refreshes the index on its first query and downloads the reranker weights on first use. Expect the first uncached request to take longer. Streamlit caches the shared pipeline resources and keeps conversation turns in session state.

The seven Markdown documents under `knowledge_base/` have 35 retrievable sections, one chunk per level-two heading. The index uses stable section IDs and content hashes. Unchanged sections reuse vectors, modified sections are upserted, and removed sections are pruned after successful updates. Restart Streamlit to pick up changes to documentation or settings. Run index maintenance or calibration against the same embedded Chroma directory with the Streamlit process stopped.

| Variable | Default | Use |
| --- | --- | --- |
| `OPENAI_API_KEY` | Required | OpenAI authentication at runtime. Process environment takes precedence over `.env`. |
| `CONFIDENCE_THRESHOLD` | `0.50` | Inclusive internal routing cutoff in the range 0 to 1. |
| `WEB_SEARCH_PROVIDER` | `ddgs` | Set to `tavily` to use the credentialed alternative. |
| `DDGS_BACKENDS` | `duckduckgo,yahoo,wikipedia` | Comma-separated engines. Set `duckduckgo` to use DuckDuckGo alone. |
| `TAVILY_API_KEY` | Unset | Required only if `WEB_SEARCH_PROVIDER=tavily`. Set it in the shell or local `.env`. |
| `CHROMA_PATH` | Repository `chroma_data/` | Persistent local Chroma directory. Compose uses `/data/chroma`. |
| `HF_HOME` | Hugging Face's local cache directory | Optional model cache override. Export it before launching the process. Compose uses `/models`. |

## Docker

Set `OPENAI_API_KEY` in the shell or in the local `.env`, then start Compose.

```bash
docker compose up -d --build --wait
docker compose logs -f cloudresolve
docker compose down
```

The app is available at [http://localhost:8521](http://localhost:8521). Compose binds host port 8521 on localhost to container port 8501. Named volumes persist Chroma data and model downloads across container replacement. The container runs as an unprivileged user and receives the API key only at runtime. The health probe checks Streamlit's own HTTP endpoint.

Run the same test suite in an isolated image without provider credentials. To verify the live flow against a running service, run the third command separately.

```bash
docker build --target test -t cloudresolve-tests .
docker run --rm --network none cloudresolve-tests
docker compose exec -T cloudresolve python -u - < scripts/verify_live.py
```

## Automated QA

```bash
uv sync --locked
uv run --locked pytest -v
```

All 49 tests passed locally and in the isolated Docker test image. The suite covers the Kubernetes worker conversation, logit normalization, routing at 0.42, the original 0.55 boundary, and 0.81, both routes, malicious snippet quarantine, empty input, provider failures, exact source comparisons, citation integrity, and stable indexing. It uses deterministic provider doubles and runs real ChromaDB against a temporary directory for index tests. [Local pytest](evidence/10_final_local_pytest.txt) · [Docker pytest](evidence/15_docker_pytest.txt)

For a demonstration, try “What CPU, memory, and disk do Alder's Kubernetes worker nodes require?” and in Conversation mode follow with “Which production subnets should they use?” To show the effect of the selected cutoff, try “When do we abort a production canary and revert the image digest?” For public fallback, use **Allow web fallback** with “Aurora borealis,” which returned a Wikipedia snippet and citation through DDGS in the container. “What causes the aurora borealis?” also returned cited results on the final container run. Search responses vary by backend and environment. [Container verification](evidence/20_docker_final_live.txt)

## Threshold calibration

```bash
uv run --locked python -m scripts.calibrate_threshold
uv run --locked python -m scripts.calibrate_threshold --thresholds 0.4 0.5 0.55 0.6 0.7
```

The script embeds and retrieves 20 candidates per query where available, reranks them with the genuine cross-encoder, and records the highest sigmoid score. Its 24 labeled standalone queries are split evenly across in-domain and out-of-domain topics and include infrastructure questions outside the fictional knowledge base. It reuses each observation across the threshold grid. Query rewriting, web search, and answer generation are outside this routing measurement.

- **False-positive fallback rate** is the fraction of in-domain queries incorrectly routed to the web.
- **False-negative fallback rate** is the fraction of out-of-domain queries incorrectly retained internally.

The script writes a timestamped JSON report in `evidence/` with labels, measured scores, candidate counts, top chunks, observed latencies, threshold decisions, confusion matrices, and the pinned cross-encoder revision. It recommends the cutoff that minimizes the sum of both fallback error rates, breaking ties by proximity to 0.55. An interrupted or failed provider run produces no complete report.

At **0.50**, all 12 internal and all 12 out-of-domain queries matched their labels. Both fallback error rates were 0%. At **0.55**, the false-positive fallback rate was 8.3% (1 of 12) and the false-negative fallback rate was 0%. Cutoffs 0.30 and 0.40 matched 0.50 on this benchmark. The deployment rollback question scored 0.523865 and accounted for the difference from 0.55. The 24 queries were also used to choose the cutoff. A separate labeled evaluation set is needed to estimate performance on new questions. [Measured results](evidence/03_calibration_phase3_measured.json)

## Security limitations

- This academic demo contains fictional infrastructure documentation. It has no user authentication, per-document authorization, or tenant isolation. Deploy it only in a trusted local environment.
- OpenAI receives query and conversation text for rewriting and receives the selected evidence for synthesis. The configured public search provider receives the typed text of authorized low-confidence requests. DDGS can send that text to several configured engines. Keep sensitive infrastructure information and credentials out of queries, and use public standalone text when authorizing fallback.
- Source instructions are treated as untrusted data. The app quarantines recognizable injection phrases, and answer validation checks that cited labels refer to supplied sources. Pattern filtering can miss novel attacks. A valid citation identifies the source sent to the model, and claims still need independent checking.
- Web answers rely on search snippets and HTTP(S) URL validation. The app does not fetch linked pages or verify their contents. Provider outages, blocked searches, and stale snippets can limit coverage.
- Review generated operational advice before acting. CloudResolve has no tool to apply infrastructure changes or run commands.

## AI baseline and audit

The initial implementation and exact generation prompt are preserved in Git. See [ai_prompt_log.md](ai_prompt_log.md) for the baseline reference and implementation inventory.

```bash
git show --stat cloudresolve-initial-ai-baseline
git rev-parse cloudresolve-initial-ai-baseline^{commit}
```

The Phase 3 audit addressed implicit external-query sharing, identifier boundary checks, encoded snippet filtering, stale index records after the final document was removed, and the missing Docker health probe. The Phase 4 audit records the live search diagnosis, exact numerical grounding correction, and deployment verification against the assignment rubric. [Phase 3 findings](audit/phase3_review.md) · [Phase 3 diff](audit/phase3_changes.diff) · [Final rubric audit](audit/phase4_rubric.md)
