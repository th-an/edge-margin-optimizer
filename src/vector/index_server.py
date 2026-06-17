#!/usr/bin/env python3
"""FAISS Index Server — Long-running process serving historical analogue lookups.

Run: python -m src.vector.index_server
Default: http://127.0.0.1:8765

Endpoints:
  GET  /health  — Liveness check
  POST /query   — Find top-k analogues for given weather+footfall context
  POST /rebuild — Rebuild index from historical data
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from ..shared.config_loader import get_config
from ..shared.logging_config import get_logger
from .feature_encoder import FeatureEncoder
from .index_builder import IndexBuilder

logger = get_logger(__name__)

index_builder = IndexBuilder()
encoder = FeatureEncoder()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from pathlib import Path
    index_path = Path(os.environ.get("FAISS_INDEX_PATH", "data/index/analogues.faiss"))
    meta_path = Path(os.environ.get("FAISS_METADATA_PATH", "data/index/metadata.pkl"))
    try:
        index_builder.load(index_path, meta_path)
        logger.info("index server ready", total_vectors=index_builder.index.ntotal if index_builder.index else 0)
    except FileNotFoundError:
        logger.warning("no index files found — /query will return 503 until /rebuild is called")
    yield


app = FastAPI(title="FAISS Index Server", version="0.1.0", lifespan=lifespan)


class QueryRequest(BaseModel):
    context: dict
    k: int = 5


class RebuildRequest(BaseModel):
    historical_data_path: str = "data/processed/historical_analogues.json"


@app.get("/health")
async def health():
    ready = index_builder.index is not None and index_builder.index.ntotal > 0
    return {"status": "ready" if ready else "empty", "vectors": index_builder.index.ntotal if index_builder.index else 0}


@app.post("/query")
async def query(req: QueryRequest):
    if index_builder.index is None or index_builder.index.ntotal == 0:
        raise HTTPException(status_code=503, detail="FAISS index is not loaded — rebuild first")

    weather = req.context.get("weather_description", "clear conditions")
    footfall = req.context.get("footfall_avg", 0)
    month = req.context.get("month", 6)
    category = req.context.get("category")

    query_vector = encoder.encode_weather_footfall(weather, footfall, month, category)
    results = index_builder.search(query_vector, k=req.k)

    return {"analogues": [r.model_dump() for r in results]}


@app.post("/rebuild")
async def rebuild(req: RebuildRequest):
    import json

    from ..shared.models import AnalogueResult

    try:
        with open(req.historical_data_path) as f:
            raw = json.load(f)
        analogues = [AnalogueResult(**item) for item in raw]
        index_builder.build(analogues)
        index_builder.save()
        return {"status": "ok", "vectors": index_builder.index.ntotal}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"File not found: {req.historical_data_path}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def main():
    config = get_config()
    uvicorn.run("src.vector.index_server:app", host=config.vector.index_host, port=config.vector.index_port, log_level="info")


if __name__ == "__main__":
    main()
