# Architecture & System Design

**Project:** Edge Margin Optimizer v0.1.0
**Last Updated:** 2026-06-17

---

## 1. Executive Summary

The Edge Margin Optimizer is an on-premises, edge-based margin optimization and automated markdown engine for retail pricing. It computes Price Elasticity of Demand (Ep) across product categories using a 5-layer pipeline and recommends optimal markdown prices to maximize revenue.

**Core Formula (Midpoint Elasticity):**

```
Ep = ((Q2 - Q1) / (Q2 + Q1)) / ((P2 - P1) / (P2 + P1))
```

---

## 2. System Architecture

### 2.1 High-Level Architecture

```
+--------------------------------------------------------------------+
|                        CONFIGURATION LAYER                         |
|  settings.yaml    categories.yaml    competitors.yaml              |
+-------------------------------+------------------------------------+
                                |
+-------------------------------v------------------------------------+
|              LAYER 1: DATA ACQUISITION                             |
|                                                                    |
|  +------------------+  +-------------------+  +-----------------+  |
|  | PlaywrightEngine |  | WeatherConnector  |  | POSConnector    |  |
|  | (Chromium)       |  | (OpenWeather API) |  | (Parquet)       |  |
|  +--------+---------+  +--------+----------+  +--------+--------+  |
|           |                     |                      |           |
|  +--------v---------+  +--------v----------+  +--------v--------+  |
|  | Extractors       |  | FootfallConnector |  | Output Writer   |  |
|  | (BeautifulSoup)  |  | (Parquet)         |  | (JSONL)         |  |
|  +------------------+  +-------------------+  +-----------------+  |
+-------------------------------+------------------------------------+
                                |
+-------------------------------v------------------------------------+
|              LAYER 2: VECTOR RETRIEVAL                             |
|                                                                    |
|  +------------------+  +-------------------+  +-----------------+  |
|  | EmbeddingModel   |->| FeatureEncoder    |->| IndexBuilder    |  |
|  | (MiniLM-L6-v2)   |  | (text -> vector)  |  | (FAISS FlatIP)  |  |
|  +------------------+  +-------------------+  +--------+--------+  |
|                                                    |               |
|  +------------------+        +---------------------v-----------+   |
|  | IndexClient      |<--HTTP>| IndexServer (FastAPI :8765)     |   |
|  | (httpx)          |        +---------------------------------+   |
|  +------------------+                                                |
+-------------------------------+------------------------------------+
                                |
+-------------------------------v------------------------------------+
|        LAYER 3: ORCHESTRATION & EXECUTION                          |
|                                                                    |
|  +------------------+  +-------------------+  +-----------------+  |
|  | TaskPlanner      |->| CategoryDispatcher|->| Supervisor      |  |
|  | (group by cat)   |  | (ProcessPool)     |  | (timeout/signal)|  |
|  +------------------+  +--------+----------+  +-----------------+  |
|                                |                                   |
|  +-----------------------------v------------------------------+    |
|  |      Worker Process (per category)                          |    |
|  |  +--------------------+  +-----------------------------+   |    |
|  |  | OptimizerAgent     |->| ElasticityScriptBuilder    |   |    |
|  |  | (smolagents)       |  | (Jinja2 templates)         |   |    |
|  |  +--------------------+  +--------------+--------------+   |    |
|  +------------------------------------------+------------------+   |
+---------------------------------------------+----------------------+
                                              |
+---------------------------------------------v----------------------+
|        LAYER 4: SANDBOX EXECUTION                                  |
|                                                                    |
|  +-------------------------------------------------------------+   |
|  | E2BExecutor (Firecracker microVM)                             |   |
|  | 1. Create fresh sandbox (template: "base")                    |   |
|  | 2. Write input.csv + elasticity.py                            |   |
|  | 3. Execute: python elasticity.py --input ... --output ...     |   |
|  | 4. Read result.json                                           |   |
|  | 5. Destroy sandbox                                            |   |
|  +----------------------------+----------------------------------+   |
|                               |                                    |
|  +----------------------------v----------------------------------+  |
|  | SandboxValidator                                                |  |
|  | - validate_elasticity_output() -> list[ElasticityOutput]        |  |
|  | - check_injection_attempt() -> blocks dangerous imports         |  |
|  +----------------------------+----------------------------------+  |
+-------------------------------+------------------------------------+
                                |
+-------------------------------v------------------------------------+
|        LAYER 5: OUTPUT GENERATION                                  |
|                                                                    |
|  +------------------+  +-------------------+  +-----------------+  |
|  | ResultAggregator |->| MarkdownFormatter |  | CSVExporter     |  |
|  | (PipelineReport) |  | (.md report)      |  | (.csv export)   |  |
|  +------------------+  +-------------------+  +-----------------+  |
|                                                                    |
|  +-------------------------------------------------------------+   |
|  | Streamlit Dashboard (:8501)                                   |   |
|  | Pipeline viz, KPIs, charts, downloads, mock data demo         |   |
|  +-------------------------------------------------------------+   |
+--------------------------------------------------------------------+
```

