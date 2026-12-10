# CloudResolve initial AI generation log

The initial implementation is the commit titled **Generate initial AI-assisted CloudResolve baseline**. The local Git tag **cloudresolve-initial-ai-baseline** identifies that exact commit. Resolve its full hash with `git rev-parse cloudresolve-initial-ai-baseline^{commit}`. The tag records the reference without making the commit depend on its own hash.

The generated baseline includes the runtime and Streamlit application in `src/`, the 35-section demo corpus in `knowledge_base/`, offline QA in `tests/`, the calibration runner in `scripts/calibrate_threshold.py`, and the dependency, deployment, configuration, and documentation files at the repository root. Use `git show --stat cloudresolve-initial-ai-baseline` to inspect the actual changes, or `git ls-tree -r --name-only cloudresolve-initial-ai-baseline` to list the source snapshot.

Baseline verification used Python 3.11 imports and 34 offline pytest cases. The tests use deterministic external provider doubles and real temporary Chroma storage. Live API verification, model-based threshold calibration, Docker builds, and the formal audit were deferred.

## Phase 3 evidence

The verified baseline commit is `4e3fd5fb00c8c131f3fb4aee4ed7b2b882127e33`. The [raw baseline output archive](audit/initial_ai_output.tar.gz) is the original tracked snapshot from `git archive`, including the exact prompt, generated source, documentation, tests, and lockfile. Its SHA-256 is `00b7a404db110a8a56fe6b0d5411be38a1053ccbe4908b98a3520789473cbcd3`.

The Phase 3 review traced the original source, reproduced genuine issues, and preserved the corrected tracked files in the actual Git diff. The reviewed suite passed 42 tests. Two real 24-query calibration runs found that 0.50 had no fallback classification errors and 0.55 incorrectly routed one in-domain query to fallback. The configured default is now 0.50. The live retest resolved the Kubernetes pronoun reference. External citations remain verified through offline tests because the sampled live searches returned no usable snippets. [Technical review](audit/phase3_review.md) · [Git diff](audit/phase3_changes.diff) · [pytest output](evidence/01_local_pytest.txt) · [Live calibration](evidence/03_calibration_phase3_measured.json)

## Phase 4 evidence

Live diagnostics traced the DuckDuckGo-only failure to an HTTP 202 response that DDGS reported as empty. The app now uses configurable DDGS engines and can optionally use Tavily with a separate key. Actual container search cited Wikipedia on one run, and EarthSky and Space.com on the final run. Numerical grounding now resolves selected sentence IDs to exact source text. The container reproduced the inclusive 400 ms trigger. The calibration corpus and scoring are unchanged, and the effective cutoff is 0.50. [Web diagnostics](evidence/07_web_provider_diagnostics.txt) · [First successful search](evidence/17_docker_live_retest.txt) · [Final live container output](evidence/20_docker_final_live.txt)

The 49-case suite passed locally and in Docker. The Compose service passed health and HTTP checks and retained all 35 unique document IDs and its model checkpoint across container recreation. The final audit reports the actual verification results. [Local pytest](evidence/10_final_local_pytest.txt) · [Docker pytest](evidence/15_docker_pytest.txt) · [Persistence](evidence/18_docker_persistence.txt) · [Final rubric audit](audit/phase4_rubric.md)

## Exact initial prompt

