from __future__ import annotations

import numpy as np
import pytest

from src.shared.models import AnalogueResult, Category
from src.vector.feature_encoder import FeatureEncoder
from src.vector.index_builder import IndexBuilder


class MockEmbeddingModel:
    """Exposes the same encode/encode_single interface as the real EmbeddingModel."""
    _counter = 0

    def __init__(self):
        self._dimension = 64

    @property
    def model(self):
        return self

    @property
    def dimension(self):
        return self._dimension

    def encode(self, texts, show_progress_bar=False, normalize_embeddings=True):
        if isinstance(texts, str):
            texts = [texts]
        MockEmbeddingModel._counter += 1
        seed = 42 + sum(ord(c) for t in texts for c in t)
        vectors = np.random.RandomState(seed).randn(len(texts), self._dimension).astype(np.float32)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    def encode_single(self, text):
        return self.encode(text)[0]


class TestIndexBuilder:
    @pytest.fixture
    def builder(self):
        mock_model = MockEmbeddingModel()
        encoder = FeatureEncoder(embedding_model=mock_model)
        return IndexBuilder(embedding_model=mock_model, encoder=encoder)

    @pytest.fixture
    def sample_analogues(self):
        return [
            AnalogueResult(
                date=f"2024-0{i+1}-01",
                weather_description=desc,
                footfall_avg=f,
                markdown_pct=20.0,
                elasticity_observed=-1.5 + i * 0.1,
                revenue_impact=4000.0,
                category=Category.OUTERWEAR,
                similarity_score=1.0,
            )
            for i, (desc, f) in enumerate([
                ("heavy rain", 300),
                ("light drizzle", 450),
                ("sunny", 600),
                ("snowstorm", 150),
                ("windy", 350),
            ])
        ]

    def test_build_index(self, builder, sample_analogues):
        builder.build(sample_analogues)
        assert builder.index is not None
        assert builder.index.ntotal == len(sample_analogues)
        assert len(builder.metadata) == len(sample_analogues)

    def test_build_empty_index(self, builder):
        builder.build([])
        assert builder.index is not None
        assert builder.index.ntotal == 0

    def test_search_returns_top_k(self, builder, sample_analogues):
        builder.build(sample_analogues)
        query_vec = np.random.RandomState(7).randn(64).astype(np.float32)
        query_vec = query_vec / np.linalg.norm(query_vec)

        results = builder.search(query_vec, k=3)
        assert len(results) == 3
        for r in results:
            assert isinstance(r, AnalogueResult)
            # Inner product can be negative — just verify it's a float
            assert isinstance(r.similarity_score, float)

    def test_search_empty_index(self, builder):
        builder.build([])
        query_vec = np.random.RandomState(7).randn(64).astype(np.float32)
        results = builder.search(query_vec, k=5)
        assert results == []

    def test_search_k_larger_than_index(self, builder, sample_analogues):
        builder.build(sample_analogues)
        query_vec = np.random.RandomState(7).randn(64).astype(np.float32)
        results = builder.search(query_vec, k=100)
        assert len(results) == len(sample_analogues)

    def test_search_results_have_correct_category(self, builder, sample_analogues):
        builder.build(sample_analogues)
        query_vec = np.random.RandomState(7).randn(64).astype(np.float32)
        results = builder.search(query_vec, k=3)
        for r in results:
            assert r.category == Category.OUTERWEAR
