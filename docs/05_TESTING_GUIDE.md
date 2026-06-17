# Testing Guide

**Project:** Edge Margin Optimizer v0.1.0
**Last Updated:** 2026-06-17

---

## 1. Test Framework

| Tool | Version | Purpose |
|------|---------|---------|
| pytest | >= 8.0.0 | Test runner |
| pytest-asyncio | >= 0.24.0 | Async test support (auto mode) |
| pytest-mock | >= 3.14.0 | Mocking and fixtures |
| pytest-cov | >= 6.0.0 | Coverage reporting |

**Configuration** (from `pyproject.toml`):

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
```

## 2. Running Tests

```bash
make test                           # Run all tests (verbose)
uv run pytest                       # Run all tests
uv run pytest tests/test_engine/    # Run specific directory
uv run pytest -k "test_dispatcher"  # Run by keyword match
uv run pytest -x                    # Stop on first failure
uv run pytest --tb=short            # Shorter tracebacks
uv run pytest --cov=src             # With coverage report
uv run pytest --cov=src --cov-report=term-missing  # Coverage with missing lines
```

## 3. Test Structure

```
tests/
├── conftest.py                     # Shared fixtures
├── test_integration.py             # End-to-end pipeline test
├── test_engine/
│   └── test_dispatcher.py          # CategoryDispatcher tests
├── test_orchestrator/
│   └── test_task_planner.py        # TaskPlanner tests
├── test_output/
│   ├── test_csv_exporter.py        # CSVExporter tests
│   └── test_markdown_formatter.py  # MarkdownFormatter tests
├── test_sandbox/
│   ├── test_validator.py           # SandboxValidator tests
│   └── test_security.py            # Injection detection tests
├── test_scrapers/
│   ├── test_extractors.py          # HTML extraction tests
│   └── test_output_writer.py       # JSONL read/write tests
├── test_shared/
│   └── test_models.py              # Pydantic model tests
└── test_vector/
    ├── test_index_builder.py       # FAISS index build/search tests
    └── test_feature_encoder.py     # Feature encoding tests
```

## 4. Shared Fixtures

All shared fixtures are defined in `tests/conftest.py`:

| Fixture | Type | Description |
|---------|------|-------------|
| `sample_competitor_prices` | `list[CompetitorPrice]` | Sample scraped competitor pricing data |
| `sample_pos_records` | `list[POSRecord]` | Sample point-of-sale records |
| `sample_analogues` | `list[AnalogueResult]` | Sample historical analogues |
| `sample_elasticity_outputs` | `list[ElasticityOutput]` | Sample elasticity computation results |

### Using Fixtures

```python
def test_my_function(sample_pos_records):
    # sample_pos_records is automatically injected
    assert len(sample_pos_records) > 0
```

## 5. Writing Tests

### 5.1 Unit Test Pattern

```python
from src.shared.models import Category, POSRecord

def test_pos_connector_loads_records(tmp_path):
    # Arrange
    connector = POSConnector(source_path=tmp_path / "test.parquet")

    # Act
    records = connector.load_all()

    # Assert
    assert len(records) > 0
    assert all(isinstance(r, POSRecord) for r in records)
```

### 5.2 Async Test Pattern

```python
async def test_playwright_engine_fetches_page():
    async with PlaywrightEngine(headless=True) as engine:
        html = await engine.fetch_rendered("https://example.com")
        assert "<html" in html
```

### 5.3 Mocking External Services

```python
from pytest_mock import MockerFixture

def test_weather_connector(mocker: MockerFixture):
    mock_get = mocker.patch("httpx.get")
    mock_get.return_value.json.return_value = {"alerts": []}

    connector = WeatherConnector()
    alerts = connector.fetch_alerts(lat=40.7, lon=-74.0)

    assert alerts == []
```

## 6. Test Coverage

### 6.1 Covered Modules

| Module | Test File(s) | Coverage |
|--------|-------------|----------|
| `shared/models.py` | `test_models.py` | All 13 models, validation, serialization |
| `scrapers/competitor_extractors.py` | `test_extractors.py` | HTML parsing, selector extraction |
| `scrapers/output_writer.py` | `test_output_writer.py` | JSONL read/write roundtrip |
| `vector/index_builder.py` | `test_index_builder.py` | Build, save, load, search with mock embeddings |
| `vector/feature_encoder.py` | `test_feature_encoder.py` | Weather/footfall encoding |
| `orchestrator/task_planner.py` | `test_task_planner.py` | Category grouping, empty data handling |
| `engine/dispatcher.py` | `test_dispatcher.py` | Task dispatch, build_task_data |
| `sandbox/validator.py` | `test_validator.py`, `test_security.py` | Output validation, injection detection |
| `output/markdown_formatter.py` | `test_markdown_formatter.py` | Report formatting |
| `output/csv_exporter.py` | `test_csv_exporter.py` | CSV export |
| Integration | `test_integration.py` | Full pipeline with synthetic data |

### 6.2 Coverage Gaps

The following modules do not have dedicated unit tests:

| Module | Reason |
|--------|--------|
| `connectors/*` | Require external data files or API keys |
| `engine/worker.py` | Tested indirectly via integration test |
| `engine/supervisor.py` | Requires process-level testing |
| `orchestrator/agent.py` | Requires E2B sandbox and LLM |
| `orchestrator/elasticity_builder.py` | Template rendering |
| `orchestrator/result_aggregator.py` | Aggregation logic |
| `sandbox/e2b_executor.py` | Requires E2B API key |
| `scrapers/mcp_server.py` | Requires MCP stdio transport |
| `scrapers/playwright_engine.py` | Requires browser installation |
| `vector/index_client.py` | Requires running index server |
| `vector/index_server.py` | Requires FastAPI test client |
| `vector/embedding_model.py` | Requires model download |
| `output/dashboard.py` | Requires Streamlit test infrastructure |

## 7. Integration Testing

The integration test (`tests/test_integration.py`) runs the full pipeline with synthetic data:

```bash
uv run pytest tests/test_integration.py -v
```

It tests:
1. Task planning from synthetic data
2. Category dispatch (mocked sandbox)
3. Result aggregation
4. Markdown report generation
5. CSV export

## 8. Linting

```bash
make lint               # Run ruff on src/, tests/, scripts/
uv run ruff check .     # Run ruff on entire project
uv run ruff check --fix # Auto-fix linting issues
```

**Ruff rules enabled:** `E`, `F`, `I`, `N`, `W`, `UP`, `B`, `SIM`