### 2.2 Module Dependency Graph

```
shared/          <-- zero dependencies (models, constants, exceptions, logging)
  ^
  |
connectors/      <-- depends on: shared
scrapers/        <-- depends on: shared
vector/          <-- depends on: shared
  ^
  |
orchestrator/    <-- depends on: shared, connectors, scrapers, vector, sandbox
engine/          <-- depends on: shared, orchestrator, vector
sandbox/         <-- depends on: shared
  ^
  |
output/          <-- depends on: shared, orchestrator, engine
scripts/         <-- depends on: all of the above
```

---

## 3. Module Specifications

### 3.1 `src/shared/` -- Cross-Cutting Concerns

| Module | Purpose |
|--------|---------|
| `constants.py` | Central path constants, host/port config, model names, file paths |
| `models.py` | All Pydantic v2 data models and enums (13 models, 1 enum) |
| `exceptions.py` | Hierarchical exception tree (11 exception classes) |
| `logging_config.py` | Structured logging via structlog |

**Key Models:**

| Model | Fields | Purpose |
|-------|--------|---------|
| `CompetitorPrice` | id, competitor_name, product_name, sku, category, price, currency, url, scraped_at, raw_html_hash | Scraped competitor pricing |
| `POSRecord` | sku, product_name, category, current_price, current_quantity_sold, cost_price, historical_avg_daily_sales, stock_on_hand | Point-of-sale data |
| `WeatherAlert` | alert_id, region, description, severity, precipitation_mm, temperature_c, wind_speed_kmh, issued_at, valid_until | Weather context |
| `FootfallRecord` | store_id, date, daily_visitors, region | Store visitor data |
| `AnalogueRequest` | weather_description, footfall_avg, month, category | Vector search query |
| `AnalogueResult` | date, weather_description, footfall_avg, markdown_pct, elasticity_observed, revenue_impact, category, similarity_score | Historical analogue |
| `CategoryTask` | category, skus, competitor_prices, pos_records, analogues | Per-category work unit |
| `ElasticityOutput` | sku, category, current_price, competitor_avg_price, price_elasticity, optimal_price, optimal_markdown_pct, forecasted_quantity, revenue_impact, confidence | Per-SKU optimization result |
| `OptimizationResult` | category, results, aggregated_revenue_impact, execution_time_ms, error | Per-category result set |
| `PipelineReport` | run_id, started_at, completed_at, categories_processed, results, total_revenue_impact, errors | Full pipeline report |

**Exception Hierarchy:**

```
EdgeOptimizerError
  +-- ScraperError
  +-- POSConnectorError
  +-- WeatherConnectorError
  +-- IndexError
  |     +-- IndexNotReadyError
  |     +-- IndexQueryError
  +-- SandboxError
  |     +-- SandboxTimeoutError
  |     +-- SandboxExecutionError
  |     +-- SandboxValidationError
  +-- OrchestrationError
  +-- DispatchError
```

### 3.2 `src/connectors/` -- Data Ingestion

| Module | Class | Input | Output |
|--------|-------|-------|--------|
| `pos_connector.py` | `POSConnector` | `pos_export.parquet` | `list[POSRecord]` |
| `weather_connector.py` | `WeatherConnector` | OpenWeather API | `list[WeatherAlert]` |
| `footfall_connector.py` | `FootfallConnector` | `footfall.parquet` | `list[FootfallRecord]` |

### 3.3 `src/scrapers/` -- Web Scraping

| Module | Purpose |
|--------|---------|
| `playwright_engine.py` | Headless Chromium with anti-detection (custom UA, disabled webdriver flag, 1920x1080 viewport) |
| `competitor_extractors.py` | BeautifulSoup HTML parsing using CSS selectors from `competitors.yaml` |
| `output_writer.py` | JSONL read/write for competitor price data |
| `mcp_server.py` | MCP stdio server exposing `scrape_competitor_prices` tool |

### 3.4 `src/vector/` -- Vector Similarity

| Module | Purpose |
|--------|---------|
| `embedding_model.py` | Sentence-transformer wrapper (all-MiniLM-L6-v2, 384 dimensions) |
| `feature_encoder.py` | Converts weather/footfall/category context to embedding vectors |
| `index_builder.py` | FAISS IndexFlatIP build, save, load, search |
| `index_server.py` | FastAPI server on :8765 with /health, /query, /rebuild endpoints |
| `index_client.py` | HTTP client for the index server |

### 3.5 `src/orchestrator/` -- AI Orchestration

| Module | Class | Purpose |
|--------|-------|---------|
| `prompt_templates.py` | -- | System/task prompts for smolagents CodeAgent |
| `elasticity_builder.py` | `ElasticityScriptBuilder` | Generates Python scripts + input CSVs for sandbox |
| `task_planner.py` | `TaskPlanner` | Groups data by category into CategoryTask objects |
| `agent.py` | `MarkdownOptimizerAgent` | Core AI agent: gathers tools, builds CSV, executes sandbox |
| `result_aggregator.py` | `ResultAggregator` | Aggregates per-category results into PipelineReport |

