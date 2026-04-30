"""
Error correction summarizer.
对错误纠正过程进行自动总结。
"""

import re
from datetime import datetime
from typing import Any

from tutorclaw.self_evolving_memory.summarizers.base import BaseSummarizer, SummarizationResult


class ErrorCorrectionSummarizer(BaseSummarizer):
    """错误纠正过程总结器。"""

    def get_scene_type(self) -> str:
        return "error_correction"

    async def summarize(self, events: list[dict[str, Any]]) -> SummarizationResult:
        """
        总结错误纠正过程。

        提取：错误类型、根因分析、修复方案、预防措施、相关错误模式。
        """
        error_type = self._extract_error_type(events)
        root_cause = self._extract_root_cause(events)
        fix_solution = self._extract_fix_solution(events)
        prevention = self._extract_prevention(events)
        related_patterns = self._extract_related_patterns(events)

        summary = {
            "errorType": error_type,
            "rootCause": root_cause,
            "fixSolution": fix_solution,
            "prevention": prevention,
            "relatedPatterns": related_patterns,
        }

        skill_content = self._generate_skill_content(summary)
        confidence = self._calculate_confidence(summary)

        return SummarizationResult(
            summary=summary,
            skill_content=skill_content,
            confidence=confidence,
            scene_type=self.get_scene_type(),
        )

    def _extract_error_type(self, events: list[dict[str, Any]]) -> str:
        """提取错误类型。"""
        for event in events:
            content = event.get("content", "")
            error_match = re.search(r"(error|exception|failed)[:\s]+(.+?)(?:\n|$)", content, re.IGNORECASE)
            if error_match:
                return error_match.group(2)[:100]
            if "error" in content.lower() or "exception" in content.lower():
                return content[:150]
        return "Unknown error type"

    def _extract_root_cause(self, events: list[dict[str, Any]]) -> str:
        """提取根因分析。"""
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["because", "cause", "root", "原因", "根因", "due to"]):
                return content[:200]
        return "Root cause not identified"

    def _extract_fix_solution(self, events: list[dict[str, Any]]) -> str:
        """提取修复方案。"""
        solutions = []
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["fix", "resolved", "修复", "解决", "solved", "corrected"]):
                solutions.append(content[:200])
        return solutions[-1] if solutions else "Solution not captured"

    def _extract_prevention(self, events: list[dict[str, Any]]) -> list[str]:
        """提取预防措施。"""
        prevention = []
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["prevent", "avoid", "should", "建议", "预防", "避免"]):
                prevention.append(content[:100])
        return prevention[:3]

    def _extract_related_patterns(self, events: list[dict[str, Any]]) -> list[str]:
        """提取相关错误模式。"""
        patterns = []
        for event in events:
            content = event.get("content", "")
            if any(kw in content.lower() for kw in ["similar", "pattern", "also", "类似", "模式"]):
                patterns.append(content[:80])
        return patterns[:3]

    def _generate_skill_content(self, summary: dict[str, Any]) -> str:
        """生成 skill Markdown 内容。"""
        skill_name = self._generate_skill_name(summary["errorType"])
        return f"""---
name: {skill_name}
description: Error correction pattern for: {summary['errorType'][:100]}
tags: [error-correction, self-evolved]
confidence: {summary.get('confidence', 0.8)}
createdAt: {datetime.now().isoformat()}
status: experimental
---

# {skill_name}

## Error Type
{summary['errorType'][:200]}

## Root Cause
{summary['rootCause'][:300]}

## Fix Solution
{summary['fixSolution'][:300]}

## Prevention
{chr(10).join(f'- {prev}' for prev in summary.get('prevention', [])[:3])}

## Related Patterns
{chr(10).join(f'- {pat}' for pat in summary.get('relatedPatterns', [])[:3])}
"""

    def _generate_skill_name(self, error_type: str) -> str:
        """生成 skill 名称。"""
        error_keywords = error_type.split()[:3]
        return f"error-{' '.join(error_keywords).lower()}" if error_keywords else "error-unknown"

    def _calculate_confidence(self, summary: dict[str, Any]) -> float:
        """计算置信度。"""
        score = 0.4
        if summary.get("errorType") and "Unknown" not in summary.get("errorType", ""):
            score += 0.15
        if summary.get("rootCause") and "not identified" not in summary.get("rootCause", ""):
            score += 0.15
        if summary.get("fixSolution") and "not captured" not in summary.get("fixSolution", ""):
            score += 0.15
        if summary.get("prevention"):
            score += 0.1
        if summary.get("relatedPatterns"):
            score += 0.05
        return min(score, 1.0)
