from __future__ import annotations

import pytest

from src.orchestrator.task_planner import TaskPlanner
from src.shared.models import Category


class TestTaskPlanner:
    @pytest.fixture
    def planner(self):
        return TaskPlanner()

    def test_plan_tasks_matches_categories(
        self, planner, sample_competitor_prices, sample_pos_records, sample_analogues
    ):
        tasks = planner.plan_tasks(
            categories=[Category.OUTERWEAR, Category.SPORTSWEAR],
            competitor_prices=sample_competitor_prices,
            pos_records=sample_pos_records,
            analogues=sample_analogues,
        )
        assert len(tasks) == 2
        task_categories = {t.category for t in tasks}
        assert Category.OUTERWEAR in task_categories
        assert Category.SPORTSWEAR in task_categories

    def test_skips_category_without_pos_data(self, planner, sample_competitor_prices, sample_analogues):
        tasks = planner.plan_tasks(
            categories=[Category.ACCESSORIES],
            competitor_prices=sample_competitor_prices,
            pos_records=[],  # no pos data
            analogues=sample_analogues,
        )
        assert len(tasks) == 0

    def test_filters_competitor_prices_by_category(
        self, planner, sample_competitor_prices, sample_pos_records, sample_analogues
    ):
        tasks = planner.plan_tasks(
            categories=[Category.OUTERWEAR],
            competitor_prices=sample_competitor_prices,
            pos_records=sample_pos_records,
            analogues=sample_analogues,
        )
        task = tasks[0]
        outerwear_competitors = [c for c in task.competitor_prices if c.category != Category.OUTERWEAR]
        assert len(outerwear_competitors) == 0

    def test_task_contains_correct_sku_count(
        self, planner, sample_competitor_prices, sample_pos_records, sample_analogues
    ):
        tasks = planner.plan_tasks(
            categories=[Category.OUTERWEAR],
            competitor_prices=sample_competitor_prices,
            pos_records=sample_pos_records,
            analogues=sample_analogues,
        )
        task = tasks[0]
        outerwear_skus = [p for p in sample_pos_records if p.category == Category.OUTERWEAR]
        assert len(task.skus) == len(outerwear_skus)