### 3.6 `src/engine/` -- Parallel Execution

| Module | Class/Function | Purpose |
|--------|---------------|---------|
| `dispatcher.py` | `CategoryDispatcher` | Dispatches categories to OS processes via ProcessPoolExecutor |
| `worker.py` | `run_category_pipeline()` | Single-category pipeline (runs in child process) |
| `supervisor.py` | `CategorySupervisor` | Timeout monitoring and signal handling |

### 3.7 `src/sandbox/` -- Isolated Execution

| Module | Purpose |
|--------|---------|
| `e2b_executor.py` | E2B Firecracker microVM execution (fresh per invocation) |
| `validator.py` | Output validation + injection detection (10 dangerous patterns) |
| `script_templates/elasticity.py.j2` | Jinja2 template for midpoint elasticity computation |
| `script_templates/optimization.py.j2` | Jinja2 template for margin contribution optimization |

### 3.8 `src/output/` -- Report Generation

| Module | Purpose |
|--------|---------|
| `markdown_formatter.py` | Generates Markdown reports with direction indicators |
| `csv_exporter.py` | Exports optimization results to CSV |
| `dashboard.py` | Streamlit web dashboard (615 lines) with KPIs, charts, pipeline control |

---

## 4. Data Flow

### 4.1 End-to-End Pipeline

```
1. CONFIG           Load settings.yaml, categories.yaml, competitors.yaml
       |
2. SCRAPE           Playwright -> HTML -> BeautifulSoup -> CompetitorPrice -> JSONL
       |
3. CONNECT          POSConnector -> Parquet -> POSRecord
                    WeatherConnector -> API -> WeatherAlert
                    FootfallConnector -> Parquet -> FootfallRecord
       |
4. EMBED            FeatureEncoder -> text -> SentenceTransformer -> vector
       |
5. RETRIEVE         IndexClient -> HTTP POST /query -> AnalogueResult[]
       |
6. PLAN             TaskPlanner -> group by category -> CategoryTask[]
       |
7. DISPATCH         CategoryDispatcher -> ProcessPoolExecutor -> worker per category
       |
8. COMPUTE          MarkdownOptimizerAgent -> build CSV -> E2B sandbox -> JSON
       |
9. VALIDATE         SandboxValidator -> parse JSON -> ElasticityOutput[]
       |
10. AGGREGATE       ResultAggregator -> PipelineReport
       |
11. OUTPUT          MarkdownFormatter -> .md report
                    CSVExporter -> .csv export
                    Dashboard -> Streamlit UI
```

### 4.2 Data Formats

| Format | File | Schema |
|--------|------|--------|
| JSONL | `data/raw/competitor_prices.jsonl` | One `CompetitorPrice` JSON object per line |
| Parquet | `data/processed/pos_export.parquet` | Typed columns matching POSRecord fields |
| Parquet | `data/processed/footfall.parquet` | Typed columns matching FootfallRecord fields |
| JSONL | `data/raw/weather_alerts.jsonl` | One `WeatherAlert` JSON object per line |
| FAISS | `data/index/analogues.faiss` | Binary FAISS index (IndexFlatIP, 384-dim) |
| Pickle | `data/index/metadata.pkl` | List of AnalogueResult objects |
| JSON | `data/outputs/markdown_prices.csv` | CSV with optimization results |
| Markdown | `data/outputs/markdown_report.md` | Formatted pipeline report |

---

## 5. Design Patterns

| Pattern | Where | Why |
|---------|-------|-----|
| Dependency Injection | All major classes | Testability, swappable components |
| Async Context Manager | PlaywrightEngine | Browser lifecycle management |
| Process-Level Parallelism | CategoryDispatcher | GIL-free parallelism per category |
| Template Method | Jinja2 templates | Security guardrails around agent code |
| Lazy Initialization | EmbeddingModel, E2BExecutor | Deferred expensive resource loading |
| Structured Logging | structlog throughout | Machine-parseable, consistent logs |
| Pydantic Contracts | All data models | Type safety, validation, serialization |

---

## 6. Technology Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| Language | Python | >=3.11 |
| Package Manager | uv | latest |
| AI Agent | smolagents | >=1.0.0 |
| Vector Search | FAISS (CPU) | >=1.9.0 |
| Embeddings | sentence-transformers | >=3.0.0 |
| Browser | Playwright (Chromium) | >=1.48.0 |
| Sandbox | E2B (Firecracker) | >=1.0.0 |
| API Server | FastAPI + Uvicorn | >=0.115.0 |
| Dashboard | Streamlit | latest |
| Data | Pandas + PyArrow | >=2.0.0 / >=17.0.0 |
| Validation | Pydantic | >=2.0.0 |
| Logging | structlog | >=24.0.0 |
| Testing | pytest | >=8.0.0 |
| Linting | ruff | >=0.8.0 |
