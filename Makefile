.PHONY: install dev test lint scrape pipeline rebuild-index index-server dashboard healthcheck mock-data

install:
	uv sync

dev:
	uv sync --group dev

test:
	uv run pytest -v

lint:
	uv run ruff check src/ tests/ scripts/

scrape:
	uv run python -m src.scrapers.mcp_server

pipeline:
	uv run python scripts/run_pipeline.py

rebuild-index:
	uv run python scripts/rebuild_index.py

index-server:
	uv run python -m src.vector.index_server

dashboard:
	uv run streamlit run src/output/dashboard.py --server.port 8501

healthcheck:
	uv run python scripts/healthcheck.py

mock-data:
	uv run python scripts/generate_mock_data.py
