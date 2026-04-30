"""
Integration tests for self-evolving memory system.
"""

import pytest
import asyncio
import tempfile
import shutil
from pathlib import Path

from tutorclaw.self_evolving_memory.engine import MemoryEngine, SceneType
from tutorclaw.self_evolving_memory.skill_packager import SkillPackager, SkillStatus
from tutorclaw.self_evolving_memory.summarizers.complex_problem import ComplexProblemSummarizer
from tutorclaw.self_evolving_memory.summarizers.material_study import MaterialStudySummarizer
from tutorclaw.self_evolving_memory.summarizers.error_correction import ErrorCorrectionSummarizer
from tutorclaw.self_evolving_memory.storage import StorageManager


class TestEngineIntegration:
    """Integration tests for MemoryEngine."""

    @pytest.fixture
    def temp_skills_dir(self):
        """Create a temporary skills directory."""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir) / "skills" / "self-evolved"
        shutil.rmtree(temp_dir)

    @pytest.mark.asyncio
    async def test_engine_start_stop(self):
        """Test engine can start and stop."""
        engine = MemoryEngine()
        await engine.start()
        assert engine._running is True

        await engine.stop()
        assert engine._running is False

    @pytest.mark.asyncio
    async def test_scene_identification(self):
        """Test scene type identification."""
        engine = MemoryEngine()

        error_event = {"role": "user", "content": "I'm getting an error in my code"}
        assert engine._identify_scene(error_event) == SceneType.ERROR_CORRECTION

        problem_event = {"role": "user", "content": "How do I implement a function to solve this algorithm"}
        assert engine._identify_scene(problem_event) == SceneType.COMPLEX_PROBLEM

        study_event = {"role": "user", "content": "Explain the concept of recursion"}
        assert engine._identify_scene(study_event) == SceneType.MATERIAL_STUDY


class TestSkillPackagerIntegration:
    """Integration tests for SkillPackager."""

    @pytest.fixture
    def temp_skills_dir(self):
        """Create a temporary skills directory."""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir) / "skills" / "self-evolved"
        shutil.rmtree(temp_dir)

    def test_package_and_load_skill(self, temp_skills_dir):
        """Test packaging and loading a skill."""
        packager = SkillPackager(skills_dir=str(temp_skills_dir))

        metadata = SkillMetadata(
            name="test-skill",
            description="A test skill",
            tags=["test"],
            confidence=0.85,
            scene_type="complex_problem",
        )

        skill_content = """---
name: test-skill
description: A test skill
---

# Test Skill
This is a test skill content.
"""

        skill_path = packager.package_skill(skill_content, metadata)
        assert skill_path.exists()

        loaded_metadata = packager.load_metadata(skill_path)
        assert loaded_metadata is not None
        assert loaded_metadata.name == "test-skill"
        assert loaded_metadata.status == SkillStatus.EXPERIMENTAL

    def test_verify_skill(self, temp_skills_dir):
        """Test verifying a skill."""
        packager = SkillPackager(skills_dir=str(temp_skills_dir))

        metadata = SkillMetadata(
            name="test-verify",
            description="Test skill",
            scene_type="complex_problem",
        )

        skill_content = "# Test Skill"
        skill_path = packager.package_skill(skill_content, metadata)

        assert packager.verify_skill(skill_path) is True

        loaded_metadata = packager.load_metadata(skill_path)
        assert loaded_metadata is not None
        assert loaded_metadata.status == SkillStatus.VERIFIED

    def test_reject_skill(self, temp_skills_dir):
        """Test rejecting a skill."""
        packager = SkillPackager(skills_dir=str(temp_skills_dir))

        metadata = SkillMetadata(
            name="test-reject",
            description="Test skill to reject",
            scene_type="material_study",
        )

        skill_content = "# Test Skill"
        skill_path = packager.package_skill(skill_content, metadata)

        assert packager.reject_skill(skill_path) is True
        assert not skill_path.exists()


class TestSummarizersIntegration:
    """Integration tests for summarizers."""

    @pytest.mark.asyncio
    async def test_complex_problem_full_flow(self):
        """Test complete flow for complex problem summarization."""
        events = [
            {"role": "user", "content": "How do I implement a binary search tree?"},
            {"role": "assistant", "content": "Here's the implementation..."},
            {"role": "user", "content": "Show me the insert method"},
            {"role": "assistant", "content": "The insert method works like this..."},
        ]

        summarizer = ComplexProblemSummarizer()
        result = await summarizer.summarize(events)

        assert result.scene_type == "complex_problem"
        assert result.confidence > 0.0
        assert "problem" in result.summary

    @pytest.mark.asyncio
    async def test_error_correction_full_flow(self):
        """Test complete flow for error correction summarization."""
        events = [
            {"role": "user", "content": "Error: IndexError at line 10"},
            {"role": "assistant", "content": "This happens because the index doesn't exist"},
            {"role": "user", "content": "How to fix it?"},
            {"role": "assistant", "content": "Add a bounds check before accessing"},
        ]

        summarizer = ErrorCorrectionSummarizer()
        result = await summarizer.summarize(events)

        assert result.scene_type == "error_correction"
        assert result.summary["errorType"] != "Unknown error type"


class TestStorageIntegration:
    """Integration tests for StorageManager."""

    @pytest.fixture
    def temp_storage_dir(self):
        """Create a temporary storage directory."""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir) / "skills" / "self-evolved"
        shutil.rmtree(temp_dir)

    def test_save_and_load_skill(self, temp_storage_dir):
        """Test saving and loading a skill."""
        storage = StorageManager(skills_dir=str(temp_storage_dir))

        content = "# Test Skill\nThis is test content."
        metadata = {"name": "test", "confidence": 0.9, "status": "experimental"}

        skill_path = storage.save_skill("complex_problem", "test-skill", content, metadata)
        assert skill_path.exists()

        loaded_content, loaded_metadata = storage.load_skill("complex_problem", "test-skill")
        assert loaded_content == content
        assert loaded_metadata["confidence"] == 0.9

    def test_delete_skill(self, temp_storage_dir):
        """Test deleting a skill."""
        storage = StorageManager(skills_dir=str(temp_storage_dir))

        content = "# Test Skill"
        metadata = {"name": "test"}

        storage.save_skill("material_study", "test-delete", content, metadata)
        assert storage.delete_skill("material_study/test-delete") is True

        loaded_content, _ = storage.load_skill("material_study", "test-delete")
        assert loaded_content is None

    def test_list_skills(self, temp_storage_dir):
        """Test listing skills."""
        storage = StorageManager(skills_dir=str(temp_storage_dir))

        storage.save_skill("complex_problem", "skill1", "# Skill 1", {"name": "skill1"})
        storage.save_skill("complex_problem", "skill2", "# Skill 2", {"name": "skill2"})
        storage.save_skill("material_study", "skill3", "# Skill 3", {"name": "skill3"})

        all_skills = storage.list_skills()
        assert len(all_skills) >= 3

        complex_skills = storage.list_skills(scene_type="complex_problem")
        assert len(complex_skills) >= 2

    def test_storage_stats(self, temp_storage_dir):
        """Test getting storage statistics."""
        storage = StorageManager(skills_dir=str(temp_storage_dir))

        storage.save_skill("complex_problem", "skill1", "# Skill 1", {"name": "skill1"})

        stats = storage.get_storage_stats()
        assert "total_skills" in stats
        assert "by_type" in stats
        assert stats["total_skills"] >= 1
