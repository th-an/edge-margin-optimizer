# Edge Margin Optimizer — Feature & Functionality Report

**Version:** 0.1.0
**Date:** 2026-06-17
**Status:** MVP / Initial Release

---

## 1. Executive Summary

The Edge Margin Optimizer is an on-premises retail pricing engine that computes Price Elasticity of Demand (Ep) across product categories and recommends optimal markdown prices to maximize revenue. It uses a 5-layer pipeline: Scrape → Connect → Retrieve → Compute → Output.

**Codebase:** ~4,000 LOC across 46 Python files, 3 YAML configs, 2 Jinja2 templates, and 1 shell script.

**Verdict:** Solid architectural foundation with clean module separation, but several components are wired as stubs or bypassed. The configuration system, AI agent path, and timeout enforcement are non-functional despite being defined.

---

## 2. Feature Inventory

### 2.1 Data Acquisition

| Feature | Status | Module | Description |
|---------|--------|--------|-------------|
| Competitor price scraping | Functional | `scrapers/playwright_engine.py` | Headless Chromium with anti-bot detection (custom UA, webdriver override, 1920x1080 viewport) |
| HTML price extraction | Functional | `scrapers/competitor_extractors.py` | BeautifulSoup CSS selector-based parsing with SKU derivation |
| JSONL data persistence | Functional | `scrapers/output_writer.py` | Append-mode JSONL read/write for competitor prices |
| MCP scraper server | Functional | `scrapers/mcp_server.py` | stdio-based MCP tool exposing `scrape_competitor_prices` |
| POS data ingestion | Functional | `connectors/pos_connector.py` | Parquet file loading with category/SKU filtering |
| Weather data ingestion | Functional | `connectors/weather_connector.py` | OpenWeatherMap One Call API 3.0 with alert parsing |
| Footfall data ingestion | Functional | `connectors/footfall_connector.py` | Parquet file loading with regional averaging |
| Configuration-driven scraping | Not wired | `config/competitors.yaml` | Competitor URLs and CSS selectors (only `competitors.yaml` is loaded) |

### 2.2 Vector Similarity & Retrieval

| Feature | Status | Module | Description |
|---------|--------|--------|-------------|
| Sentence embeddings | Functional | `vector/embedding_model.py` | all-MiniLM-L6-v2 (384-dim), lazy-loaded, normalized |
| Feature encoding | Functional | `vector/feature_encoder.py` | Concatenates weather/footfall/category into embedding text |
| FAISS index build/save/load | Functional | `vector/index_builder.py` | IndexFlatIP (cosine similarity), pickle metadata |
| FAISS HTTP server | Functional | `vector/index_server.py` | FastAPI on :8765 with /health, /query, /rebuild |
| FAISS HTTP client | Functional | `vector/index_client.py` | httpx-based client with error mapping |

### 2.3 AI Orchestration & Execution

| Feature | Status | Module | Description |
|---------|--------|--------|-------------|
| Task planning | Functional | `orchestrator/task_planner.py` | Groups data by category into CategoryTask objects |
| smolagents CodeAgent | Stub | `orchestrator/agent.py` | `build_agent()` creates agent but `run_category()` bypasses it entirely |
| Elasticity script builder | Functional | `orchestrator/elasticity_builder.py` | Generates embedded Python script for sandbox |
| Prompt templates | Defined but unused | `orchestrator/prompt_templates.py` | System/category/sandbox prompts for CodeAgent |
| Process-level parallelism | Functional | `engine/dispatcher.py` | ProcessPoolExecutor, one OS process per category |
| Category worker | Functional | `engine/worker.py` | Per-category pipeline in child process |
| Timeout supervision | Non-functional | `engine/supervisor.py` | Only logs warning after timeout; does NOT enforce it |
| Result aggregation | Partially broken | `orchestrator/result_aggregator.py` | `execution_time_ms` always set to 0.0 |

### 2.4 Sandbox Execution

| Feature | Status | Module | Description |
|---------|--------|--------|-------------|
| E2B microVM execution | Functional | `sandbox/e2b_executor.py` | Fresh Firecracker VM per invocation, Jinja2 template wrapping |
| Elasticity computation template | Functional | `sandbox/script_templates/elasticity.py.j2` | Midpoint elasticity formula with input validation |
| Optimization template | Defined but unused | `sandbox/script_templates/optimization.py.j2` | Grid search over 20 price points — never referenced |
| Output validation | Functional | `sandbox/validator.py` | JSON parsing, field validation, per-item error skipping |
| Injection detection | Functional but unenforced | `sandbox/validator.py` | 10 regex patterns; result discarded in `agent.py:113` |
| Module blocklist (sandbox) | Functional | `elasticity.py.j2` | Removes os/subprocess/socket/shutil from sys.modules |

