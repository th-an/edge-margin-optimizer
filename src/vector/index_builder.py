from __future__ import annotations

import pickle
from pathlib import Path

import faiss
import numpy as np

from ..shared.constants import FAISS_INDEX_PATH, FAISS_METADATA_PATH
from ..shared.logging_config import get_logger
from ..shared.models import AnalogueResult, Category
from .embedding_model import EmbeddingModel
from .feature_encoder import FeatureEncoder

logger = get_logger(__name__)


class IndexBuilder:
    def __init__(
        self,
        embedding_model: EmbeddingModel | None = None,
        encoder: FeatureEncoder | None = None,
    ) -> None:
        self.embedding_model = embedding_model or EmbeddingModel()
        self.encoder = encoder or FeatureEncoder(self.embedding_model)
        self.index: faiss.IndexFlatIP | None = None
        self.metadata: list[dict] = []

    def build(self, historical_analogues: list[AnalogueResult]) -> None:
        if not historical_analogues:
            logger.warning("no historical analogues to index")
            self.index = faiss.IndexFlatIP(self.embedding_model.dimension)
            return

        texts = [
            f"Weather: {a.weather_description} | "
            f"Footfall: {a.footfall_avg:.0f} | "
            f"Category: {a.category}"
            for a in historical_analogues
        ]
        vectors = self.encoder.encode_batch(texts)

        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self.metadata = [a.model_dump() for a in historical_analogues]

        logger.info(
            "built faiss index",
            vectors=len(historical_analogues),
            dimension=vectors.shape[1],
        )

    def save(self, index_path: Path | None = None, metadata_path: Path | None = None) -> None:
        index_path = index_path or FAISS_INDEX_PATH
        metadata_path = metadata_path or FAISS_METADATA_PATH

        index_path.parent.mkdir(parents=True, exist_ok=True)
        if self.index is not None:
            faiss.write_index(self.index, str(index_path))

        with open(metadata_path, "wb") as f:
            pickle.dump(self.metadata, f)

        logger.info("saved index", index=str(index_path), metadata=str(metadata_path))

    def load(self, index_path: Path | None = None, metadata_path: Path | None = None) -> None:
        index_path = Path(index_path) if index_path else FAISS_INDEX_PATH
        metadata_path = Path(metadata_path) if metadata_path else FAISS_METADATA_PATH

        if not index_path.exists() or not metadata_path.exists():
            raise FileNotFoundError(f"Index files not found at {index_path} / {metadata_path}")

        self.index = faiss.read_index(str(index_path))
        with open(metadata_path, "rb") as f:
            self.metadata = pickle.load(f)

        logger.info("loaded index", total=self.index.ntotal)

    def search(self, query_vector: np.ndarray, k: int = 5) -> list[AnalogueResult]:
        if self.index is None or self.index.ntotal == 0:
            return []

        query = query_vector.reshape(1, -1).astype(np.float32)
        distances, indices = self.index.search(query, min(k, self.index.ntotal))

        results: list[AnalogueResult] = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx >= 0 and idx < len(self.metadata):
                meta = self.metadata[idx]
                results.append(
                    AnalogueResult(
                        date=meta["date"],
                        weather_description=meta["weather_description"],
                        footfall_avg=meta["footfall_avg"],
                        markdown_pct=meta["markdown_pct"],
                        elasticity_observed=meta["elasticity_observed"],
                        revenue_impact=meta["revenue_impact"],
                        category=Category(meta["category"]),
                        similarity_score=float(dist),
                    )
                )
        return results
