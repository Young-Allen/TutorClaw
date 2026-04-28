"""
Hybrid Retriever
================

Combines dense and sparse (BM25) retrieval using Reciprocal Rank Fusion.
"""

from typing import Any, Dict, List, Optional

from .base import BaseRetriever
from .bm25 import BM25Retriever
from .dense import DenseRetriever
from ..base import BaseComponent

class HybridRetriever(BaseComponent):
    """
    Hybrid retriever combining dense and sparse retrieval via RRF fusion.

    Uses Reciprocal Rank Fusion to combine results from DenseRetriever
    and BM25Retriever, providing better coverage than either alone.
    """

    name = "hybrid_retriever"

    def __init__(
        self,
        kb_base_dir: Optional[str] = None,
        top_k: int = 5,
        rrf_k: int = 60,
        dense_top_k: Optional[int] = None,
        bm25_top_k: Optional[int] = None,
    ):
        """
        Initialize hybrid retriever.

        Args:
            kb_base_dir: Base directory for knowledge bases
            top_k: Final number of results to return after fusion
            rrf_k: RRF constant (default 60, higher = more weight to lower ranks)
            dense_top_k: Top-k for dense retrieval (default: top_k * 2)
            bm25_top_k: Top-k for BM25 retrieval (default: top_k * 2)
        """
        super().__init__()
        self.kb_base_dir = kb_base_dir
        self.top_k = top_k
        self.rrf_k = rrf_k
        self.dense_top_k = dense_top_k or (top_k * 2)
        self.bm25_top_k = bm25_top_k or (top_k * 2)

        self._dense_retriever = DenseRetriever(kb_base_dir=kb_base_dir, top_k=self.dense_top_k)
        self._bm25_retriever = BM25Retriever(kb_base_dir=kb_base_dir, top_k=self.bm25_top_k)

    async def process(self, query: str, kb_name: str, **kwargs) -> Dict[str, Any]:
        """
        Search using hybrid dense + BM25 retrieval with RRF fusion.

        Args:
            query: Search query
            kb_name: Knowledge base name
            **kwargs: Additional arguments

        Returns:
            Search results dictionary with fused results and sources
        """
        self.logger.info(f"Hybrid search in {kb_name}: {query[:50]}...")

        # Run dense and BM25 retrieval concurrently
        import asyncio

        dense_task = self._dense_retriever.process(query, kb_name, **kwargs)
        bm25_task = self._bm25_retriever.process(query, kb_name, **kwargs)

        dense_results, bm25_results = await asyncio.gather(dense_task, bm25_task)

        # Extract results from each
        dense_docs = dense_results.get("results", [])
        bm25_docs = bm25_results.get("results", [])

        # Fuse using RRF
        fused = self._reciprocal_rank_fusion(dense_docs, bm25_docs)

        # Build response
        content_parts = []
        sources = []
        for item in fused[:self.top_k]:
            content = item.get("content", "").strip()
            if content:
                content_parts.append(content)
                sources.append(item)

        content = "\n\n".join(content_parts)

        return {
            "query": query,
            "answer": content,
            "content": content,
            "mode": "hybrid",
            "provider": "llamaindex",
            "results": fused[:self.top_k],
        }

    def _reciprocal_rank_fusion(
        self,
        dense_results: List[Dict[str, Any]],
        bm25_results: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Fuse results using Reciprocal Rank Fusion.

        Formula: score(d) = Σ 1/(k + rank_i(d))

        Args:
            dense_results: Results from dense retrieval
            bm25_results: Results from BM25 retrieval

        Returns:
            Fused and ranked results
        """
        scores: Dict[str, float] = {}
        content_to_doc: Dict[str, Dict[str, Any]] = {}

        # Score dense results
        for rank, doc in enumerate(dense_results, start=1):
            content = doc.get("content", "")
            if not content:
                continue
            if content not in scores:
                scores[content] = 0.0
            scores[content] += 1.0 / (self.rrf_k + rank)
            content_to_doc[content] = doc

        # Score BM25 results
        for rank, doc in enumerate(bm25_results, start=1):
            content = doc.get("content", "")
            if not content:
                continue
            if content not in scores:
                scores[content] = 0.0
                content_to_doc[content] = doc
            scores[content] += 1.0 / (self.rrf_k + rank)

        # Sort by fused score descending
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

        fused_results = []
        for content, score in ranked:
            doc = content_to_doc[content].copy()
            doc["score"] = score
            fused_results.append(doc)

        return fused_results