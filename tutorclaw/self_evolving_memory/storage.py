"""
Storage and eviction management for self-evolved skills.
Markdown + JSON 元数据存储格式，LRU 淘汰机制。
"""

import json
import logging
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class LRUEviction:
    """
    LRU 淘汰机制。

    防止存储空间膨胀。
    """

    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self._access_order: OrderedDict[str, datetime] = OrderedDict()

    def access(self, skill_id: str):
        """记录 skill 访问。"""
        self._access_order[skill_id] = datetime.now()
        self._access_order.move_to_end(skill_id)

    def get_eviction_candidates(self) -> list[str]:
        """获取待淘汰的 skill 列表。"""
        if len(self._access_order) <= self.max_size:
            return []

        excess = len(self._access_order) - self.max_size
        return list(self._access_order.keys())[:excess]

    def remove(self, skill_id: str):
        """移除 skill。"""
        if skill_id in self._access_order:
            del self._access_order[skill_id]


class StorageManager:
    """
    存储管理器。

    负责：
    - Markdown + JSON 元数据存储
    - LRU 淘汰
    - 手动删除
    """

    def __init__(self, skills_dir: str | None = None, max_skills: int = 100):
        self.skills_dir = Path(skills_dir or "skills/self-evolved")
        self.eviction = LRUEviction(max_skills)
        self._ensure_directories()

    def _ensure_directories(self):
        """确保目录存在。"""
        for subdir in ["complex_problem", "material_study", "error_correction"]:
            (self.skills_dir / subdir).mkdir(parents=True, exist_ok=True)

    def save_skill(
        self,
        scene_type: str,
        skill_id: str,
        content: str,
        metadata: dict[str, Any],
    ) -> Path:
        """
        保存 skill 到存储。

        Args:
            scene_type: 场景类型
            skill_id: Skill 标识
            content: Markdown 内容
            metadata: 元数据

        Returns:
            保存的文件路径
        """
        self._check_eviction(scene_type)

        skill_path = self.skills_dir / scene_type / f"{skill_id}.md"
        meta_path = skill_path.with_suffix(".json")

        skill_path.write_text(content, encoding="utf-8")
        meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

        self.eviction.access(skill_id)

        logger.info(f"Skill saved: {skill_path}")
        return skill_path

    def _check_eviction(self, scene_type: str):
        """检查是否需要淘汰。"""
        scene_dir = self.skills_dir / scene_type
        if not scene_dir.exists():
            return

        for skill_path in scene_dir.glob("*.md"):
            skill_id = f"{scene_type}/{skill_path.stem}"
            self.eviction.access(skill_id)

        candidates = self.eviction.get_eviction_candidates()
        for candidate in candidates:
            self.delete_skill(candidate)

    def delete_skill(self, skill_id: str) -> bool:
        """
        删除 skill。

        Args:
            skill_id: Skill 标识 (格式: scene_type/skill_name)

        Returns:
            是否删除成功
        """
        parts = skill_id.split("/")
        if len(parts) != 2:
            logger.error(f"Invalid skill_id format: {skill_id}")
            return False

        scene_type, skill_name = parts
        skill_path = self.skills_dir / scene_type / f"{skill_name}.md"
        meta_path = skill_path.with_suffix(".json")

        try:
            if skill_path.exists():
                skill_path.unlink()
            if meta_path.exists():
                meta_path.unlink()

            self.eviction.remove(skill_id)
            logger.info(f"Skill deleted: {skill_id}")
            return True
        except OSError as e:
            logger.error(f"Failed to delete skill {skill_id}: {e}")
            return False

    def load_skill(self, scene_type: str, skill_id: str) -> tuple[str | None, dict[str, Any] | None]:
        """
        加载 skill 内容。

        Args:
            scene_type: 场景类型
            skill_id: Skill 标识

        Returns:
            (content, metadata) 元组
        """
        skill_path = self.skills_dir / scene_type / f"{skill_id}.md"
        meta_path = skill_path.with_suffix(".json")

        if not skill_path.exists():
            return None, None

        content = skill_path.read_text(encoding="utf-8")
        metadata = {}
        if meta_path.exists():
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))

        self.eviction.access(f"{scene_type}/{skill_id}")
        return content, metadata

    def list_skills(self, scene_type: str | None = None) -> list[dict[str, Any]]:
        """
        列出所有 skills。

        Args:
            scene_type: 可选的场景类型过滤

        Returns:
            Skill 信息列表
        """
        results = []
        search_dirs = []

        if scene_type:
            search_dirs.append(self.skills_dir / scene_type)
        else:
            for st in ["complex_problem", "material_study", "error_correction"]:
                search_dirs.append(self.skills_dir / st)

        for search_dir in search_dirs:
            if not search_dir.exists():
                continue

            for skill_path in search_dir.glob("*.md"):
                meta_path = skill_path.with_suffix(".json")
                metadata = {}
                if meta_path.exists():
                    try:
                        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
                    except json.JSONDecodeError:
                        pass

                results.append(
                    {
                        "scene_type": search_dir.name,
                        "skill_id": skill_path.stem,
                        "path": str(skill_path),
                        "metadata": metadata,
                    }
                )

        return results

    def get_storage_stats(self) -> dict[str, Any]:
        """获取存储统计信息。"""
        total = 0
        by_type = {}

        for scene_type in ["complex_problem", "material_study", "error_correction"]:
            scene_dir = self.skills_dir / scene_type
            if scene_dir.exists():
                count = len(list(scene_dir.glob("*.md")))
                by_type[scene_type] = count
                total += count

        return {
            "total_skills": total,
            "by_type": by_type,
            "max_capacity": self.eviction.max_size,
            "utilization": f"{(total / self.eviction.max_size * 100):.1f}%" if self.eviction.max_size > 0 else "0%",
        }
