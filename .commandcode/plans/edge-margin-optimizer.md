# Edge-Based Margin Optimizer & Automated Markdown Engine — Implementation Plan

## Architecture Overview

Five-layer pipeline, all on-premises:

```
DATA ACQUISITION → VECTOR RETRIEVAL → ORCHESTRATION → ISOLATED EXECUTION → OUTPUT
     │                    │                  │                │               │
 Goose+MCP           FAISS Flat          CodeAgent         E2B Sandbox     Markdown
 Playwright          weather+footfall    task planner      Firecracker     CSV → POS
 POS connector       analogues           per-category      multi-core
```

---

## Project File Structure

```
Stack4/
├── pyproject.toml
├── README.md
├── Makefile
│
├── config/
│   ├── settings.yaml            # Paths, API keys, thresholds
│   ├── categories.yaml          # outerwear, sportswear, accessories
│   └── competitors.yaml         # Competitor URLs + CSS selectors
│
├── src/
│   ├── __init__.py
│   │
│   ├── scrapers/                # DATA ACQUISITION
│   │   ├── __init__.py
│   │   ├── playwright_engine.py # Browser lifecycle, anti-detection
│   │   ├── competitor_extractors.py
│   │   ├── mcp_server.py        # Goose MCP extension
│   │   └── output_writer.py     # → data/raw/*.jsonl
│   │
│   ├── connectors/
│   │   ├── __init__.py
│   │   ├── pos_connector.py     # SQLite/CSV POS data reader
│   │   ├── weather_connector.py # Meteorological alerts
│   │   └── footfall_connector.py
│   │
│   ├── vector/                  # VECTOR RETRIEVAL
│   │   ├── __init__.py
│   │   ├── embedding_model.py   # all-MiniLM-L6-v2 via sentence-transformers
│   │   ├── index_builder.py     # FAISS Flat Index construction
│   │   ├── index_server.py      # Uvicorn+FastAPI service (port 8765, localhost)
│   │   ├── index_client.py      # httpx client for index queries
│   │   └── feature_encoder.py   # Encode weather + footfall → vector
│   │
│   ├── orchestrator/            # ORCHESTRATION (smolagents CodeAgent)
│   │   ├── __init__.py
│   │   ├── agent.py             # CodeAgent with tools: get_analogues, get_pos, execute_sandbox
│   │   ├── task_planner.py      # Split work into per-category tasks
│   │   ├── elasticity_builder.py
│   │   ├── prompt_templates.py
│   │   └── result_aggregator.py
│   │
│   ├── sandbox/                 # E2B SANDBOX (SECURITY BOUNDARY)
│   │   ├── __init__.py
│   │   ├── e2b_executor.py      # E2B SDK wrapper: fresh Firecracker VM per invocation
│   │   ├── script_templates/
│   │   │   ├── elasticity.py.j2 # Jinja2 template: Ep = ((Q2-Q1)/(Q2+Q1)) / ((P2-P1)/(P2+P1))
│   │   │   └── optimization.py.j2
│   │   └── validator.py         # Validate sandbox outputs
│   │
│   ├── engine/                  # PARALLEL EXECUTION
│   │   ├── __init__.py
│   │   ├── dispatcher.py        # ProcessPoolExecutor dispatch by category
│   │   ├── worker.py            # Single-category pipeline runner
│   │   └── supervisor.py        # Timeouts, retries, error handling
│   │
│   ├── output/
│   │   ├── __init__.py
│   │   ├── markdown_formatter.py
│   │   └── csv_exporter.py      # POS-consumable CSV
│   │
│   └── shared/
│       ├── __init__.py
│       ├── models.py            # Pydantic v2 schemas for all data contracts
│       ├── exceptions.py
│       ├── logging_config.py    # structlog setup
│       └── constants.py
│
├── data/                        # gitignored
│   ├── raw/                     # Goose scraper outputs
│   ├── processed/               # Parquet cleaned data
│   ├── index/                   # FAISS .faiss + .pkl metadata
│   └── outputs/                 # Markdown reports
│
├── scripts/
│   ├── rebuild_index.py
│   ├── run_pipeline.py          # Main CLI entry point
│   └── healthcheck.py
│
└── tests/
    ├── conftest.py
    ├── fixtures/                # Mock HTML, POS CSVs, weather samples
    ├── test_scrapers/
    ├── test_vector/
    ├── test_orchestrator/
    ├── test_sandbox/
    └── test_engine/
```

---

## Technology Choices

| Concern | Choice | Why |
|---------|--------|-----|
| Language | Python 3.11+ | smolagents, FAISS, Playwright all Python-first |
| Package Manager | uv + pyproject.toml | Fast, deterministic lockfiles |
| Scraping | Playwright (Python) | Full browser stealth support |
| MCP | `mcp` Python SDK | Goose CLI native interop |
| Agent | `smolagents.CodeAgent` | Hugging Face, tools-as-functions pattern |
| Vector DB | `faiss-cpu` (Flat Index) | On-prem, no GPU needed |
| Embeddings | `all-MiniLM-L6-v2` | 80MB, runs local, semantic weather matching |
| Sandbox | `e2b` Python SDK | Firecracker microVM isolation |
| Parallelism | `concurrent.futures.ProcessPoolExecutor` | Built-in, GIL isolation per category |
| Data | Parquet + JSONL | Columnar analytics + streaming writes |
| Index API | uvicorn + FastAPI | Local HTTP, auto-reload |
| Config | YAML + Pydantic v2 | Human-readable, validated at startup |
| Templating | Jinja2 | Sandbox script generation |
| Logging | structlog | Structured JSON to local files |

---

## Component Integration Patterns

### 1. Goose CLI MCP → Scraper

