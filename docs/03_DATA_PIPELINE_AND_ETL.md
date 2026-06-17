# Data Pipeline & ETL

**Project:** Edge Margin Optimizer v0.1.0
**Last Updated:** 2026-06-17

---

## 1. Pipeline Overview

The Edge Margin Optimizer runs a 5-stage pipeline that transforms raw data into actionable markdown pricing recommendations.

```
+----------+    +-----------+    +-------------+    +----------+    +---------+
|  SCRAPE  |--->|  CONNECT  |--->|  RETRIEVE   |--->| COMPUTE  |--->|  OUTPUT |
+----------+    +-----------+    +-------------+    +----------+    +---------+
 Competitor      POS data         FAISS analogues   Sandbox Ep     Reports
 prices          Weather          per category      computation    Dashboard
                 Footfall
```

---

## 2. Stage 1: Data Acquisition (Scrape)

### 2.1 Competitor Price Scraping

**Trigger:** `make pipeline` (with `--scrape` flag) or Dashboard "Run Full Pipeline"
**Duration:** ~30-120 seconds depending on number of competitors and categories

**Process:**

```
config/competitors.yaml
        |
        v
PlaywrightEngine (headless Chromium)
        |
        v
For each competitor x category:
  1. Navigate to URL
  2. Wait for networkidle
  3. Sleep 1.5s (JS rendering)
  4. Extract rendered HTML
        |
        v
competitor_extractors.extract_prices()
  - BeautifulSoup parses HTML
  - CSS selectors extract product cards
  - Extract: product_name, price, original_price
  - Derive SKU: slugify(product_name) prefixed with competitor name
        |
        v
output_writer.write_jsonl()
  - Appends CompetitorPrice records to data/raw/competitor_prices.jsonl
```

**Output Schema (JSONL):**

```json
{
  "id": "comp-a-outer-jacket-pro-123",
  "competitor_name": "CompetitorA",
  "product_name": "Jacket Pro 123",
  "sku": "comp-a-jacket-pro-123",
  "category": "outerwear",
  "price": 89.99,
  "currency": "USD",
  "url": "https://competitora.com/outerwear",
  "scraped_at": "2026-06-17T10:30:00Z",
  "raw_html_hash": "sha256_abcdef..."
}
```

### 2.2 POS Data Loading

**Source:** `data/processed/pos_export.parquet`
**Format:** Apache Parquet (columnar, compressed)

**Schema:**

| Column | Type | Description |
|--------|------|-------------|
| sku | string | Stock Keeping Unit identifier |
| product_name | string | Product display name |
| category | string | Product category (outerwear/sportswear/accessories) |
| current_price | float64 | Current selling price (USD) |
| current_quantity_sold | int64 | Units sold in current period |
| cost_price | float64 | Unit cost price |
| historical_avg_daily_sales | float64 | Average daily sales volume |
| stock_on_hand | int64 | Current inventory level |

### 2.3 Weather Data

**Source:** OpenWeatherMap One Call API 3.0
**Authentication:** `OPENWEATHER_API_KEY` environment variable
**Polling Interval:** 60 minutes (configurable)
**Regions:** 4 configured regions (from `settings.yaml`)

**Output Schema (JSONL):**

```json
{
  "alert_id": "alert-001",
  "region": "northeast",
  "description": "severe weather warning, heavy precipitation",
  "severity": "moderate",
  "precipitation_mm": 15.2,
  "temperature_c": 5.0,
  "wind_speed_kmh": 35.0,
  "issued_at": "2026-06-17T08:00:00Z",
  "valid_until": "2026-06-17T20:00:00Z"
}
```

### 2.4 Footfall Data

**Source:** `data/processed/footfall.parquet`

**Schema:**

| Column | Type | Description |
|--------|------|-------------|
| store_id | string | Store identifier |
| date | date | Observation date |
| daily_visitors | int64 | Total visitors for the day |
| region | string | Store region |

