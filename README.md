# Polymer Review MVP

`Polymer Review MVP` is a minimal end-to-end project for building evidence-grounded polymer literature reviews from a keyword.

It implements the first usable pipeline:

1. Search papers from `OpenAlex`
2. Expand a citation network from seed papers
3. Store papers and citation edges in a local database
4. Extract structured evidence from title and abstract
5. Synthesize an evidence-grounded review draft
6. Upload PDFs, parse full-text sections, and attach evidence spans

This repository is intentionally scoped as an MVP. It is designed to be easy to run locally and easy to extend into:

- `React + FastAPI` web application
- `Postgres + pgvector`
- PDF full-text parsing with `GROBID`
- richer domain ontologies for polymers
- stronger ranking, novelty, and gap-detection models

## Architecture

System design and schema rationale live in [docs/system-design.md](/Users/lucasshan/Desktop/polymer/docs/system-design.md).

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
npm --prefix frontend install
cp .env.example .env
uvicorn polymer_review.main:app --reload
```

The server starts at `http://127.0.0.1:8000`.

For frontend development:

```bash
npm --prefix frontend run dev
```

The React app starts at `http://127.0.0.1:5173` and proxies API requests to the FastAPI server.
The interface is now Chinese-first and includes:

- keyword search and citation expansion
- PDF upload and full-text section parsing
- normalized method/material extraction
- evidence-grounded review generation

To build the frontend for FastAPI static serving:

```bash
npm --prefix frontend run build
```

After that, `http://127.0.0.1:8000/` serves the built React app.

## Environment Variables

```bash
DATABASE_URL=sqlite:///./polymer_review.db
OPENALEX_BASE_URL=https://api.openalex.org
OPENALEX_MAILTO=
OPENAI_API_KEY=
OPENAI_BASE_URL=
OPENAI_MODEL=gpt-4.1-mini
OPENAI_MODELS=gpt-4.1-mini,gpt-4.1
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_MODELS=deepseek-chat,deepseek-reasoner
MOONSHOT_API_KEY=
MOONSHOT_BASE_URL=https://api.moonshot.cn/v1
MOONSHOT_MODEL=moonshot-v1-8k
MOONSHOT_MODELS=moonshot-v1-8k,kimi-k2.5,kimi-k2-0905-preview,kimi-k2-thinking
DOUBAO_API_KEY=
DOUBAO_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
DOUBAO_MODEL=doubao-seed-1-6-251015
DOUBAO_MODELS=doubao-seed-1-6-251015
QWEN_API_KEY=
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=qwen-plus
QWEN_MODELS=qwen-plus,qwen3-max,qwen-flash
DEFAULT_LLM_PROVIDER=openai
DEFAULT_SEARCH_RESULTS=20
DEFAULT_EXPANSION_LIMIT=8
DEFAULT_EXTRACTION_LIMIT=10
```

`OPENAI_API_KEY` is optional. If not configured, the extraction pipeline uses a deterministic heuristic extractor so the MVP remains runnable.
If configured, OpenAI is used for:

- structured extraction from abstracts or parsed full text
- Chinese outline generation
- Chinese review draft generation

The backend now supports multiple providers through a unified OpenAI-compatible client layer:

- `OpenAI`
- `DeepSeek`
- `Kimi / Moonshot`
- `Doubao / Volcengine Ark`
- `Qwen / DashScope`

Keys are configured only on the backend. The frontend only exposes provider and model selectors.

### Multi-Provider LLM Configuration

Use `.env` to configure keys and model catalogs. Example:

```bash
DEEPSEEK_API_KEY=your_deepseek_key
MOONSHOT_API_KEY=your_moonshot_key
DOUBAO_API_KEY=your_ark_key
QWEN_API_KEY=your_dashscope_key
DEFAULT_LLM_PROVIDER=deepseek
```

The frontend calls `GET /api/v1/llm/providers` to load available providers and model options.
For `Doubao / Ark`, you can also put an inference endpoint ID into `DOUBAO_MODEL` or `DOUBAO_MODELS` if your account is using endpoint-based access.

### Paper Source and Detail View

Paper metadata currently comes from `OpenAlex`, then gets stored in the local database.

- Candidate paper list: click a paper card in the web UI
- Detail API: `GET /api/v1/papers/{paper_id}`
- PDF upload and parsing: `POST /api/v1/papers/{paper_id}/upload-pdf`

## Main Endpoints

### Health

```bash
curl http://127.0.0.1:8000/health
```

### Search papers

```bash
curl -X POST http://127.0.0.1:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{"keyword":"self-healing polymer electrolyte","max_results":10}'
```

### Expand the literature network

```bash
curl -X POST http://127.0.0.1:8000/api/v1/network/expand \
  -H "Content-Type: application/json" \
  -d '{"keyword":"self-healing polymer electrolyte","max_seed_papers":5,"max_references_per_seed":5,"max_citing_per_seed":5}'
```

### Run structured extraction

```bash
curl -X POST http://127.0.0.1:8000/api/v1/extractions/run \
  -H "Content-Type: application/json" \
  -d '{"keyword":"self-healing polymer electrolyte","max_papers":5,"use_llm":false}'
```

### Build a review in one shot

```bash
curl -X POST http://127.0.0.1:8000/api/v1/reviews/build \
  -H "Content-Type: application/json" \
  -d '{"keyword":"self-healing polymer electrolyte","search_max_results":10,"max_seed_papers":5,"max_references_per_seed":4,"max_citing_per_seed":4,"extraction_paper_limit":5,"use_llm":false}'
```

### Upload a PDF for full-text parsing

```bash
curl -X POST http://127.0.0.1:8000/api/v1/papers/1/upload-pdf \
  -F "file=@/absolute/path/to/paper.pdf"
```

### Run tests

```bash
python3 -m pytest -q
npm --prefix frontend run build
```

## Repository Layout

```text
docs/
  system-design.md
src/polymer_review/
  clients/openalex.py
  services/ingest.py
  services/extractor.py
  services/review.py
  config.py
  db.py
  main.py
  models.py
  schemas.py
tests/
  test_review.py
frontend/
  src/App.tsx
  src/api.ts
  src/types.ts
```

## Next Upgrades

1. Add `GROBID` to parse PDFs into structured sections.
2. Add a polymer ontology for materials, methods, and properties.
3. Add `pgvector` embeddings for semantic reranking.
4. Add claim-to-evidence validation before final review generation.