Goose CLI runs `mcp_server.py` as an MCP extension. The tool `scrape_competitor_prices` spins up Playwright, extracts prices from competitor URLs defined in `competitors.yaml`, and writes JSONL to `data/raw/`. This runs independently — the orchestrator reads `data/raw/` at pipeline start.

### 2. FAISS Index Server (long-running, localhost:8765)

- `POST /query` — accepts `{context: {weather, footfall, month}, k}` → returns top-k historical analogues with markdown % and elasticity
- `POST /rebuild` — rebuilds index from historical data
- `GET /health` — liveness check
- Client: `IndexClient` wraps httpx, used by the CodeAgent via a tool

### 3. smolagents CodeAgent Orchestration

The CodeAgent receives three data sources as tools:
- `get_competitor_prices()` — reads from `data/raw/`
- `get_pos_data(category)` — queries local POS connector
- `get_analogues(weather, footfall)` — queries FAISS via IndexClient
- `execute_sandbox(script, csv_data)` — dispatches to E2B (THE SECURITY BOUNDARY)

The agent plans the elasticity calculation strategy, generates per-category Python scripts, and dispatches them to the sandbox. **The generated script is NEVER exec()'d on the host** — it always goes through E2B.

### 4. E2B Sandbox Execution

`E2BExecutor.execute()` creates a fresh Firecracker microVM per invocation:
1. Write input CSV + generated script into sandbox filesystem
2. Execute `python /tmp/elasticity.py --input /tmp/input.csv --output /tmp/result.json`
3. Read `result.json` back
4. Destroy the microVM

The script template (`elasticity.py.j2`) wraps agent-generated code with safety guards — no `os`, `subprocess`, `socket`, or file access imports allowed.

### 5. Multi-Core Parallel Dispatch

`CategoryDispatcher.dispatch()` uses `ProcessPoolExecutor` with one worker per category. Each worker process:
1. Queries FAISS for category-specific analogues
2. Generates elasticity script via CodeAgent
3. Executes in its own E2B sandbox
4. Returns `OptimizationResult`

Categories run in parallel across available CPU cores.

---

## Data Flow (End to End)

```
1. CRON → Goose CLI runs scraper MCP → data/raw/competitor_prices.jsonl
2. User/CRON → run_pipeline.py
3. Pipeline loads competitor prices + POS data + weather alerts
4. FAISS index queried for historical analogues
5. CodeAgent plans per-category elasticity calculations
6. For each category (parallel):
   a. CodeAgent generates Python optimization script
   b. Script + category CSV → E2B Firecracker sandbox
   c. Ep = ((Q2-Q1)/(Q2+Q1)) / ((P2-P1)/(P2+P1)) computed in sandbox
   d. Optimal markdown % returned
7. Results aggregated → markdown report + POS CSV
8. Output written to data/outputs/
```

---

## Key Files to Implement (in order)

### Phase 1: Foundation
- `pyproject.toml` — dependencies
- `src/shared/models.py` — all Pydantic schemas (CompetitorPrice, POSRecord, WeatherAlert, AnalogueRequest, OptimizationResult, Category enum)
- `src/shared/constants.py`, `exceptions.py`, `logging_config.py`
- `config/settings.yaml`, `categories.yaml`, `competitors.yaml`

### Phase 2: Data Acquisition
- `src/scrapers/playwright_engine.py`
- `src/scrapers/competitor_extractors.py`
- `src/scrapers/output_writer.py`
- `src/scrapers/mcp_server.py`
- `src/connectors/pos_connector.py`
- `src/connectors/weather_connector.py`

### Phase 3: Vector Retrieval
- `src/vector/embedding_model.py`
- `src/vector/feature_encoder.py`
- `src/vector/index_builder.py`
- `src/vector/index_server.py`
- `src/vector/index_client.py`

### Phase 4: Sandbox
- `src/sandbox/script_templates/elasticity.py.j2`
- `src/sandbox/script_templates/optimization.py.j2`
- `src/sandbox/e2b_executor.py`
- `src/sandbox/validator.py`

### Phase 5: Orchestration
- `src/orchestrator/prompt_templates.py`
- `src/orchestrator/agent.py`
- `src/orchestrator/task_planner.py`
- `src/orchestrator/elasticity_builder.py`
- `src/orchestrator/result_aggregator.py`

### Phase 6: Parallel Engine
- `src/engine/worker.py`
- `src/engine/dispatcher.py`
- `src/engine/supervisor.py`

### Phase 7: Output & Scripts
- `src/output/markdown_formatter.py`
- `src/output/csv_exporter.py`
- `scripts/run_pipeline.py`
- `scripts/rebuild_index.py`
- `scripts/healthcheck.py`
- `Makefile`

### Phase 8: Tests
- `tests/conftest.py` + fixtures
- Unit tests per module
- Integration test: full pipeline with mock data

---

## Verification Plan

1. **Unit tests**: Each module tested in isolation with mock inputs
   - Scraper: mock HTML → verify extracted prices
   - Vector: mock weather string → verify FAISS returns expected analogues
   - Sandbox: mock script → verify E2B runs and returns valid JSON
   - Engine: mock tasks → verify parallel dispatch produces per-category results

2. **Integration test**: Full pipeline with synthetic data
   - Create fake competitor prices, POS data, weather alerts
   - Run `scripts/run_pipeline.py`
   - Verify markdown output contains elasticity values, optimal markdown % per category
   - Verify CSV output is POS-consumable format

3. **Sandbox security test**:
   - Attempt to inject `import os; os.system('rm -rf /')` into competitor HTML
   - Verify the sandbox template strips or blocks dangerous imports
   - Verify the host filesystem is untouched

4. **Parallelism test**:
   - Run with 3+ categories, verify CPU utilization across cores
   - Verify results are independent (no cross-category data leakage)
