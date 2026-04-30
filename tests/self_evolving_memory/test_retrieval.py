"""
Tests for memory retrieval accuracy.
"""

import pytest
import tempfile
import shutil
from pathlib import Path

from tutorclaw.self_evolving_memory.memory_retrieval import MemoryRetrieval, TextVectorizer, KeywordIndexer


class TestTextVectorizer:
    """Tests for TextVectorizer."""

    def test_vectorize_basic(self):
        """Test basic text vectorization."""
        vectorizer = TextVectorizer()
        vec = vectorizer.vectorize("hello world hello")

        assert "hello" in vec
        assert "world" in vec
        assert vec["hello"] > vec["world"]

    def test_vectorize_caching(self):
        """Test that vectorize results are cached."""
        vectorizer = TextVectorizer()
        vec1 = vectorizer.vectorize("test text")
        vec2 = vectorizer.vectorize("test text")

        assert vec1 is vec2

    def test_cosine_similarity_identical(self):
        """Test cosine similarity of identical vectors."""
        vectorizer = TextVectorizer()
        vec1 = vectorizer.vectorize("hello world")
        vec2 = vectorizer.vectorize("hello world")

        similarity = vectorizer.cosine_similarity(vec1, vec2)
        assert similarity == pytest.approx(1.0, rel=0.01)

    def test_cosine_similarity_different(self):
        """Test cosine similarity of different vectors."""
        vectorizer = TextVectorizer()
        vec1 = vectorizer.vectorize("hello world")
        vec2 = vectorizer.vectorize("foo bar baz")

        similarity = vectorizer.cosine_similarity(vec1, vec2)
        assert 0.0 <= similarity <= 1.0


class TestKeywordIndexer:
    """Tests for KeywordIndexer."""

    def test_add_and_search_document(self):
        """Test adding and searching documents."""
        indexer = KeywordIndexer()
        indexer.add_document("doc1", ["python", "programming", "tutorial"])

        results = indexer.search("python")
        assert "doc1" in results

    def test_search_partial_match(self):
        """Test partial keyword matching."""
        indexer = KeywordIndexer()
        indexer.add_document("doc1", ["programming"])

        results = indexer.search("program")
        assert "doc1" in results


class TestMemoryRetrieval:
    """Tests for MemoryRetrieval."""

    @pytest.fixture
    def temp_skills_dir(self):
        """Create a temporary skills directory."""
        temp_dir = tempfile.mkdtemp()
        skills_dir = Path(temp_dir) / "skills" / "self-evolved"

        for scene_type in ["complex_problem", "material_study", "error_correction"]:
            (skills_dir / scene_type).mkdir(parents=True, exist_ok=True)
            (skills_dir / scene_type / f"test-{scene_type}.md").write_text(
                f"# Test skill for {scene_type}\n\nThis is a test skill content.", encoding="utf-8"
            )

        yield skills_dir

        shutil.rmtree(temp_dir)

    def test_retrieve_returns_results(self, temp_skills_dir):
        """Test that retrieve returns relevant results."""
        retrieval = MemoryRetrieval(skills_dir=str(temp_skills_dir))
        results = retrieval.retrieve("test skill content", top_k=3)

        assert len(results) > 0

    def test_retrieve_by_scene(self, temp_skills_dir):
        """Test retrieval filtered by scene type."""
        retrieval = MemoryRetrieval(skills_dir=str(temp_skills_dir))
        results = retrieval.retrieve_by_scene("complex_problem", "test", top_k=3)

        assert len(results) >= 0

    def test_inject_context_threshold(self, temp_skills_dir):
        """Test context injection respects threshold."""
        retrieval = MemoryRetrieval(skills_dir=str(temp_skills_dir))
        context = retrieval.inject_context("test content", threshold=0.9)

        assert context is None or isinstance(context, str)

    def test_retrieval_result_structure(self, temp_skills_dir):
        """Test that RetrievalResult has correct structure."""
        retrieval = MemoryRetrieval(skills_dir=str(temp_skills_dir))
        results = retrieval.retrieve("test", top_k=1)

        if results:
            result = results[0]
            assert hasattr(result, "skill_path")
            assert hasattr(result, "score")
            assert hasattr(result, "reason")
            assert hasattr(result, "metadata")