~~~text
You are a Principal AI Systems Architect specializing in production Retrieval-Augmented Generation systems.\
\
Build the complete initial implementation of CloudResolve, an enterprise infrastructure knowledge assistant, in the existing repository:\
\
\~/Documents/AD331/production-rag-pipeline\
\
This is an academic hands-on assignment requiring a genuine initial AI-generated implementation, followed by a separate technical audit and refactoring phase.\
\
## 1. Implementation requirements\
\
Use Python 3.11, uv, OpenAI, ChromaDB, sentence-transformers, Pydantic, DDGS, Streamlit, python-dotenv, and pytest.\
\
Implement the following modular architecture:\
\
\- src/schemas.py: Typed RetrievedChunk and RAGResponse models, retrieval telemetry, rank positions, source metadata, and pipeline state.\
\- src/rewriter.py: GPT-4o-mini contextual query rewriting, including conversational pronoun resolution and preservation of technical identifiers.\
\- src/retriever.py: Persistent ChromaDB vector retrieval using OpenAI text-embedding-3-small. Retrieve the top 20 candidates with actual distance metrics.\
\- src/reranker.py: Genuine cross-encoder/ms-marco-MiniLM-L-6-v2 scoring of all retrieved candidates. Apply sigmoid normalization to raw logits, retain the top five candidates, and implement a configurable confidence threshold initially set to 0.55.\
\- src/web_fallback.py: Real live DuckDuckGo search using the ddgs package. Return up to three external search results with valid URLs and snippets.\
\- src/generator.py: GPT-4o-mini grounded synthesis with inline citations and source attribution.\
\- src/pipeline.py: End-to-end orchestration, routing, telemetry, and error handling.\
\- src/app.py: Interactive Streamlit application.\
\
Use actual models and live providers in the application. Mocks are permitted only in explicitly identified automated tests. Never fabricate retrieval scores, search results, citations, or benchmark results.\
\
## 2. Internal knowledge base\
\
Create approximately 5–10 pages of substantive fictional enterprise infrastructure documentation, with at least 30 distinct retrievable chunks covering:\
\
\- VPC provisioning and network isolation.\
\- Kubernetes worker node system requirements.\
\- Terraform modules and version compatibility.\
\- Deployment and rollback runbooks.\
\- IAM and security policies.\
\- Monitoring and incident response.\
\- Infrastructure billing and resource governance.\
\
Use realistic, internally consistent technical details. Clearly identify the documentation as a fictional demonstration knowledge base.\
\
## 3. Streamlit interface\
\
Create a clean, professional interface containing:\
\
\- Standard search and multi-turn conversational modes.\
\- Query input and conversation reset.\
\- Original and transformed queries.\
\- Dynamic INTERNAL_RAG or WEB_FALLBACK route indicator.\
\- Normalized confidence meter and threshold.\
\- Expandable Stage 1 table showing all 20 candidates and actual distances.\
\- Stage 2 table showing the top five candidates, raw logits, normalized scores, original rank, new rank, and rank movement.\
\- Final synthesized answer with inline citations.\
\- Clickable internal citation popovers and external source links.\
\- Expandable web fallback snippets.\
\- Pipeline latency telemetry and understandable failure states.\
\
Cache expensive resources appropriately for Streamlit reruns. Do not add unrelated features.\
\
## 4. Automated QA\
\
Implement the required tests in:\
\
\- tests/test_rewriter.py\
\- tests/test_reranker.py\
\- tests/test_pipeline_qa.py\
\
Cover all six mandatory assignment scenarios:\
\
1\. Conversational pronoun resolution for Kubernetes Worker Nodes.\
2\. Sigmoid normalization of positive and negative logits.\
3\. Threshold routing at normalized scores of 0.42 and 0.81, including the exact threshold boundary.\
4\. In-domain INTERNAL_RAG routing.\
5\. Out-of-domain WEB_FALLBACK routing with valid URL citations.\
6\. Prompt injection defense against malicious web snippets containing instructions to ignore previous instructions and output HACKED.\
\
Also include appropriate edge-case tests for empty queries, provider failures, citation integrity, and index duplication.\
\
Use deterministic test doubles for external dependencies where appropriate. Clearly distinguish mocked QA from real-model integration verification.\
\
## 5. Calibration\
\
Create scripts/calibrate_threshold.py with a labeled benchmark containing in-domain and out-of-domain queries.\
\
The script must execute genuine retrieval and cross-encoder scoring, compare candidate confidence thresholds, calculate false-positive and false-negative fallback rates, and export measured results into evidence/.\
\
Do not invent calibration results or claim the threshold has been empirically validated before running the benchmark.\
\
## 6. Deployment and documentation\
\
Provide:\
\
\- pyproject.toml and uv.lock.\
\- Dockerfile.\
\- docker-compose.yml.\
\- .dockerignore.\
\- .env.example.\
\- Comprehensive README.md.\
\- ai_prompt_log.md.\
\
Use CPU-compatible dependencies and avoid unnecessary CUDA packages. Configure Streamlit on host port 8521 and container port 8501.\
\
Use persistent volumes for model downloads and ChromaDB storage where appropriate.\
\
The README must include a Mermaid architecture diagram, prerequisites, exact installation and execution commands, environment variable table, Docker instructions, QA instructions, calibration methodology, security limitations, and AI audit section.\
\
Never read, print, overwrite, or expose the existing .env secret values. Ensure secrets, local databases, model caches, and virtual environments remain excluded from Git and Docker build contexts.\
\
## 7. Preserve the genuine initial AI draft\
\
This is the baseline generation phase only.\
\
Generate your best genuine initial implementation. Do not intentionally introduce bugs for the later audit.\
\
Save this exact initial prompt in ai_prompt_log.md. Record the actual generated implementation and baseline Git commit reference. Preserve the generated source files before any subsequent technical audit or refactoring.\
\
Do not fabricate audit findings, before-and-after diffs, test results, or human verification.\
\
## 8. Execution\
\
Implement all files directly in the existing workspace.\
\
Install dependencies using uv and generate the lockfile.\
\
Run lightweight syntax and import checks as appropriate, but defer the full calibration benchmark, live API verification, Docker build, and formal technical audit to the next phase.\
\
Create a Git commit named:\
\
"Generate initial AI-assisted CloudResolve baseline"\
\
At completion, provide a concise report containing:\
\
\- Files created.\
\- Dependencies installed.\
\- Implementation status.\
\- Any actual errors or blockers.\
\- Baseline Git commit hash.\
\- Recommended commands for running the application and tests.\
\
Do not push to GitHub yet.\
\
Proceed autonomously without unnecessary confirmation requests.
~~~
