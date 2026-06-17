#!/usr/bin/env python3
"""Healthcheck for all Edge Margin Optimizer components."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx

from src.shared.config_loader import get_config
from src.shared.constants import COMPETITOR_PRICES_FILE, POS_EXPORT_FILE


def check_index_server() -> bool:
    config = get_config()
    try:
        resp = httpx.get(
            f"http://{config.vector.index_host}:{config.vector.index_port}/health",
            timeout=5,
        )
        return resp.status_code == 200
    except Exception:
        return False


def check_data_files() -> bool:
    return COMPETITOR_PRICES_FILE.exists() and POS_EXPORT_FILE.exists()


def main():
    results = {
        "faiss_index": check_index_server(),
        "data_files": check_data_files(),
    }
    all_ok = all(results.values())

    if all_ok:
        print("ALL CHECKS PASSED")
    else:
        print("SOME CHECKS FAILED:")
        for name, ok in results.items():
            print(f"  {name}: {'PASS' if ok else 'FAIL'}")

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