### 2.5 Output & Reporting

| Feature | Status | Module | Description |
|---------|--------|--------|-------------|
| Markdown report generation | Functional | `output/markdown_formatter.py` | Per-category tables, direction indicators, top 10 recommendations |
| CSV export | Functional | `output/csv_exporter.py` | 10-column flat CSV with all elasticity outputs |
| Streamlit dashboard | Functional | `output/dashboard.py` | 615-line UI with pipeline control, KPIs, charts, mock data |
| Local elasticity computation | Functional | `output/dashboard.py` | Duplicates sandbox logic; does NOT use E2B |

### 2.6 Infrastructure & Tooling

| Feature | Status | Module | Description |
|---------|--------|--------|-------------|
| CLI pipeline runner | Functional | `scripts/run_pipeline.py` | --scrape, --dry-run, --categories flags |
| FAISS index rebuild | Functional | `scripts/rebuild_index.py` | JSON → FAISS index + metadata |
| Health check | Functional | `scripts/healthcheck.py` | Checks FAISS server + data file existence |
| Service launcher | Functional | `scripts/launch.sh` | PID management, log files, graceful shutdown |
| Structured logging | Functional | `shared/logging_config.py` | structlog with ISO timestamps |
| Pydantic data models | Functional | `shared/models.py` | 12 models, 1 enum, field validation |
| Exception hierarchy | Functional | `shared/exceptions.py` | 13 exception classes |
| Centralized constants | Functional | `shared/constants.py` | Paths, ports, model names |

### 2.7 Configuration

| Feature | Status | Description |
|---------|--------|-------------|
| `settings.yaml` | Not wired | Rich config (9 sections, 40+ settings) but NEVER loaded by any code |
| `categories.yaml` | Not wired | Category definitions with elasticity ranges but NEVER loaded |
| `competitors.yaml` | Functional | Loaded by `PlaywrightEngine.load_competitors_config()` |
| `.env` variables | Functional | `OPENWEATHER_API_KEY`, `E2B_API_KEY` via environment |

---

## 3. Test Coverage Summary

| Category | Files | Tests | Coverage |
|----------|-------|-------|----------|
| Shared models | 1 | 10 | All models, validation, serialization |
| Scrapers (extractors, writer) | 2 | 8 | HTML parsing, JSONL I/O |
| Vector (index, encoder) | 2 | 10 | Build, search, encoding, normalization |
| Orchestrator (planner) | 1 | 4 | Category grouping, filtering |
| Engine (dispatcher) | 1 | 4 | Task dispatch, error handling |
| Sandbox (validator, security) | 2 | 14 | Output validation, 5 injection patterns |
| Output (formatter, exporter) | 2 | 7 | Report formatting, CSV export |
| Integration | 1 | 4 | End-to-end pipeline with synthetic data |
| **Total** | **12** | **~61** | |

### Untested Modules (12 of 30 source files)

All connectors, Playwright engine, MCP server, index client/server, agent, elasticity builder, supervisor, worker, E2B executor, dashboard, and all 3 scripts have zero dedicated tests.

---

## 4. Dependency Audit

| Dependency | Listed | Actually Used | Issue |
|------------|--------|---------------|-------|
| `beautifulsoup4` | No | Yes (`scrapers/competitor_extractors.py`) | Missing from pyproject.toml |
| `matplotlib` | Yes | No | Never imported anywhere |
| `streamlit` | No | Yes (`output/dashboard.py`) | Was missing; added during this session |
| All others | Yes | Yes | Correct |

---

## 5. Security Assessment

| Control | Status | Notes |
|---------|--------|-------|
| Sandbox isolation (E2B Firecracker) | Strong | Fresh microVM per execution |
| Anti-bot detection (scraper) | Good | Custom UA, webdriver override, automation flags disabled |
| API key management | Good | Environment variables, .env template |
| Input validation (Pydantic) | Good | Field constraints on all models |
| Injection detection | Weak | 10 patterns defined but result discarded in agent.py |
| Module blocklist (sandbox) | Good | Removes dangerous modules from sys.modules |
| FAISS server auth | Missing | No authentication or rate limiting |
| Pickle deserialization | Risk | metadata.pkl could be exploited if tampered |
| Chromium --no-sandbox | Risk | Reduces browser sandboxing |

