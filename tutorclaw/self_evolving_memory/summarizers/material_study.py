"""
Material study summarizer.
对资料研读过程进行自动总结。
"""

from datetime import datetime
from typing import Any

from tutorclaw.self_evolving_memory.summarizers.base import BaseSummarizer, SummarizationResult


class MaterialStudySummarizer(BaseSummarizer):
    """资料研读过程总结器。"""

    def get_scene_type(self) -> str:
        return "material_study"

    async def summarize(self, events: list[dict[str, Any]]) -> SummarizationResult:
        """
        总结资料研读过程。

        提取：核心概念、关键要点、理解难点、实际应用、相关资源链接。
        """
        concepts = self._extract_concepts(events)
        key_points = self._extract_key_points(events)
        difficulties = self._extract_difficulties(events)
        applications = self._extract_applications(events)
        resources = self._extract_resources(events)

        summary = {
            "concepts": concepts,
            "keyPoints": key_points,
            "difficulties": difficulties,
            "applications": applications,
            "resources": resources,
        }

        skill_content = self._generate_skill_content(summary)
        confidence = self._calculate_confidence(summary)

        return SummarizationResult(
            summary=summary,
            skill_content=skill_content,
            confidence=confidence,
            scene_type=self.get_scene_type(),
        )

    def _extract_concepts(self, events: list[dict[str, Any]]) -> list[str]:
        """提取核心概念。"""
        concepts = []
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["concept", "definition", "原理", "概念", "定义"]):
                concepts.append(content[:100])
        return list(dict.fromkeys(concepts))[:5]

    def _extract_key_points(self, events: list[dict[str, Any]]) -> list[str]:
        """提取关键要点。"""
        points = []
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["important", "key", "要点", "重点", "关键"]):
                points.append(content[:150])
        return points[:5]

    def _extract_difficulties(self, events: list[dict[str, Any]]) -> list[str]:
        """提取理解难点。"""
        difficulties = []
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["difficult", "confusing", "hard to", "难点", "困难", "难懂"]):
                difficulties.append(content[:100])
        return difficulties[:3]

    def _extract_applications(self, events: list[dict[str, Any]]) -> list[str]:
        """提取实际应用。"""
        applications = []
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["apply", "use case", "应用", "使用", "实践"]):
                applications.append(content[:100])
        return applications[:3]

    def _extract_resources(self, events: list[dict[str, Any]]) -> list[str]:
        """提取相关资源链接。"""
        resources = []
        for event in events:
            content = event.get("content", "")
            import re

            urls = re.findall(r"https?://[^\s]+", content)
            resources.extend(urls)
        return resources[:5]

    def _generate_skill_content(self, summary: dict[str, Any]) -> str:
        """生成 skill Markdown 内容。"""
        skill_name = self._generate_skill_name(summary["concepts"])
        return f"""---
name: {skill_name}
description: Material study summary covering: {', '.join(summary['concepts'][:2])}
tags: [material-study, self-evolved]
confidence: {summary.get('confidence', 0.8)}
createdAt: {datetime.now().isoformat()}
status: experimental
---

# {skill_name}

## Core Concepts
{chr(10).join(f'- {concept}' for concept in summary.get('concepts', [])[:5])}

## Key Points
{chr(10).join(f'- {point}' for point in summary.get('keyPoints', [])[:5])}

## Difficulties
{chr(10).join(f'- {diff}' for diff in summary.get('difficulties', [])[:3])}

## Applications
{chr(10).join(f'- {app}' for app in summary.get('applications', [])[:3])}

## Resources
{chr(10).join(f'- {res}' for res in summary.get('resources', [])[:5])}
"""

    def _generate_skill_name(self, concepts: list[str]) -> str:
        """生成 skill 名称。"""
        if concepts:
            first_concept = concepts[0][:20].replace(" ", "-").lower()
            return f"study-{first_concept}"
        return "study-unknown"

    def _calculate_confidence(self, summary: dict[str, Any]) -> float:
        """计算置信度。"""
        score = 0.4
        if summary.get("concepts"):
            score += 0.15
        if summary.get("keyPoints"):
            score += 0.15
        if summary.get("difficulties"):
            score += 0.1
        if summary.get("applications"):
            score += 0.1
        if summary.get("resources"):
            score += 0.1
        return min(score, 1.0)
