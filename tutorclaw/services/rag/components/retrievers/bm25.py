"""
BM25 Retriever
==============

Sparse keyword-based retriever using BM25 ranking algorithm.
"""

import json
import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from rank_bm25 import BM25Okapi
except ImportError:
    BM25Okapi = None

from ..base import BaseComponent


class BM25Retriever(BaseComponent):
    """
    BM25 sparse retriever.

    Uses the Okapi BM25 ranking algorithm for keyword-based relevance scoring.
    Provides complementary retrieval to dense vector-based approaches.
    """

    name = "bm25_retriever"

    def __init__(
        self,
        kb_base_dir: Optional[str] = None,
        top_k: int = 5,
        k1: float = 1.5,
        b: float = 0.75,
    ):
        """
        Initialize BM25 retriever.

        Args:
            kb_base_dir: Base directory for knowledge bases
            top_k: Number of results to return
            k1: BM25 term frequency saturation parameter (default 1.5)
            b: BM25 document length normalization parameter (default 0.75)
        """
        super().__init__()
        self.kb_base_dir = kb_base_dir or str(
            Path(__file__).resolve().parent.parent.parent.parent.parent.parent
            / "data"
            / "knowledge_bases"
        )
        self.top_k = top_k
        self.k1 = k1
        self.b = b
        self._index: Optional[BM25Okapi] = None
        self._corpus: Optional[List[List[str]]] = None
        self._metadata: Optional[List[Dict]] = None
        self._kb_name: Optional[str] = None

        if BM25Okapi is None:
            self.logger.warning("rank_bm25 not installed, BM25 retriever is disabled")

    def _whitespace_tokenize(self, text: str) -> List[str]:
        """Simple whitespace tokenization."""
        return text.lower().split()

    def _get_bm25_dir(self, kb_name: str) -> Path:
        """Get the BM25 index directory for a KB."""
        return Path(self.kb_base_dir) / kb_name / "bm25"

    def _get_metadata_path(self, kb_name: str) -> Path:
        """Get path to metadata file."""
        return self._get_bm25_dir(kb_name) / "metadata.json"

    def _get_index_path(self, kb_name: str) -> Path:
        """Get path to serialized index file."""
        return self._get_bm25_dir(kb_name) / "index.pkl"

    def _get_chunks_path(self, kb_name: str) -> Path:
        """Get path to tokenized corpus file."""
        return self._get_bm25_dir(kb_name) / "corpus.pkl"

    def _load_index(self, kb_name: str) -> bool:
        """
        Load persisted BM25 index and corpus.

        Args:
            kb_name: Knowledge base name

        Returns:
            True if index loaded successfully, False otherwise
        """
        if self._kb_name == kb_name and self._index is not None:
            return True

        index_path = self._get_index_path(kb_name)
        corpus_path = self._get_chunks_path(kb_name)
        metadata_path = self._get_metadata_path(kb_name)

        if not index_path.exists() or not corpus_path.exists() or not metadata_path.exists():
            self.logger.debug(f"No persisted BM25 index found for KB '{kb_name}'")
            return False

        try:
            with open(index_path, "rb") as f:
                self._index = pickle.load(f)

            with open(corpus_path, "rb") as f:
                self._corpus = pickle.load(f)

            with open(metadata_path, "rb") as f:
                self._metadata = json.load(f)

            self._kb_name = kb_name
            self.logger.info(f"Loaded BM25 index for KB '{kb_name}' ({len(self._corpus)} chunks)")
            return True

        except Exception as e:
            self.logger.warning(f"Failed to load BM25 index: {e}")
            self._index = None
            self._corpus = None
            self._metadata = None
            return False

    async def process(self, query: str, kb_name: str, **kwargs) -> Dict[str, Any]:
        """
        Search using BM25 keyword-based retrieval.

        Args:
            query: Search query
            kb_name: Knowledge base name
            **kwargs: Additional arguments (top_k, mode, etc.)

        Returns:
            Search results dictionary with answer and sources
        """
        top_k = kwargs.get("top_k", self.top_k)

        if BM25Okapi is None:
            self.logger.warning("rank_bm25 not available, returning empty results")
            return self._empty_response(query)

        self.logger.info(f"BM25 search in {kb_name}: {query[:50]}... (top_k={top_k})")

        # Try to load persisted index
        if not self._load_index(kb_name):
            # Build index from llamaindex storage
            await self._build_index(kb_name)
            if self._index is None:
                return self._empty_response(query)

        if self._index is None or self._corpus is None or self._metadata is None:
            return self._empty_response(query)

        # Tokenize query
        query_tokens = self._whitespace_tokenize(query)

        # Get BM25 scores
        scores = self._index.get_scores(query_tokens)

        # Get top-k results
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

        # Build results
        results = []
        content_parts = []
        for idx in top_indices:
            if scores[idx] > 0:
                results.append({
                    "content": self._metadata[idx].get("content", ""),
                    "score": float(scores[idx]),
                    "metadata": self._metadata[idx].get("metadata", {}),
                })
                content = self._metadata[idx].get("content", "").strip()
                if content:
                    content_parts.append(content)

        content = "\n\n".join(content_parts)

        return {
            "query": query,
            "answer": content,
            "content": content,
            "mode": "bm25",
            "provider": "llamaindex",
            "results": results,
        }

    async def _build_index(self, kb_name: str) -> None:
        """
        Build BM25 index from llamaindex storage or vector store chunks.

        Args:
            kb_name: Knowledge base name
        """
        self.logger.info(f"Building BM25 index for KB '{kb_name}'...")

        # Try to get chunks from llamaindex storage
        chunks = await self._extract_chunks_from_llamaindex(kb_name)

        if not chunks:
            self.logger.warning(f"No chunks found for BM25 indexing in KB '{kb_name}'")
            return

        # Tokenize corpus
        self._corpus = [self._whitespace_tokenize(chunk["content"]) for chunk in chunks]
        self._metadata = [{"content": chunk["content"], "metadata": chunk.get("metadata", {})} for chunk in chunks]

        # Build BM25 index
        self._index = BM25Okapi(self._corpus, k1=self.k1, b=self.b)
        self._kb_name = kb_name

        # Persist index
        await self._persist_index(kb_name)

        self.logger.info(f"BM25 index built for KB '{kb_name}' ({len(self._corpus)} chunks)")

    async def _extract_chunks_from_llamaindex(self, kb_name: str) -> List[Dict[str, Any]]:
        """Extract document chunks from llamaindex storage."""
        kb_dir = Path(self.kb_base_dir) / kb_name
        storage_dir = kb_dir / "llamaindex_storage"

        if not storage_dir.exists():
            # Try vector_store directory
            vector_dir = kb_dir / "vector_store"
            metadata_file = vector_dir / "metadata.json"

            if metadata_file.exists():
                try:
                    with open(metadata_file, "r", encoding="utf-8") as f:
                        metadata = json.load(f)
                    return [
                        {"content": item.get("content", ""), "metadata": item.get("metadata", {})}
                        for item in metadata
                        if item.get("content")
                    ]
                except Exception as e:
                    self.logger.warning(f"Failed to load vector store metadata: {e}")

            return []

        try:
            from llama_index.core import StorageContext, load_index_from_storage

            loop = asyncio.get_event_loop()

            def load_index():
                storage_context = StorageContext.from_defaults(persist_dir=str(storage_dir))
                return load_index_from_storage(storage_context)

            index = await loop.run_in_executor(None, load_index)

            chunks = []
            for node in index.docstore.docs.values():
                text = node.text.strip()
                if text:
                    chunks.append({
                        "content": text,
                        "metadata": node.metadata or {},
                    })

            return chunks

        except Exception as e:
            self.logger.warning(f"Failed to extract from llamaindex storage: {e}")
            return []

    async def _persist_index(self, kb_name: str) -> None:
        """Persist BM25 index and corpus to disk."""
        if self._index is None or self._corpus is None or self._metadata is None:
            return

        import asyncio

        bm25_dir = self._get_bm25_dir(kb_name)
        bm25_dir.mkdir(parents=True, exist_ok=True)

        index_path = self._get_index_path(kb_name)
        corpus_path = self._get_chunks_path(kb_name)
        metadata_path = self._get_metadata_path(kb_name)

        loop = asyncio.get_event_loop()

        def write_index():
            with open(index_path, "wb") as f:
                pickle.dump(self._index, f)
            with open(corpus_path, "wb") as f:
                pickle.dump(self._corpus, f)
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(self._metadata, f)

        await loop.run_in_executor(None, write_index)
        self.logger.info(f"BM25 index persisted to {bm25_dir}")

    def _empty_response(self, query: str) -> Dict[str, Any]:
        """Return empty response when no results found."""
        return {
            "query": query,
            "answer": "No BM25 index available. Please initialize the knowledge base first.",
            "content": "",
            "mode": "bm25",
            "provider": "llamaindex",
            "results": [],
        }

    async def build_index(self, kb_name: str, force: bool = False) -> bool:
        """
        Public method to explicitly build or rebuild the BM25 index.

        Args:
            kb_name: Knowledge base name
            force: Force rebuild even if index exists

        Returns:
            True if index built successfully
        """
        if not force and self._load_index(kb_name):
            self.logger.info(f"BM25 index already exists for KB '{kb_name}'")
            return True

        await self._build_index(kb_name)
        return self._index is not None


# Import asyncio at module level for use in _extract_chunks_from_llamaindex
import asyncio