---

## 6. Enhancement Suggestions

### 6.1 Critical — Fix Broken/Stub Components

| # | Enhancement | Impact | Effort |
|---|-------------|--------|--------|
| 1 | **Wire `settings.yaml` into the application** — Create a `Config` loader that reads `settings.yaml` and replaces all hardcoded values in `constants.py`. Currently 40+ config settings are ignored. | High | Medium |
| 2 | **Wire `categories.yaml` into the application** — Load category definitions (elasticity ranges, margin thresholds) instead of using the hardcoded `Category` enum alone. | High | Low |
| 3 | **Fix `CategorySupervisor.run_with_timeout()`** — Implement actual timeout enforcement using `signal.alarm()` or `concurrent.futures.Future.result(timeout=)`. Currently only logs a warning. | High | Low |
| 4 | **Fix `ResultAggregator` execution_time_ms** — Propagate timing from worker results instead of hardcoding `0.0`. | Medium | Low |
| 5 | **Enforce injection detection** — `agent.py:113` calls `check_injection_attempt()` but discards the result. Raise `SandboxValidationError` if injection is detected. | High | Low |
| 6 | **Add `beautifulsoup4` to `pyproject.toml`** — It's imported but not declared as a dependency. | Medium | Trivial |

### 6.2 High Value — Activate Unused Components

| # | Enhancement | Impact | Effort |
|---|-------------|--------|--------|
| 7 | **Activate smolagents CodeAgent path** — Wire `build_agent()` into `run_category()` so the AI agent actually drives elasticity computation instead of the hardcoded pipeline. This is the core differentiator of the system. | High | High |
| 8 | **Activate `optimization.py.j2` template** — The grid-search optimization template (20 price points, margin contribution maximization) is defined but never used. Wire it as an alternative to `elasticity.py.j2` via config flag. | High | Medium |
| 9 | **Connect dashboard to real E2B pipeline** — `dashboard.py:compute_elasticity_local()` duplicates sandbox logic. Route it through the actual dispatcher/sandbox pipeline. | High | Medium |
| 10 | **Parameterize `run_pipeline.py`** — Replace hardcoded NYC coordinates (`40.7128, -74.0060`) and month (`6`) with CLI flags or config-driven values. | Medium | Low |

### 6.3 Medium Value — Robustness & Reliability

| # | Enhancement | Impact | Effort |
|---|-------------|--------|--------|
| 11 | **Add FAISS server authentication** — Add API key or token-based auth to the FastAPI index server. Currently open to any localhost process. | Medium | Low |
| 12 | **Add rate limiting to FAISS server** — Use `slowapi` or middleware to prevent abuse of /query and /rebuild endpoints. | Medium | Low |
| 13 | **Replace pickle with JSON for FAISS metadata** — Pickle deserialization is a security risk. Use JSON or msgpack for `metadata.pkl`. | Medium | Medium |
| 14 | **Add connection pooling for httpx** — `WeatherConnector` and `IndexClient` create new httpx clients per request. Use a shared `httpx.AsyncClient` with connection pooling. | Medium | Low |
| 15 | **Add Parquet predicate pushdown** — `POSConnector.load_by_category()` loads all records then filters. Use `pd.read_parquet(filters=...)` for efficient filtering. | Medium | Low |
| 16 | **Fix deprecated `datetime.utcfromtimestamp()`** — `weather_connector.py` uses this Python 3.12-deprecated API. Replace with `datetime.fromtimestamp(ts, tz=timezone.utc)`. | Low | Trivial |
| 17 | **Add retry logic with backoff** — Weather API and FAISS index client have no retry. Add exponential backoff for transient failures. | Medium | Low |

### 6.4 Medium Value — Testing & Quality

| # | Enhancement | Impact | Effort |
|---|-------------|--------|--------|
| 18 | **Add tests for connectors** — All 3 connectors have zero test coverage. Use `tmp_path` for Parquet files and `pytest-mock` for HTTP calls. | High | Medium |
| 19 | **Add tests for index server/client** — Use FastAPI `TestClient` for server, mock HTTP for client. | High | Medium |
| 20 | **Add tests for E2B executor** — Mock the `e2b.Sandbox` class to test script wrapping, timeout handling, and error paths. | Medium | Medium |
| 21 | **Add tests for agent.py** — Mock IndexClient, POSConnector, and E2BExecutor to test the orchestration logic. | High | Medium |
| 22 | **Add CLI integration tests** — Test `run_pipeline.py` with `--dry-run` flag using synthetic data. | Medium | Low |
| 23 | **Add CI pipeline** — No `.github/workflows/` or CI config exists. Add GitHub Actions for lint + test on PR. | High | Low |

