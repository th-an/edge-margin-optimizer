#!/usr/bin/env python3
"""Rebuild the FAISS index from historical analogue data."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.shared.logging_config import get_logger
from src.shared.models import AnalogueResult
from src.vector.index_builder import IndexBuilder

logger = get_logger("rebuild-index")


def main():
    parser = argparse.ArgumentParser(description="Rebuild FAISS index")
    parser.add_argument("--input", default="data/processed/historical_analogues.json", help="JSON file with analogues")
    parser.add_argument("--index-out", default="data/index/analogues.faiss", help="FAISS index output")
    parser.add_argument("--meta-out", default="data/index/metadata.pkl", help="Metadata output")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        logger.error("input file not found", path=str(input_path))
        sys.exit(1)

    with open(input_path) as f:
        raw = json.load(f)

    analogues = [AnalogueResult(**item) for item in raw]
    logger.info("loaded analogues", count=len(analogues))

    builder = IndexBuilder()
    builder.build(analogues)
    builder.save(index_path=Path(args.index_out), metadata_path=Path(args.meta_out))

    logger.info("index rebuilt", vectors=builder.index.ntotal)


if __name__ == "__main__":
    main()
