# Deployment & Operations

**Project:** Edge Margin Optimizer v0.1.0
**Last Updated:** 2026-06-17

---

## 1. Prerequisites

| Requirement | Version | Purpose |
|-------------|---------|---------|
| Python | >= 3.11 | Runtime |
| uv | latest | Package manager |
| Playwright browsers | chromium | Web scraping |
| E2B API key | -- | Sandbox execution |
| OpenWeatherMap API key | -- | Weather data |
| curl | any | Healthcheck probes |

## 2. Installation

```bash
git clone <repository-url>
cd Stack4

cp .env.example .env
# Edit .env with your API keys

make install          # Production dependencies
# OR
make dev              # With dev dependencies (pytest, ruff)

playwright install chromium
```

## 3. Running Services

### 3.1 Launch All Services

```bash
bash scripts/launch.sh
```

This starts:
- FAISS Index Server on `http://127.0.0.1:8765`
- Streamlit Dashboard on `http://localhost:8501`

Logs are written to `data/logs/`. PID files are stored in `.pids/`.

Press `Ctrl+C` to stop all services gracefully.

### 3.2 Individual Services

```bash
make index-server     # FAISS index server only
make dashboard        # Streamlit dashboard only
make scrape           # MCP scraper server (stdio)
```

### 3.3 Pipeline Execution

```bash
make pipeline                  # Run pipeline (use existing scraped data)
make pipeline -- --scrape      # Scrape competitors first, then run pipeline
make pipeline -- --dry-run     # Plan tasks without sandbox execution
make pipeline -- --categories "outerwear,sportswear"   # Specific categories
```

## 4. Health Monitoring

### 4.1 Automated Healthcheck

```bash
make healthcheck
```

Checks:
- FAISS index server responsiveness (`GET /health`)
- Required data files existence (`competitor_prices.jsonl`, `pos_export.parquet`)

### 4.2 Manual Health Probes

```bash
curl http://127.0.0.1:8765/health
# {"status":"ready","vectors":1500}
```

### 4.3 Log Locations

| Log | Path |
|-----|------|
| Index server | `data/logs/index-server.log` |
| Dashboard | `data/logs/dashboard.log` |
| Pipeline runs | stdout/stderr (structured JSON via structlog) |

## 5. Data Management

### 5.1 Directory Structure

```
data/
├── raw/                   # Scraped data (gitignored)
│   └── competitor_prices.jsonl
├── processed/             # Input data (gitignored)
│   ├── pos_export.parquet
│   └── footfall.parquet
├── index/                 # FAISS index (gitignored)
│   ├── analogues.faiss
│   └── metadata.pkl
├── outputs/               # Generated reports (gitignored)
│   ├── recommendations.md
│   └── markdown_prices.csv
└── logs/                  # Service logs (gitignored)
    ├── index-server.log
    └── dashboard.log
```

### 5.2 Rebuilding the FAISS Index

```bash
make rebuild-index
# OR with custom paths:
uv run python scripts/rebuild_index.py \
    --input data/processed/historical_analogues.json \
    --index-out data/index/analogues.faiss \
    --meta-out data/index/metadata.pkl
```

### 5.3 Data Backup

All generated data is in `data/` (gitignored). Back up these directories:
- `data/processed/` -- Input data files
- `data/index/` -- FAISS index (can be rebuilt from processed data)
- `data/outputs/` -- Generated reports

## 6. Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENWEATHER_API_KEY` | Yes (for weather) | OpenWeatherMap One Call API 3.0 key |
| `E2B_API_KEY` | Yes (for sandbox) | E2B Firecracker sandbox API key |

## 7. Troubleshooting

### 7.1 FAISS Index Server Not Starting

```bash
# Check if port 8765 is in use
lsof -i :8765

# Check logs
cat data/logs/index-server.log

# Verify Python environment
uv run python -c "import faiss; print(faiss.__version__)"
```

### 7.2 Playwright Scraping Fails

```bash
# Reinstall browsers
playwright install chromium

# Test in headed mode (edit config/settings.yaml: headless: false)
# Check if target sites are accessible
curl -I https://www.competitora.com
```

### 7.3 E2B Sandbox Timeout

- Check `config/settings.yaml` -> `sandbox.timeout_seconds` (default: 30)
- Verify `E2B_API_KEY` is set in `.env`
- Check E2B quota and billing at https://e2b.dev/

### 7.4 Pipeline Reports "No Tasks Generated"

- Verify `data/processed/pos_export.parquet` exists and has data
- Verify `data/raw/competitor_prices.jsonl` exists (run with `--scrape` first)
- Check that category names match between `categories.yaml` and POS data

### 7.5 Dashboard Not Loading

```bash
# Check if port 8501 is in use
lsof -i :8501

# Check logs
cat data/logs/dashboard.log

# Restart dashboard
make dashboard
```

## 8. Production Considerations

### 8.1 Scheduling

Use cron or a task scheduler for periodic pipeline runs:

```cron
0 6 * * * cd /path/to/Stack4 && uv run python scripts/run_pipeline.py --scrape >> data/logs/cron.log 2>&1
```

### 8.2 Resource Requirements

| Component | CPU | Memory | Disk |
|-----------|-----|--------|------|
| FAISS Index Server | 1 core | 512 MB | ~50 MB per 1000 vectors |
| Streamlit Dashboard | 1 core | 256 MB | Minimal |
| Pipeline (per category) | 1 core | 512 MB | ~10 MB temp |
| Embedding model | 1 core | 256 MB | ~80 MB (model cache) |

### 8.3 Security

- API keys stored in `.env` (gitignored)
- Sandbox execution is isolated (E2B Firecracker microVMs)
- Injection detection blocks 10 dangerous code patterns
- No data leaves the on-premises environment except API calls to OpenWeatherMap and E2B
