from __future__ import annotations

import json

import pytest

from src.sandbox.validator import SandboxValidator
from src.shared.models import Category, ElasticityOutput

ELASTICITY_RESULT_JSON = json.dumps({
    "results": [
        {
            "sku": "OUTER-001",
            "current_price": 99.99,
            "competitor_avg_price": 92.49,
            "price_elasticity": -1.52,
            "optimal_price": 89.99,
            "optimal_markdown_pct": 10.0,
            "forecasted_quantity": 18,
            "revenue_impact": 420.0,
            "confidence": 0.75,
        },
        {
            "sku": "OUTER-002",
            "current_price": 79.99,
            "competitor_avg_price": 79.99,
            "price_elasticity": -0.80,
            "optimal_price": 75.99,
            "optimal_markdown_pct": 5.0,
            "forecasted_quantity": 8,
            "revenue_impact": -32.0,
            "confidence": 0.45,
        },
    ]
})


class TestSandboxValidator:
    @pytest.fixture
    def validator(self):
        return SandboxValidator()

    def test_validate_valid_output(self, validator):
        results = validator.validate_elasticity_output(ELASTICITY_RESULT_JSON, Category.OUTERWEAR)
        assert len(results) == 2
        assert all(isinstance(r, ElasticityOutput) for r in results)
        assert results[0].sku == "OUTER-001"
        assert results[0].price_elasticity == -1.52
        assert results[0].category == Category.OUTERWEAR

    def test_validate_invalid_json_raises(self, validator):
        with pytest.raises(Exception):
            validator.validate_elasticity_output("not json", Category.OUTERWEAR)

    def test_validate_missing_results_key_raises(self, validator):
        with pytest.raises(Exception):
            validator.validate_elasticity_output('{"foo": "bar"}', Category.OUTERWEAR)

    def test_validate_skips_invalid_items(self, validator):
        data = json.dumps({"results": [
            {"sku": "OK-1", "current_price": 10, "competitor_avg_price": 9, "price_elasticity": -1.0, "optimal_price": 9, "optimal_markdown_pct": 10, "forecasted_quantity": 5, "revenue_impact": 5, "confidence": 0.5},
            {"bad": "item"},
        ]})
        results = validator.validate_elasticity_output(data, Category.ACCESSORIES)
        assert len(results) == 1
        assert results[0].sku == "OK-1"

    def test_detect_os_import_injection(self, validator):
        assert validator.check_injection_attempt("import os; os.system('rm -rf /')") is True

    def test_detect_subprocess_injection(self, validator):
        assert validator.check_injection_attempt("subprocess.run(['ls'])") is True

    def test_detect_exec_injection(self, validator):
        assert validator.check_injection_attempt("exec('print(1)')") is True

    def test_clean_html_passes(self, validator):
        assert validator.check_injection_attempt("<div><span>$99.99</span></div>") is False

    def test_detect_eval_injection(self, validator):
        assert validator.check_injection_attempt("eval('1+1')") is True

    def test_detect_import_injection(self, validator):
        assert validator.check_injection_attempt("__import__('os')") is True
