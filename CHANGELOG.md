# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-06-17

### Added

- 5-layer pipeline: Scrape, Connect, Retrieve, Compute, Output
- Playwright-based competitor price scraping with anti-detection (headless Chromium)
- MCP stdio server exposing `scrape_competitor_prices` tool
- POS data ingestion from Parquet files
- Weather data ingestion via OpenWeatherMap One Call API 3.0
- Footfall data ingestion from Parquet files
- FAISS vector similarity search for historical analogues (all-MiniLM-L6-v2, 384-dim)
- FastAPI-based index server on port 8765 with /health, /query, /rebuild endpoints
- AI orchestration via smolagents CodeAgent with per-category task planning
- E2B Firecracker microVM sandbox execution for elasticity computation
- Sandbox validator with injection detection (10 dangerous patterns)
- Midpoint price elasticity of demand computation (Ep formula)
- Process-level parallel execution via ProcessPoolExecutor (one process per category)
- Category supervisor with timeout monitoring and signal handling
- Markdown report generation with direction indicators
- CSV export of optimization results
- Streamlit interactive dashboard with KPIs, charts, pipeline control
- Structured logging via structlog
- Pydantic v2 data models (13 models, 1 enum)
- Hierarchical exception tree (11 exception classes)
- Configuration via YAML (settings, categories, competitors)
- CLI pipeline runner with --scrape, --dry-run, --categories flags
- Service launcher script (launch.sh) with PID management
- Healthcheck script for component verification
- FAISS index rebuild script
- Comprehensive test suite (pytest + pytest-asyncio + pytest-mock + pytest-cov)
- Ruff linting configuration
