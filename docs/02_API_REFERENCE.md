# API Reference

**Project:** Edge Margin Optimizer v0.1.0
**Last Updated:** 2026-06-17

---

## 1. FAISS Index Server API

**Base URL:** `http://127.0.0.1:8765`
**Framework:** FastAPI + Uvicorn

---

### 1.1 Health Check

**`GET /health`**

Returns the current status of the FAISS index server.

**Response:**

```json
{
  "status": "ready",
  "vectors": 1500
}
```

| Field | Type | Description |
|-------|------|-------------|
| `status` | string | `"ready"` if index is loaded, `"empty"` if no vectors |
| `vectors` | integer | Number of vectors in the index |

**Status Codes:**

| Code | Meaning |
|------|---------|
| 200 | Server is running (check `status` field for index readiness) |

---

### 1.2 Query Analogues

**`POST /query`**

Finds the top-k most similar historical analogues for a given weather/footfall context.

**Request Body:**

```json
{
  "context": {
    "weather_description": "light rain, cool temperatures",
    "footfall_avg": 1200.0,
    "month": "November",
    "category": "outerwear"
  },
  "k": 5
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `context.weather_description` | string | yes | Human-readable weather summary |
| `context.footfall_avg` | float | yes | Average daily visitors |
| `context.month` | string | yes | Month name |
| `context.category` | string | yes | Product category (outerwear, sportswear, accessories) |
| `k` | integer | no | Number of results to return (default: 5) |

**Response:**

```json
{
  "analogues": [
    {
      "date": "2025-11-15",
      "weather_description": "light rain, cool temperatures",
      "footfall_avg": 1150.0,
      "markdown_pct": 15.0,
      "elasticity_observed": -1.8,
      "revenue_impact": 2500.00,
      "category": "outerwear",
      "similarity_score": 0.92
    }
  ]
}
```

| Field | Type | Description |
|-------|------|-------------|
| `analogues[].date` | string | Historical date |
| `analogues[].weather_description` | string | Weather on that date |
| `analogues[].footfall_avg` | float | Average daily visitors |
| `analogues[].markdown_pct` | float | Markdown percentage applied |
| `analogues[].elasticity_observed` | float | Observed price elasticity |
| `analogues[].revenue_impact` | float | Revenue impact observed |
| `analogues[].category` | string | Product category |
| `analogues[].similarity_score` | float | FAISS inner-product similarity (higher = more similar) |

**Status Codes:**

| Code | Meaning |
|------|---------|
| 200 | Query successful |
| 503 | Index not ready (empty or not loaded) |

---

### 1.3 Rebuild Index

**`POST /rebuild`**

Rebuilds the FAISS index from a JSON file of historical analogues.

**Request Body:**

```json
{
  "historical_data_path": "/path/to/historical_analogues.json"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `historical_data_path` | string | yes | Absolute path to JSON file with AnalogueResult records |

**Response:**

```json
{
  "status": "rebuilt",
  "vectors": 1500
}
```

**Status Codes:**

| Code | Meaning |
|------|---------|
| 200 | Index rebuilt successfully |
| 500 | Rebuild failed (file not found, parse error, etc.) |

---

## 2. MCP Server (Scraper)

**Transport:** stdio (Model Context Protocol)
**Entry Point:** `python -m src.scrapers.mcp_server`

### 2.1 Tool: `scrape_competitor_prices`

Scrapes competitor websites and writes prices to JSONL.

**Input Schema:**

```json
{
  "categories": ["outerwear", "sportswear", "accessories"],
  "output_path": "data/raw/competitor_prices.jsonl"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `categories` | array[string] | yes | Categories to scrape |
| `output_path` | string | yes | Output JSONL file path |

**Behavior:**
1. Loads competitor URLs and CSS selectors from `config/competitors.yaml`
2. Launches headless Chromium via Playwright
3. Navigates to each competitor URL per category
4. Extracts product names and prices using CSS selectors
5. Writes `CompetitorPrice` records as JSONL

---

## 3. Streamlit Dashboard

**URL:** `http://localhost:8501`
**Entry Point:** `streamlit run src/output/dashboard.py --server.port 8501`

### 3.1 Dashboard Sections

| Section | Description |
|---------|-------------|
| Sidebar | System health indicators, category list, settings summary |
| Pipeline Visualization | 5-step progress display (Scrape -> Vector -> Orchestration -> Sandbox -> Output) |
| Control Panel | Run Full Pipeline button, Dry Run / Skip Scraper / Use Mock toggles |
| Results Dashboard | KPI cards, SKU table, charts, category breakdown |
| Logs & Downloads | Markdown report download, CSV export download |

### 3.2 Session State Variables

| Variable | Type | Purpose |
|----------|------|---------|
| `pipeline_results` | `PipelineReport \| None` | Stores last pipeline run results |
| `scraper_results` | `list[CompetitorPrice]` | Scraped competitor prices |
| `analogues_cache` | `dict` | Cached analogue query results |
| `elasticity_results` | `dict[Category, list[ElasticityOutput]]` | Per-category elasticity outputs |

---

## 4. Internal Python APIs

### 4.1 POSConnector

```python
class POSConnector:
    def __init__(self, source_path: Path | None = None)
    def load_all(self) -> list[POSRecord]
    def load_by_category(self, category: Category) -> list[POSRecord]
    def load_by_skus(self, skus: list[str]) -> list[POSRecord]
    def get_current_prices(self, category: Category) -> dict[str, float]
    def get_historical_sales(self, category: Category) -> dict[str, float]
```

### 4.2 WeatherConnector

```python
class WeatherConnector:
    def __init__(self, api_url: str | None = None)
    def fetch_alerts(self, lat: float, lon: float) -> list[WeatherAlert]
    def get_weather_description(self, alerts: list[WeatherAlert]) -> str
```

### 4.3 FootfallConnector

```python
class FootfallConnector:
    def __init__(self, source_path: Path | None = None)
    def load_all(self) -> list[FootfallRecord]
    def get_average_footfall(self, region: str | None = None) -> float
```

### 4.4 IndexClient

```python
class IndexClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 8765)
    def health(self) -> bool
    def find_analogues(self, request: AnalogueRequest, k: int = 5) -> list[AnalogueResult]
```

### 4.5 MarkdownOptimizerAgent

```python
class MarkdownOptimizerAgent:
    def __init__(self, index_client: IndexClient, pos_connector: POSConnector, e2b_executor: E2BExecutor)
    def load_competitor_prices(self, prices: list[CompetitorPrice]) -> None
    def run_category(self, category: Category, pos_records: list[POSRecord], analogues: list[AnalogueResult]) -> list[ElasticityOutput]
```

### 4.6 CategoryDispatcher

```python
class CategoryDispatcher:
    def __init__(self, max_workers: int | None = None)
    def dispatch(self, tasks: dict[Category, dict], index_host: str, index_port: int) -> dict[Category, OptimizationResult]
    @staticmethod
    def build_task_data(pos_records, competitor_prices, analogues) -> dict[Category, dict]
```

### 4.7 E2BExecutor

```python
class E2BExecutor:
    def __init__(self, template_dir: str | None = None)
    def execute(self, script_code: str, csv_data: str, template_name: str = "elasticity.py.j2", timeout: int = 30) -> str
```

### 4.8 SandboxValidator

```python
class SandboxValidator:
    def validate_elasticity_output(self, raw_json: str, category: Category) -> list[ElasticityOutput]
    def check_injection_attempt(self, html_content: str) -> bool
```

### 4.9 ResultAggregator

```python
class ResultAggregator:
    def aggregate(self, category_results: dict[Category, list[ElasticityOutput]], errors: dict) -> PipelineReport
```

### 4.10 MarkdownFormatter

```python
class MarkdownFormatter:
    def format_report(self, report: PipelineReport) -> str
    def format_category_summary(self, result: OptimizationResult) -> str
```

### 4.11 CSVExporter

```python
class CSVExporter:
    def export(self, results: list[OptimizationResult], output_path: Path) -> None
```
