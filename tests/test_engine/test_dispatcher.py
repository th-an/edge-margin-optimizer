from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.engine.dispatcher import CategoryDispatcher
from src.shared.models import Category


class TestCategoryDispatcher:
    @pytest.fixture
    def dispatcher(self):
        return CategoryDispatcher(max_workers=2)

    def test_build_task_data_groups_by_category(
        self, dispatcher, sample_competitor_prices, sample_pos_records, sample_analogues
    ):
        tasks = dispatcher.build_task_data(
            pos_records=sample_pos_records,
            competitor_prices=sample_competitor_prices,
            analogues=sample_analogues,
        )
        assert len(tasks) > 0
        if Category.OUTERWEAR in tasks:
            outerwear = tasks[Category.OUTERWEAR]
            assert len(outerwear["pos_records"]) > 0
            assert all(
                r["category"] == "outerwear" for r in outerwear["pos_records"]
            )

    def test_skips_category_without_pos(self, dispatcher, sample_competitor_prices, sample_analogues):
        empty_pos = [r for r in []]
        tasks = dispatcher.build_task_data(
            pos_records=empty_pos,
            competitor_prices=sample_competitor_prices,
            analogues=sample_analogues,
        )
        assert len(tasks) == 0

    @patch("src.engine.dispatcher.ProcessPoolExecutor")
    def test_dispatch_uses_process_pool(self, mock_executor_class, dispatcher):
        mock_executor = MagicMock()
        mock_executor_class.return_value.__enter__.return_value = mock_executor

        mock_future = MagicMock()
        mock_future.result.return_value = {
            "category": "outerwear",
            "results": [],
            "aggregated_revenue_impact": 1000.0,
            "execution_time_ms": 123.0,
            "error": None,
        }
        mock_executor.submit.return_value = mock_future

        mock_executor_class.return_value.__enter__.return_value = mock_executor

        tasks = {
            Category.OUTERWEAR: {
                "pos_records": [
                    {"sku": "O-1", "product_name": "X", "category": "outerwear", "current_price": 100.0, "current_quantity_sold": 10, "cost_price": 50.0, "historical_avg_daily_sales": 5.0, "stock_on_hand": 100}
                ],
                "competitor_prices": [],
                "analogues": [],
            }
        }

        with patch("concurrent.futures.as_completed") as mock_as_completed:
            mock_as_completed.return_value = [mock_future]
            results = dispatcher.dispatch(tasks)

        assert Category.OUTERWEAR in results

    def test_dispatch_handles_worker_error(self, dispatcher):
        with patch("src.engine.dispatcher.ProcessPoolExecutor") as mock_executor_class:
            mock_executor = MagicMock()
            mock_executor_class.return_value.__enter__.return_value = mock_executor

            mock_future = MagicMock()
            mock_future.result.side_effect = RuntimeError("worker crashed")
            mock_executor.submit.return_value = mock_future

            with patch("concurrent.futures.as_completed") as mock_as_completed:
                mock_as_completed.return_value = [mock_future]
                tasks = {
                    Category.OUTERWEAR: {
                        "pos_records": [{"sku": "X", "product_name": "Y", "category": "outerwear", "current_price": 10.0, "current_quantity_sold": 1, "cost_price": 5.0, "historical_avg_daily_sales": 1.0, "stock_on_hand": 10}],
                        "competitor_prices": [],
                        "analogues": [],
                    }
                }
                results = dispatcher.dispatch(tasks)

        assert Category.OUTERWEAR in results
        assert results[Category.OUTERWEAR].error is not None