### 6.5 Enhancement — New Features

| # | Enhancement | Impact | Effort |
|---|-------------|--------|--------|
| 24 | **Add alerting/notifications** — Send Slack/email alerts when pipeline fails or revenue impact exceeds a threshold. | Medium | Medium |
| 25 | **Add historical trend tracking** — Store pipeline results in a time-series store (SQLite/PostgreSQL) to track elasticity trends over time. | High | High |
| 26 | **Add multi-region support** — `run_pipeline.py` hardcodes NYC coordinates. Support configurable store regions with per-region weather/footfall. | High | Medium |
| 27 | **Add price change scheduling** — Instead of just recommending prices, integrate with a pricing system to schedule actual price changes. | High | High |
| 28 | **Add A/B testing framework** — Test recommended prices against control groups to validate elasticity predictions. | High | High |
| 29 | **Add dashboard authentication** — Streamlit dashboard has no auth. Add password protection or SSO for production use. | Medium | Low |
| 30 | **Add export to PDF/Excel** — Currently supports Markdown and CSV. Add PDF (via WeasyPrint) and Excel (via openpyxl) export. | Medium | Medium |
| 31 | **Add webhook triggers** — Allow external systems to trigger pipeline runs via HTTP webhook instead of CLI only. | Medium | Medium |
| 32 | **Add data validation pipeline** — Validate incoming POS/footfall data for anomalies (negative prices, zero quantities, stale dates) before processing. | High | Medium |
| 33 | **Add competitor price change alerts** — Detect significant competitor price changes and trigger immediate re-optimization. | High | Medium |
| 34 | **Add seasonal adjustment models** — Use the seasonal_peak data from `categories.yaml` (once wired) to apply seasonal elasticity adjustments. | Medium | High |
| 35 | **Add Prometheus metrics** — Expose pipeline duration, error rates, sandbox latency as Prometheus metrics for monitoring. | Medium | Medium |

### 6.6 Quick Wins (Low Effort, Immediate Value)

| # | Enhancement | Effort |
|---|-------------|--------|
| 36 | Remove unused `matplotlib` from `pyproject.toml` (or keep it since dashboard needs it for `background_gradient`) | Trivial |
| 37 | Add `__version__` to `src/__init__.py` | Trivial |
| 38 | Add pre-commit hooks for ruff + pytest | Low |
| 39 | Add `.gitignore` entries for `.streamlit/` (created during this session) | Trivial |
| 40 | Add docstring coverage enforcement via ruff rule `D` | Low |

---

## 7. Priority Roadmap

### Phase 1: Fix Foundation (Week 1)
- Items 1-6: Wire config files, fix supervisor timeout, enforce injection detection, fix dependencies
- Items 16, 36-39: Quick wins

### Phase 2: Activate Core (Weeks 2-3)
- Items 7-8: Wire CodeAgent and optimization template
- Item 9: Connect dashboard to real pipeline
- Item 10: Parameterize pipeline script

### Phase 3: Harden (Weeks 3-4)
- Items 11-15, 17: Security and reliability improvements
- Items 18-23: Test coverage expansion + CI pipeline

### Phase 4: Extend (Weeks 5-8)
- Items 24-35: New features based on business priority

---

## 8. Architecture Health Score

| Dimension | Score | Notes |
|-----------|-------|-------|
| Code organization | 9/10 | Clean layered architecture, well-separated modules |
| Type safety | 8/10 | Comprehensive type hints + Pydantic validation |
| Error handling | 7/10 | Good exception hierarchy, but some errors silently swallowed |
| Security | 6/10 | Strong sandbox isolation, but unenforced injection checks and no server auth |
| Test coverage | 5/10 | ~60 tests but 12 of 30 source files untested |
| Configuration | 3/10 | Rich config files exist but are not consumed by code |
| Performance | 6/10 | Process-level parallelism is good, but no connection pooling or caching |
| Documentation | 9/10 | 6 comprehensive docs, accurate API reference |
| **Overall** | **6.6/10** | Strong foundation, needs wiring and hardening |
