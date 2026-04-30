"""
Skill packager for converting summaries to reusable skills.
将总结封装为标准 Claude Code skill 格式。
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class SkillStatus(Enum):
    """Skill 状态枚举。"""

    EXPERIMENTAL = "experimental"
    VERIFIED = "verified"
    REJECTED = "rejected"


@dataclass
class SkillMetadata:
    """Skill 元数据。"""

    name: str
    description: str
    tags: list[str] = field(default_factory=list)
    confidence: float = 0.8
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    status: SkillStatus = SkillStatus.EXPERIMENTAL
    scene_type: str = ""


class SkillPackager:
    """
    Skill 封装器。

    负责：
    - 生成符合 Claude Code skill 规范的 Markdown 文件
    - 管理 Skill 元数据
    - 存储与分类
    - 状态机管理
    """

    def __init__(self, skills_dir: str | None = None):
        self.skills_dir = Path(skills_dir or "skills/self-evolved")
        self._ensure_directories()

    def _ensure_directories(self):
        """确保目录结构存在。"""
        for subdir in ["complex_problem", "material_study", "error_correction"]:
            (self.skills_dir / subdir).mkdir(parents=True, exist_ok=True)

    def package_skill(
        self,
        skill_content: str,
        metadata: SkillMetadata,
    ) -> Path:
        """
        将总结封装为 skill 文件。

        Args:
            skill_content: Skill Markdown 内容
            metadata: Skill 元数据

        Returns:
            封装的 skill 文件路径
        """
        skill_path = self._get_skill_path(metadata)
        metadata_path = skill_path.with_suffix(".json")

        skill_path.write_text(skill_content, encoding="utf-8")
        metadata_path.write_text(json.dumps(self._metadata_to_dict(metadata), indent=2, ensure_ascii=False), encoding="utf-8")

        logger.info(f"Skill packaged: {skill_path}")
        return skill_path

    def _get_skill_path(self, metadata: SkillMetadata) -> Path:
        """获取 skill 文件路径。"""
        safe_name = metadata.name.replace(" ", "-").lower()
        return self.skills_dir / metadata.scene_type / f"{safe_name}.md"

    def _metadata_to_dict(self, metadata: SkillMetadata) -> dict[str, Any]:
        """将元数据转换为字典。"""
        return {
            "name": metadata.name,
            "description": metadata.description,
            "tags": metadata.tags,
            "confidence": metadata.confidence,
            "createdAt": metadata.created_at,
            "status": metadata.status.value,
            "sceneType": metadata.scene_type,
        }

    def load_metadata(self, skill_path: Path) -> SkillMetadata | None:
        """从 skill 文件加载元数据。"""
        metadata_path = skill_path.with_suffix(".json")
        if not metadata_path.exists():
            return None

        try:
            data = json.loads(metadata_path.read_text(encoding="utf-8"))
            return SkillMetadata(
                name=data["name"],
                description=data["description"],
                tags=data.get("tags", []),
                confidence=data.get("confidence", 0.8),
                created_at=data.get("createdAt", ""),
                status=SkillStatus(data.get("status", "experimental")),
                scene_type=data.get("sceneType", ""),
            )
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to load metadata from {metadata_path}: {e}")
            return None

    def verify_skill(self, skill_path: Path) -> bool:
        """
        确认 skill 有效。

        Args:
            skill_path: Skill 文件路径

        Returns:
            是否确认成功
        """
        metadata = self.load_metadata(skill_path)
        if not metadata:
            return False

        metadata.status = SkillStatus.VERIFIED
        metadata_path = skill_path.with_suffix(".json")
        metadata_path.write_text(json.dumps(self._metadata_to_dict(metadata), indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info(f"Skill verified: {skill_path}")
        return True

    def reject_skill(self, skill_path: Path) -> bool:
        """
        拒绝并删除 skill。

        Args:
            skill_path: Skill 文件路径

        Returns:
            是否删除成功
        """
        metadata_path = skill_path.with_suffix(".json")
        try:
            if skill_path.exists():
                skill_path.unlink()
            if metadata_path.exists():
                metadata_path.unlink()
            logger.info(f"Skill rejected and deleted: {skill_path}")
            return True
        except OSError as e:
            logger.error(f"Failed to delete skill {skill_path}: {e}")
            return False

    def list_skills(self, scene_type: str | None = None, status: SkillStatus | None = None) -> list[Path]:
        """
        列出符合条件的 skills。

        Args:
            scene_type: 场景类型过滤
            status: 状态过滤

        Returns:
            Skill 文件路径列表
        """
        skills = []
        search_dirs = [self.skills_dir / scene_type] if scene_type else [self.skills_dir / s for s in ["complex_problem", "material_study", "error_correction"]]

        for search_dir in search_dirs:
            if not search_dir.exists():
                continue
            for skill_path in search_dir.glob("*.md"):
                if status:
                    metadata = self.load_metadata(skill_path)
                    if metadata and metadata.status == status:
                        skills.append(skill_path)
                else:
                    skills.append(skill_path)

        return skills
