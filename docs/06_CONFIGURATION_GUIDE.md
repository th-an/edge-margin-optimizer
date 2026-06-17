# Configuration Guide

**Project:** Edge Margin Optimizer v0.1.0
**Last Updated:** 2026-06-17

---

## 1. Configuration Files

| File | Purpose |
|------|---------|
| `config/settings.yaml` | Main system configuration |
| `config/categories.yaml` | Product category definitions |
| `config/competitors.yaml` | Competitor scraping targets |
| `.env` | Environment variables (API keys) |

---

## 2. settings.yaml

### 2.1 Scraping

```yaml
scraping:
  playwright:
    headless: true                    # Run browser in headless mode
    timeout_ms: 30000                 # Page navigation timeout (ms)
    max_concurrent_pages: 3           # Max simultaneous browser pages
    user_agent: "Mozilla/5.0 ..."     # Custom user agent string
  output_dir: "data/raw"              # Scraped data output directory
  retry_attempts: 3                   # Retry count for failed scrapes
  retry_delay_seconds: 5              # Delay between retries
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `headless` | bool | `true` | Set `false` to watch browser during development |
| `timeout_ms` | int | `30000` | Increase for slow websites |
| `max_concurrent_pages` | int | `3` | Higher = faster but more memory |
| `retry_attempts` | int | `3` | Number of retries on failure |
| `retry_delay_seconds` | int | `5` | Seconds between retries |

### 2.2 POS (Point of Sale)

```yaml
pos:
  type: "csv"                         # csv | sqlite | odbc
  csv_path: "data/processed/pos_export.parquet"
  date_column: "sale_date"
  sku_column: "sku"
  price_column: "unit_price"
  quantity_column: "quantity_sold"
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `type` | string | `"csv"` | Data source type |
| `csv_path` | string | `data/processed/pos_export.parquet` | Path to POS data file |
| `date_column` | string | `"sale_date"` | Column name for dates |
| `sku_column` | string | `"sku"` | Column name for SKU |
| `price_column` | string | `"unit_price"` | Column name for price |
| `quantity_column` | string | `"quantity_sold"` | Column name for quantity |

### 2.3 Weather

```yaml
weather:
  api_url: "https://api.openweathermap.org/data/3.0/onecall"
  api_key_env: "OPENWEATHER_API_KEY"  # Environment variable name
  regions:
    - "northeast"
    - "midwest"
    - "southeast"
    - "west"
  poll_interval_minutes: 60
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `api_url` | string | OpenWeather One Call URL | API endpoint |
| `api_key_env` | string | `"OPENWEATHER_API_KEY"` | Env var name for API key |
| `regions` | list[string] | 4 US regions | Regions to fetch weather for |
| `poll_interval_minutes` | int | `60` | How often to poll for updates |

### 2.4 Footfall

```yaml
footfall:
  source: "csv"                       # csv | api
  csv_path: "data/processed/footfall.parquet"
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `source` | string | `"csv"` | Data source type |
| `csv_path` | string | `data/processed/footfall.parquet` | Path to footfall data |

### 2.5 Vector Search

```yaml
vector:
  embedding_model: "all-MiniLM-L6-v2"
  index_dim: 384
  index_host: "127.0.0.1"
  index_port: 8765
  top_k_analogues: 5
  similarity_threshold: 0.6
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `embedding_model` | string | `"all-MiniLM-L6-v2"` | Sentence-transformer model name |
| `index_dim` | int | `384` | Vector dimensions (must match model) |
| `index_host` | string | `"127.0.0.1"` | FAISS server host |
| `index_port` | int | `8765` | FAISS server port |
| `top_k_analogues` | int | `5` | Number of analogues to retrieve |
| `similarity_threshold` | float | `0.6` | Minimum similarity score |

### 2.6 Sandbox

```yaml
sandbox:
  template: "base"                    # E2B sandbox template
  timeout_seconds: 30                 # Max execution time
  memory_mb: 512                      # Memory allocation
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `template` | string | `"base"` | E2B template ID |
| `timeout_seconds` | int | `30` | Increase for complex computations |
| `memory_mb` | int | `512` | MB of RAM per sandbox |

### 2.7 Engine

