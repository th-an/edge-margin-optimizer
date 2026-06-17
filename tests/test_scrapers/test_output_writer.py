from __future__ import annotations

import tempfile
from pathlib import Path

from src.scrapers.output_writer import read_jsonl, write_jsonl


class TestOutputWriter:
    def test_write_and_read_jsonl(self, sample_competitor_prices):
        with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
            tmp_path = Path(f.name)

        try:
            write_jsonl(sample_competitor_prices, tmp_path)
            assert tmp_path.exists()

            loaded = read_jsonl(tmp_path)
            assert len(loaded) == len(sample_competitor_prices)
            assert loaded[0].sku == sample_competitor_prices[0].sku
            assert loaded[0].price == sample_competitor_prices[0].price
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_write_appends_existing_file(self, sample_competitor_prices):
        with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
            tmp_path = Path(f.name)

        try:
            write_jsonl(sample_competitor_prices[:1], tmp_path)
            write_jsonl(sample_competitor_prices[1:], tmp_path)
            loaded = read_jsonl(tmp_path)
            assert len(loaded) == len(sample_competitor_prices)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_read_missing_file(self):
        loaded = read_jsonl(Path("/nonexistent/file.jsonl"))
        assert loaded == []

    def test_read_empty_lines(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
            f.write("\n\n")
            tmp_path = Path(f.name)

        try:
            loaded = read_jsonl(tmp_path)
            assert loaded == []
        finally:
            tmp_path.unlink(missing_ok=True)
