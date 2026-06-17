# Edge Margin Optimizer

On-premises, edge-based margin optimization and automated markdown engine for retail pricing. Computes Price Elasticity of Demand (Ep) across product categories using a 5-layer pipeline and recommends optimal markdown prices to maximize revenue.

## Overview

The system scrapes competitor prices, ingests POS/weather/footfall data, retrieves historical analogues via FAISS vector similarity, and uses AI agents (smolagents) to compute elasticity-based markdown recommendations -- all executed in isolated E2B Firecracker sandboxes.

**Core Formula (Midpoint Elasticity):**

```
Ep = ((Q2 - Q1) / (Q2 + Q1)) / ((P2 - P1) / (P2 + P1))
```

## Requirements

- Python >= 3.11
- [uv](https://docs.astral.sh/uv/) package manager
- [Playwright](https://playwright.dev/python/) browsers (`playwright install chromium`)
- [E2B](https://e2b.dev/) API key (for sandbox execution)
- OpenWeatherMap API key (for weather data)

## Quick Start

```bash
git clone <repository-url>
cd Stack4

cp .env.example .env
# Edit .env with your API keys

make install          # Install dependencies
make dev              # Install with dev dependencies

playwright install chromium

make pipeline         # Run the full pipeline (without scraping)
make pipeline -- --scrape   # Run with competitor scraping
```

## Project Structure

```
.
├── config/
│   ├── settings.yaml          # Main configuration
│   ├── categories.yaml        # Product category definitions
│   └── competitors.yaml       # Competitor URLs and selectors
├── data/
│   ├── raw/                   # Scraped data (JSONL)
│   ├── processed/             # POS and footfall data (Parquet)
│   ├── index/                 # FAISS index files
│   ├── outputs/               # Generated reports
│   └── logs/                  # Service logs
├── docs/                      # Project documentation
├── scripts/
│   ├── run_pipeline.py        # Main pipeline CLI
│   ├── rebuild_index.py       # FAISS index rebuild
│   ├── healthcheck.py         # Component health check
│   └── launch.sh              # Launch all services
├── src/
│   ├── connectors/            # Data ingestion (POS, weather, footfall)
│   ├── engine/                # Parallel execution (dispatcher, worker, supervisor)
│   ├── orchestrator/          # AI orchestration (agents, task planning)
│   ├── output/                # Report generation (Markdown, CSV, dashboard)
│   ├── sandbox/               # Isolated execution (E2B, validation)
│   ├── scrapers/              # Web scraping (Playwright, extractors, MCP)
│   ├── shared/                # Cross-cutting (models, constants, exceptions, logging)
│   └── vector/                # Vector similarity (FAISS, embeddings)
├── tests/                     # Test suite
├── Makefile                   # Build and run targets
└── pyproject.toml             # Project metadata and dependencies
```

## Make Targets

| Target | Description |
|--------|-------------|
| `make install` | Install production dependencies |
| `make dev` | Install with dev dependencies (pytest, ruff) |
| `make test` | Run test suite |
| `make lint` | Run ruff linter |
| `make scrape` | Start MCP scraper server |
| `make pipeline` | Run the full optimization pipeline |
| `make rebuild-index` | Rebuild FAISS vector index |
| `make index-server` | Start FAISS index server on :8765 |
| `make dashboard` | Start Streamlit dashboard on :8501 |
| `make healthcheck` | Check all component health |

## Services

| Service | URL | Command |
|---------|-----|---------|
| Streamlit Dashboard | http://localhost:8501 | `make dashboard` |
| FAISS Index Server | http://127.0.0.1:8765 | `make index-server` |
| MCP Scraper | stdio | `make scrape` |

Launch all services at once:

```bash
bash scripts/launch.sh
```

## Pipeline Stages

```
SCRAPE --> CONNECT --> RETRIEVE --> COMPUTE --> OUTPUT
```

1. **Scrape** -- Playwright scrapes competitor prices via headless Chromium
2. **Connect** -- Load POS, weather, and footfall data
3. **Retrieve** -- FAISS vector search for historical analogues
4. **Compute** -- AI agents compute elasticity in E2B sandboxes (parallel per category)
5. **Output** -- Generate Markdown reports, CSV exports, and dashboard visualizations

## Configuration

See [docs/06_CONFIGURATION_GUIDE.md](docs/06_CONFIGURATION_GUIDE.md) for full configuration reference.

Key files:
- `config/settings.yaml` -- Scraping, POS, weather, vector, sandbox, engine, and output settings
- `config/categories.yaml` -- Product categories with elasticity ranges and margin thresholds
- `config/competitors.yaml` -- Competitor URLs and CSS selectors for scraping

## Documentation

| Document | Description |
|----------|-------------|
| [Architecture & System Design](docs/01_ARCHITECTURE_AND_SYSTEM_DESIGN.md) | System architecture, module specs, data flow |
| [API Reference](docs/02_API_REFERENCE.md) | FAISS server, MCP server, dashboard, internal APIs |
| [Data Pipeline & ETL](docs/03_DATA_PIPELINE_AND_ETL.md) | Pipeline stages, data formats, lineage |
| [Deployment & Operations](docs/04_DEPLOYMENT_AND_OPERATIONS.md) | Deployment, monitoring, troubleshooting |
| [Testing Guide](docs/05_TESTING_GUIDE.md) | Test structure, running tests, coverage |
| [Configuration Guide](docs/06_CONFIGURATION_GUIDE.md) | Full configuration reference |

## License

See [LICENSE](LICENSE) for details.
