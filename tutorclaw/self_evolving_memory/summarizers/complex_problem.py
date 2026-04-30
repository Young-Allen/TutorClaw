"""
Complex problem summarizer.
对复杂解题过程进行结构化总结。
"""

import json
from typing import Any

from tutorclaw.self_evolving_memory.summarizers.base import BaseSummarizer, SummarizationResult


class ComplexProblemSummarizer(BaseSummarizer):
    """复杂解题过程总结器。"""

    def get_scene_type(self) -> str:
        return "complex_problem"

    async def summarize(self, events: list[dict[str, Any]]) -> SummarizationResult:
        """
        总结复杂解题过程。

        提取：问题本质、解题思路、关键步骤、最终方案、潜在扩展点。
        """
        problem = self._extract_problem(events)
        solution = self._extract_solution(events)
        key_steps = self._extract_key_steps(events)
        extensions = self._extract_extensions(events)

        summary = {
            "problem": problem,
            "solution": solution,
            "keySteps": key_steps,
            "extensions": extensions,
        }

        skill_content = self._generate_skill_content(summary)
        confidence = self._calculate_confidence(summary)

        return SummarizationResult(
            summary=summary,
            skill_content=skill_content,
            confidence=confidence,
            scene_type=self.get_scene_type(),
        )

    def _extract_problem(self, events: list[dict[str, Any]]) -> str:
        """提取问题本质。"""
        user_events = [e for e in events if e.get("role") == "user"]
        if user_events:
            first_content = user_events[0].get("content", "")
            return first_content[:500] if len(first_content) > 500 else first_content
        return "Unknown problem"

    def _extract_solution(self, events: list[dict[str, Any]]) -> str:
        """提取解决方案。"""
        assistant_events = [e for e in events if e.get("role") == "assistant"]
        solutions = []
        for event in assistant_events:
            content = event.get("content", "")
            if len(content) > 50:
                solutions.append(content[:300])
        return solutions[-1] if solutions else "Solution not captured"

    def _extract_key_steps(self, events: list[dict[str, Any]]) -> list[str]:
        """提取关键步骤。"""
        steps = []
        for event in events:
            content = event.get("content", "")
            if any(keyword in content.lower() for keyword in ["step", "步骤", "first", "then", "next"]):
                steps.append(content[:150])
        return steps[:5]

    def _extract_extensions(self, events: list[dict[str, Any]]) -> list[str]:
        """提取潜在扩展点。"""
        extensions = []
        for event in events:
            content = event.get("content", "")
            if any(keyword in content.lower() for keyword in ["extend", "further", "also", "另外", "扩展"]):
                extensions.append(content[:100])
        return extensions[:3]

    def _generate_skill_content(self, summary: dict[str, Any]) -> str:
        """生成 skill Markdown 内容。"""
        skill_name = self._generate_skill_name(summary["problem"])
        return f"""---
name: {skill_name}
description: Problem solving pattern for: {summary['problem'][:100]}
tags: [problem-solving, self-evolved]
confidence: {summary.get('confidence', 0.8)}
createdAt: {self._get_timestamp()}
status: experimental
---

# {skill_name}

## Problem Pattern
{summary['problem'][:300]}

## Solution
{summary['solution'][:500]}

## Key Steps
{chr(10).join(f'- {step}' for step in summary.get('keySteps', [])[:5])}

## Applicable Scenarios
{chr(10).join(f'- {ext}' for ext in summary.get('extensions', [])[:3])}
"""

    def _generate_skill_name(self, problem: str) -> str:
        """生成 skill 名称。"""
        words = problem.split()[:3]
        return f"problem-{'-'.join(words).lower()}" if words else "problem-unknown"

    def _calculate_confidence(self, summary: dict[str, Any]) -> float:
        """计算置信度。"""
        score = 0.5
        if summary.get("problem"):
            score += 0.1
        if summary.get("solution"):
            score += 0.15
        if summary.get("keySteps"):
            score += 0.15
        if len(summary.get("keySteps", [])) >= 3:
            score += 0.1
        return min(score, 1.0)

    def _get_timestamp(self) -> str:
        """获取时间戳。"""
        from datetime import datetime

        return datetime.now().isoformat()
