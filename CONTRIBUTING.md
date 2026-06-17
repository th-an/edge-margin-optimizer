# Contributing to Edge Margin Optimizer

Thank you for your interest in contributing. This document outlines the process and standards for contributing to this project.

## Development Setup

```bash
git clone <repository-url>
cd Stack4

make dev                # Install with dev dependencies (pytest, ruff)
playwright install chromium

cp .env.example .env    # Configure API keys
```

## Development Workflow

1. Create a feature branch from `main`
2. Make your changes
3. Run linting and tests before committing:

```bash
make lint               # Ruff linter
make test               # Full test suite
```

4. Submit a pull request

## Code Standards

### Python

- **Target:** Python 3.11+
- **Formatter/Linter:** Ruff (line length 100)
- **Rules:** `E`, `F`, `I`, `N`, `W`, `UP`, `B`, `SIM`
- **Type hints:** Required on all public functions and methods
- **Docstrings:** Required on all public classes and functions

### Module Organization

Follow the existing layered architecture:

```
shared/          <-- zero dependencies (models, constants, exceptions, logging)
connectors/      <-- depends on: shared
scrapers/        <-- depends on: shared
vector/          <-- depends on: shared
orchestrator/    <-- depends on: shared, connectors, scrapers, vector, sandbox
engine/          <-- depends on: shared, orchestrator, vector
sandbox/         <-- depends on: shared
output/          <-- depends on: shared, orchestrator, engine
scripts/         <-- depends on: all of the above
```

Do not introduce circular dependencies between layers.

### Data Models

- All data models use Pydantic v2 and live in `src/shared/models.py`
- New models should follow existing naming conventions (PascalCase)
- Enums should use `StrEnum` and live in `src/shared/models.py`

### Exceptions

- All custom exceptions extend `EdgeOptimizerError` in `src/shared/exceptions.py`
- Use specific exception subclasses (e.g., `SandboxTimeoutError`, not generic `Exception`)

### Logging

- Use `structlog` via `get_logger(__name__)` from `src.shared.logging_config`
- Use structured key-value pairs, not f-strings in log messages

```python
logger.info("processing category", category=cat.value, sku_count=len(skus))
```

## Testing

- **Framework:** pytest with pytest-asyncio (auto mode)
- **Test location:** `tests/` mirroring `src/` structure
- **Fixtures:** Shared fixtures in `tests/conftest.py`
- **Async tests:** Use `async def test_*` functions (auto mode enabled)
- **Naming:** `test_<module_name>.py` per source module

```bash
make test                           # Run all tests
uv run pytest tests/test_engine/    # Run specific test directory
uv run pytest -k "test_dispatcher"  # Run by keyword
uv run pytest --cov=src             # Run with coverage
```

## Adding a New Connector

1. Create `src/connectors/<name>_connector.py`
2. Define a class with `load_all()` returning a list of Pydantic models
3. Add configuration to `config/settings.yaml`
4. Add tests in `tests/test_connectors/`

## Adding a New Competitor

Edit `config/competitors.yaml`:

```yaml
- name: "CompetitorC"
  base_url: "https://www.competitorc.com"
  category_urls:
    outerwear: "https://www.competitorc.com/outerwear"
  selectors:
    product_card: ".product-card"
    product_name: ".product-title"
    price: ".price"
    original_price: ".was-price"
  currency: "USD"
```

## Pull Request Process

1. Ensure `make lint` and `make test` pass
2. Update documentation if adding features or changing behavior
3. Update `CHANGELOG.md` under the `[Unreleased]` section
4. Keep PRs focused -- one feature or fix per PR

## Reporting Issues

- Include Python version, OS, and dependency versions
- Include relevant log output (structured logs from structlog)
- Provide steps to reproduce for bugs
- Include configuration snippets (redact API keys)
