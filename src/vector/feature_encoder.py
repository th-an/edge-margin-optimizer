from __future__ import annotations

import numpy as np

from ..shared.logging_config import get_logger
from .embedding_model import EmbeddingModel

logger = get_logger(__name__)


class FeatureEncoder:
    def __init__(self, embedding_model: EmbeddingModel | None = None) -> None:
        self.embedding_model = embedding_model or EmbeddingModel()

    def encode_weather_footfall(
        self,
        weather_description: str,
        footfall_avg: float,
        month: int,
        category: str | None = None,
    ) -> np.ndarray:
        text_features = [
            f"Weather: {weather_description}",
            f"Footfall average: {footfall_avg:.0f} daily visitors",
            f"Month: {month}",
        ]
        if category:
            text_features.append(f"Category: {category}")

        combined_text = " | ".join(text_features)
        vector = self.embedding_model.encode_single(combined_text)
        return vector

    def encode_batch(self, texts: list[str]) -> np.ndarray:
        return self.embedding_model.encode(texts)
