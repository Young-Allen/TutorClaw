"""
Tests for summarizer output format validation.
"""

import pytest

from tutorclaw.self_evolving_memory.summarizers.complex_problem import ComplexProblemSummarizer
from tutorclaw.self_evolving_memory.summarizers.material_study import MaterialStudySummarizer
from tutorclaw.self_evolving_memory.summarizers.error_correction import ErrorCorrectionSummarizer


@pytest.fixture
def sample_events():
    """Sample conversation events for testing."""
    return [
        {"role": "user", "content": "How do I implement a binary search tree in Python?"},
        {"role": "assistant", "content": "Here's how you can implement a BST..."},
        {"role": "user", "content": "Can you show me the insert method?"},
        {"role": "assistant", "content": "The insert method recursively..."},
        {"role": "user", "content": "Thanks, now how do I balance it?"},
        {"role": "assistant", "content": "For balancing, you can use AVL tree or Red-Black tree..."},
    ]


@pytest.fixture
def error_events():
    """Sample error correction events."""
    return [
        {"role": "user", "content": "I'm getting an error: IndexError: list index out of range"},
        {"role": "assistant", "content": "This error occurs because you're accessing an index that doesn't exist."},
        {"role": "user", "content": "How do I fix it?"},
        {"role": "assistant", "content": "You should add bounds checking before accessing the list."},
    ]


@pytest.fixture
def study_events():
    """Sample material study events."""
    return [
        {"role": "user", "content": "Explain the concept of recursion in programming."},
        {"role": "assistant", "content": "Recursion is when a function calls itself..."},
        {"role": "user", "content": "What are the key principles?"},
        {"role": "assistant", "content": "The key principles are: base case and recursive case..."},
    ]


class TestComplexProblemSummarizer:
    """Tests for ComplexProblemSummarizer."""

    @pytest.mark.asyncio
    async def test_summarize_returns_valid_result(self, sample_events):
        """Test that summarize returns a valid SummarizationResult."""
        summarizer = ComplexProblemSummarizer()
        result = await summarizer.summarize(sample_events)

        assert result is not None
        assert result.scene_type == "complex_problem"
        assert result.summary is not None
        assert isinstance(result.summary, dict)
        assert "problem" in result.summary
        assert "solution" in result.summary
        assert "keySteps" in result.summary

    @pytest.mark.asyncio
    async def test_skill_content_generated(self, sample_events):
        """Test that skill content is properly generated."""
        summarizer = ComplexProblemSummarizer()
        result = await summarizer.summarize(sample_events)

        assert result.skill_content is not None
        assert "---" in result.skill_content
        assert "name:" in result.skill_content
        assert "description:" in result.skill_content
        assert "status: experimental" in result.skill_content

    @pytest.mark.asyncio
    async def test_confidence_score_range(self, sample_events):
        """Test that confidence score is between 0 and 1."""
        summarizer = ComplexProblemSummarizer()
        result = await summarizer.summarize(sample_events)

        assert 0.0 <= result.confidence <= 1.0


class TestMaterialStudySummarizer:
    """Tests for MaterialStudySummarizer."""

    @pytest.mark.asyncio
    async def test_summarize_returns_valid_result(self, study_events):
        """Test that summarize returns a valid result."""
        summarizer = MaterialStudySummarizer()
        result = await summarizer.summarize(study_events)

        assert result is not None
        assert result.scene_type == "material_study"
        assert result.summary is not None
        assert "concepts" in result.summary
        assert "keyPoints" in result.summary

    @pytest.mark.asyncio
    async def test_skill_content_format(self, study_events):
        """Test skill content follows Claude Code format."""
        summarizer = MaterialStudySummarizer()
        result = await summarizer.summarize(study_events)

        assert "---" in result.skill_content
        assert result.skill_content.startswith("---")


class TestErrorCorrectionSummarizer:
    """Tests for ErrorCorrectionSummarizer."""

    @pytest.mark.asyncio
    async def test_summarize_returns_valid_result(self, error_events):
        """Test that summarize returns a valid result."""
        summarizer = ErrorCorrectionSummarizer()
        result = await summarizer.summarize(error_events)

        assert result is not None
        assert result.scene_type == "error_correction"
        assert result.summary is not None
        assert "errorType" in result.summary
        assert "rootCause" in result.summary
        assert "fixSolution" in result.summary

    @pytest.mark.asyncio
    async def test_error_pattern_extraction(self, error_events):
        """Test that error patterns are extracted correctly."""
        summarizer = ErrorCorrectionSummarizer()
        result = await summarizer.summarize(error_events)

        assert result.summary["errorType"] != "Unknown error type"