```yaml
engine:
  max_workers: null                   # null = use os.cpu_count()
  category_timeout_seconds: 120
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `max_workers` | int/null | `null` | Max parallel category processes |
| `category_timeout_seconds` | int | `120` | Per-category execution timeout |

### 2.8 Elasticity

```yaml
elasticity:
  default_elasticity: -1.5            # Fallback when data insufficient
  min_markdown_pct: 5.0               # Minimum markdown percentage
  max_markdown_pct: 50.0              # Maximum markdown percentage
  revenue_impact_min_significant: 100.0
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `default_elasticity` | float | `-1.5` | Used when analogues unavailable |
| `min_markdown_pct` | float | `5.0` | Floor for markdown recommendations |
| `max_markdown_pct` | float | `50.0` | Ceiling for markdown recommendations |
| `revenue_impact_min_significant` | float | `100.0` | Minimum impact to flag as significant |

### 2.9 Output

```yaml
output:
  markdown_path: "data/outputs/recommendations.md"
  csv_path: "data/outputs/markdown_prices.csv"
  include_charts: false
```

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `markdown_path` | string | `data/outputs/recommendations.md` | Report output path |
| `csv_path` | string | `data/outputs/markdown_prices.csv` | CSV export path |
| `include_charts` | bool | `false` | Include chart images in reports |

---

## 3. categories.yaml

Defines product categories for optimization:

```yaml
categories:
  - name: outerwear
    product_families:
      - jackets
      - coats
      - rainwear
    seasonal_peak: winter
    typical_elasticity_range: [-2.5, -0.8]
    margin_threshold_pct: 30
```

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Category identifier (must match `Category` enum) |
| `product_families` | list[string] | Sub-categories within this category |
| `seasonal_peak` | string | Peak season (winter, spring, summer, fall) |
| `typical_elasticity_range` | [float, float] | Expected Ep range for validation |
| `margin_threshold_pct` | float | Minimum margin percentage |

**Valid category names:** `outerwear`, `sportswear`, `accessories`

---

## 4. competitors.yaml

Defines competitor websites for price scraping:

```yaml
competitors:
  - name: "CompetitorA"
    base_url: "https://www.competitora.com"
    category_urls:
      outerwear: "https://www.competitora.com/men/jackets-coats"
      sportswear: "https://www.competitora.com/men/activewear"
      accessories: "https://www.competitora.com/accessories"
    selectors:
      product_card: ".product-tile"
      product_name: ".product-name"
      price: ".sales-price .value"
      original_price: ".original-price .value"
    currency: "USD"
```

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Competitor identifier |
| `base_url` | string | Competitor website root URL |
| `category_urls` | dict[string, string] | URLs per category to scrape |
| `selectors.product_card` | string | CSS selector for product container |
| `selectors.product_name` | string | CSS selector for product name |
| `selectors.price` | string | CSS selector for current price |
| `selectors.original_price` | string | CSS selector for original/was price |
| `currency` | string | ISO 4217 currency code |

### Adding a New Competitor

1. Inspect the competitor website to identify CSS selectors
2. Add a new entry to `competitors.yaml`
3. Test with `make scrape` and verify `data/raw/competitor_prices.jsonl`

---

## 5. Environment Variables

| Variable | Required | Source | Description |
|----------|----------|--------|-------------|
| `OPENWEATHER_API_KEY` | For weather data | `.env` | OpenWeatherMap API key |
| `E2B_API_KEY` | For sandbox execution | `.env` | E2B sandbox API key |

Copy `.env.example` to `.env` and fill in values:

```bash
cp .env.example .env
```

---

## 6. CLI Flags

### run_pipeline.py

| Flag | Default | Description |
|------|---------|-------------|
| `--scrape` | off | Run competitor scraper before pipeline |
| `--categories` | `outerwear,sportswear,accessories` | Comma-separated categories to process |
| `--output-dir` | `data/outputs` | Output directory for reports |
| `--dry-run` | off | Plan tasks without executing sandbox |

### rebuild_index.py

| Flag | Default | Description |
|------|---------|-------------|
| `--input` | `data/processed/historical_analogues.json` | Input JSON with analogue records |
| `--index-out` | `data/index/analogues.faiss` | Output FAISS index path |
| `--meta-out` | `data/index/metadata.pkl` | Output metadata path |