---

## 3. Stage 2: Vector Retrieval

### 3.1 Feature Encoding

**Model:** `all-MiniLM-L6-v2` (384 dimensions, sentence-transformers)

**Encoding Format:**

```
"Weather: {weather_description} | Footfall average: {avg} daily visitors | Month: {month} | Category: {category}"
```

Example:
```
"Weather: light rain, cool temperatures | Footfall average: 1200.0 daily visitors | Month: November | Category: outerwear"
```

### 3.2 FAISS Index

**Type:** `IndexFlatIP` (Flat Inner Product -- cosine similarity on normalized vectors)
**Dimensions:** 384
**Storage:** `data/index/analogues.faiss` (binary) + `data/index/metadata.pkl` (pickle)

### 3.3 Analogue Query

**Input:** `AnalogueRequest(weather_description, footfall_avg, month, category)`
**Process:**
1. Encode request text to 384-dim vector
2. FAISS search for top-k nearest neighbors (inner product)
3. Return `AnalogueResult` objects with similarity scores

**Output Schema:**

```json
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
```

---

## 4. Stage 3: Orchestration

### 4.1 Task Planning

`TaskPlanner.plan_tasks()` groups all data by category:

```
Input:
  - competitor_prices: list[CompetitorPrice]  (all categories)
  - pos_records: list[POSRecord]              (all categories)
  - analogues: list[AnalogueResult]           (all categories)

Output:
  - list[CategoryTask]
    - category: Category
    - skus: list[str]
    - competitor_prices: list[CompetitorPrice]   (filtered to this category)
    - pos_records: list[POSRecord]               (filtered to this category)
    - analogues: list[AnalogueResult]            (filtered to this category)
```

Categories with no POS data are skipped.

### 4.2 Parallel Dispatch

`CategoryDispatcher` uses `ProcessPoolExecutor` to run one OS process per category:

```
CategoryTask[outerwear]  --> Worker Process 1
CategoryTask[sportswear] --> Worker Process 2
CategoryTask[accessories]--> Worker Process 3
```

Each worker:
1. Creates its own `IndexClient`
2. Creates a `MarkdownOptimizerAgent`
3. Computes average elasticity from analogues (fallback: -1.5)
4. Builds input CSV (POS + competitor prices + elasticity)
5. Generates sandbox script via `ElasticityScriptBuilder`
6. Executes in E2B sandbox
7. Validates output via `SandboxValidator`

---

## 5. Stage 4: Sandbox Computation

### 5.1 Input CSV Format

```csv
sku,product_name,current_price,competitor_avg_price,daily_sales,cost_price,stock_on_hand,elasticity
outer-jacket-001,Winter Jacket,120.00,95.00,50,60.00,500,-1.8
outer-coat-002,Rain Coat,85.00,72.00,30,40.00,300,-1.5
```

### 5.2 Elasticity Computation (Midpoint Formula)

```python
Ep = ((Q2 - Q1) / (Q2 + Q1)) / ((P2 - P1) / (P2 + P1))

Where:
  P1 = current_price
  P2 = optimal_price = max(cost_price * 1.05, competitor_avg_price)
  Q1 = daily_sales
  Q2 = Q1 * (P2 / P1) ^ Ep  (power-law demand curve)
```

### 5.3 Optimization Constraints

| Constraint | Value |
|-----------|-------|
| Minimum margin | 5% above cost |
| Maximum markdown | 50% below current price |
| Price floor | `cost_price * 1.05` |
| Quantity cap | `min(forecasted_qty, stock_on_hand)` |

### 5.4 Output JSON Format

```json
{
  "results": [
    {
      "sku": "outer-jacket-001",
      "category": "outerwear",
      "current_price": 120.00,
      "competitor_avg_price": 95.00,
      "price_elasticity": -1.8,
      "optimal_price": 95.00,
      "optimal_markdown_pct": 20.83,
      "forecasted_quantity": 75,
      "revenue_impact": 1537.50,
      "confidence": 0.6
    }
  ]
}
```

