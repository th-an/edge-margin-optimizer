from __future__ import annotations

import numpy as np
import pytest

from src.vector.feature_encoder import FeatureEncoder


class MockEmbeddingModel:
    """Exposes the same encode/encode_single interface as the real EmbeddingModel."""
    _counter = 0

    def __init__(self):
        self._dimension = 384

    @property
    def model(self):
        return self

    def get_sentence_embedding_dimension(self):
        return self._dimension

    def encode(self, texts, show_progress_bar=False, normalize_embeddings=True):
        if isinstance(texts, str):
            texts = [texts]
        MockEmbeddingModel._counter += 1
        seed = 42 + sum(ord(c) for t in texts for c in t)
        rng = np.random.RandomState(seed)
        vectors = rng.randn(len(texts), self._dimension).astype(np.float32)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    def encode_single(self, text):
        return self.encode(text)[0]


class TestFeatureEncoder:
    @pytest.fixture
    def encoder(self):
        mock_model = MockEmbeddingModel()
        return FeatureEncoder(embedding_model=mock_model)

    def test_encode_weather_footfall_returns_vector(self, encoder):
        vector = encoder.encode_weather_footfall(
            "heavy rain warning",
            342.0,
            4,
            "outerwear",
        )
        assert isinstance(vector, np.ndarray)
        assert vector.dtype == np.float32
        assert vector.ndim == 1
        assert vector.shape[0] == 384
        assert 0.99 < float(np.linalg.norm(vector)) < 1.01

    def test_encode_without_category(self, encoder):
        vector = encoder.encode_weather_footfall("sunny", 500.0, 7, None)
        assert vector.shape[0] == 384

    def test_encode_batch(self, encoder):
        texts = ["weather: rain | footfall: 200", "weather: sun | footfall: 500"]
        vectors = encoder.encode_batch(texts)
        assert vectors.shape == (2, 384)

    def test_different_inputs_produce_different_vectors(self, encoder):
        v1 = encoder.encode_weather_footfall("heavy rain", 100.0, 1, "outerwear")
        v2 = encoder.encode_weather_footfall("sunny and warm", 1000.0, 7, "sportswear")
        assert not np.allclose(v1, v2)
