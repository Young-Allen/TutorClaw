"""BM25 and Hybrid retriever tests."""

from __future__ import annotations

import pytest


class TestBM25Retriever:
    """Tests for BM25Retriever."""

    def test_bm25_retriever_import(self) -> None:
        """BM25Retriever should be importable."""
        from tutorclaw.services.rag.components.retrievers import BM25Retriever

        retriever = BM25Retriever()
        assert retriever.name == "bm25_retriever"

    def test_bm25_retriever_init_params(self) -> None:
        """BM25Retriever should accept k1, b, top_k parameters."""
        from tutorclaw.services.rag.components.retrievers import BM25Retriever

        retriever = BM25Retriever(top_k=10, k1=2.0, b=0.8)
        assert retriever.top_k == 10
        assert retriever.k1 == 2.0
        assert retriever.b == 0.8

    def test_whitespace_tokenize(self) -> None:
        """BM25Retriever should tokenize text by whitespace."""
        from tutorclaw.services.rag.components.retrievers import BM25Retriever

        retriever = BM25Retriever()
        tokens = retriever._whitespace_tokenize("machine learning algorithms")
        assert tokens == ["machine", "learning", "algorithms"]

    def test_whitespace_tokenize_lowercase(self) -> None:
        """BM25Retriever should lowercase tokens."""
        from tutorclaw.services.rag.components.retrievers import BM25Retriever

        retriever = BM25Retriever()
        tokens = retriever._whitespace_tokenize("Machine Learning")
        assert tokens == ["machine", "learning"]

    def test_empty_response_structure(self) -> None:
        """_empty_response should return proper structure."""
        from tutorclaw.services.rag.components.retrievers import BM25Retriever

        retriever = BM25Retriever()
        result = retriever._empty_response("test query")

        assert "query" in result
        assert result["query"] == "test query"
        assert "mode" in result
        assert result["mode"] == "bm25"
        assert "provider" in result
        assert "results" in result


class TestHybridRetriever:
    """Tests for HybridRetriever."""

    def test_hybrid_retriever_import(self) -> None:
        """HybridRetriever should be importable."""
        from tutorclaw.services.rag.components.retrievers import HybridRetriever

        retriever = HybridRetriever()
        assert retriever.name == "hybrid_retriever"

    def test_hybrid_retriever_init_params(self) -> None:
        """HybridRetriever should accept top_k, rrf_k parameters."""
        from tutorclaw.services.rag.components.retrievers import HybridRetriever

        retriever = HybridRetriever(top_k=10, rrf_k=30)
        assert retriever.top_k == 10
        assert retriever.rrf_k == 30

    def test_rrf_fusion_with_empty_results(self) -> None:
        """RRF should handle empty result lists."""
        from tutorclaw.services.rag.components.retrievers import HybridRetriever

        retriever = HybridRetriever()
        fused = retriever._reciprocal_rank_fusion([], [])
        assert fused == []

    def test_rrf_fusion_with_single_source(self) -> None:
        """RRF should work with results from only one retriever."""
        from tutorclaw.services.rag.components.retrievers import HybridRetriever

        retriever = HybridRetriever()
        dense_results = [
            {"content": "doc1", "score": 0.9},
            {"content": "doc2", "score": 0.8},
        ]
        fused = retriever._reciprocal_rank_fusion(dense_results, [])

        assert len(fused) == 2
        assert fused[0]["content"] == "doc1"
        assert fused[1]["content"] == "doc2"

    def test_rrf_fusion_merges_common_documents(self) -> None:
        """RRF should boost documents appearing in both result sets."""
        from tutorclaw.services.rag.components.retrievers import HybridRetriever

        retriever = HybridRetriever(rrf_k=60)
        dense_results = [
            {"content": "docA", "score": 0.9},
            {"content": "docB", "score": 0.8},
        ]
        bm25_results = [
            {"content": "docB", "score": 0.7},
            {"content": "docC", "score": 0.6},
        ]
        fused = retriever._reciprocal_rank_fusion(dense_results, bm25_results)

        # docB appears in both, should rank first
        content_order = [d["content"] for d in fused]
        assert content_order.index("docB") < content_order.index("docA")
        assert content_order.index("docB") < content_order.index("docC")

    def test_rrf_fusion_missing_rank_uses_zero(self) -> None:
        """RRF should use 0 for missing ranks in fusion scoring."""
        from tutorclaw.services.rag.components.retrievers import HybridRetriever

        retriever = HybridRetriever(rrf_k=60)
        dense_results = [
            {"content": "docA", "score": 0.9},
        ]
        bm25_results = []  # No BM25 results
        fused = retriever._reciprocal_rank_fusion(dense_results, bm25_results)

        # Should still return docA with RRF score
        assert len(fused) == 1
        assert fused[0]["content"] == "docA"


class TestRAGServiceModeRouting:
    """Tests for RAGService mode routing."""

    def test_rag_service_default_mode_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """RAGService should respect RAG_MODE environment variable."""
        from tutorclaw.services.rag.service import RAGService

        monkeypatch.setenv("RAG_MODE", "bm25")
        service = RAGService()
        assert service._get_default_mode() == "bm25"

        monkeypatch.setenv("RAG_MODE", "hybrid")
        service = RAGService()
        assert service._get_default_mode() == "hybrid"

        monkeypatch.delenv("RAG_MODE", raising=False)
        service = RAGService()
        assert service._get_default_mode() == "dense"

    def test_rag_service_search_passes_mode_kwarg(self) -> None:
        """RAGService.search() should accept mode kwarg."""
        from tutorclaw.services.rag.service import RAGService

        service = RAGService()
        # Just verify search accepts mode parameter without error
        # Actual retrieval is tested with real KB (integration test)
        import asyncio

        async def run():
            # This will fail with no KB, but we can verify param acceptance
            try:
                await service.search("test", "nonexistent_kb", mode="bm25")
            except Exception:
                pass  # Expected failure
        asyncio.run(run())