### 5.5 Confidence Calculation

```python
confidence = min(abs(elasticity) / 3.0, 1.0)
```

| Elasticity | Confidence |
|-----------|------------|
| -0.5 | 0.17 |
| -1.0 | 0.33 |
| -1.5 | 0.50 |
| -2.0 | 0.67 |
| -2.5 | 0.83 |
| -3.0+ | 1.00 |

---

## 6. Stage 5: Output Generation

### 6.1 Result Aggregation

`ResultAggregator.aggregate()` produces a `PipelineReport`:

```
PipelineReport
  +-- run_id: UUID
  +-- started_at: datetime
  +-- completed_at: datetime
  +-- categories_processed: int
  +-- results: list[OptimizationResult]
  |     +-- category: Category
  |     +-- results: list[ElasticityOutput]
  |     +-- aggregated_revenue_impact: float
  |     +-- execution_time_ms: int
  |     +-- error: str | None
  +-- total_revenue_impact: float
  +-- errors: dict
```

### 6.2 Markdown Report

**Output:** `data/outputs/markdown_report.md`

Contains:
- Header with run ID, date, total revenue impact
- Per-category tables with SKU-level recommendations
- Direction indicators: red circle (negative impact), green circle (positive), grey circle (neutral)
- Error section if any categories failed

### 6.3 CSV Export

**Output:** `data/outputs/markdown_prices.csv`

**Columns:**

| Column | Type | Description |
|--------|------|-------------|
| category | string | Product category |
| sku | string | SKU identifier |
| current_price | float | Current price |
| competitor_avg_price | float | Competitor average |
| price_elasticity | float | Computed Ep |
| optimal_price | float | Recommended price |
| optimal_markdown_pct | float | Recommended markdown % |
| forecasted_quantity | int | Forecasted units sold |
| revenue_impact | float | Projected revenue change |
| confidence | float | Confidence score [0, 1] |

---

## 7. Data Lineage

```
config/competitors.yaml -----> PlaywrightEngine -----> competitor_prices.jsonl
                                                          |
config/categories.yaml ------> TaskPlanner <--------------+
                                                          |
data/processed/pos_export.parquet -> POSConnector --------+
                                                          |
OPENWEATHER_API_KEY -> WeatherConnector -> weather_desc   |
                                                          |
data/processed/footfall.parquet -> FootfallConnector -----+
                                                          |
                                                          v
                                              FAISS Index (analogues.faiss)
                                                          |
                                                          v
                                              CategoryDispatcher
                                                          |
                                              +-----------+-----------+
                                              |           |           |
                                         outerwear   sportswear  accessories
                                              |           |           |
                                              v           v           v
                                          E2B Sandbox (per category)
                                              |           |           |
                                              v           v           v
                                          ElasticityOutput[]
                                              |           |           |
                                              +-----------+-----------+
                                                          |
                                                          v
                                              ResultAggregator
                                                          |
                                              +-----------+-----------+
                                              |                       |
                                              v                       v
                                    markdown_report.md      markdown_prices.csv
```

---

## 8. Rebuild Pipeline

**Trigger:** `make rebuild-index`
**Input:** Historical analogues JSON file
**Process:**

```
1. Load JSON file -> list[AnalogueResult]
2. FeatureEncoder.encode_batch() -> encode each analogue's text to vector
3. IndexBuilder.build() -> create FAISS IndexFlatIP, add vectors
4. IndexBuilder.save() -> write analogues.faiss + metadata.pkl
```

**CLI Options:**

| Flag | Default | Description |
|------|---------|-------------|
| `--input` | `data/raw/historical_analogues.json` | Input JSON path |
| `--index-out` | `data/index/analogues.faiss` | Output FAISS index path |
| `--meta-out` | `data/index/metadata.pkl` | Output metadata path |
