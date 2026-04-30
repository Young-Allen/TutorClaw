"""
Base summarizer interface for scene summarization.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class SummarizationResult:
    """总结结果数据结构。"""

    summary: dict[str, Any]
    skill_content: str
    confidence: float
    scene_type: str


class BaseSummarizer(ABC):
    """总结器抽象基类。"""

    @abstractmethod
    async def summarize(self, events: list[dict[str, Any]]) -> SummarizationResult:
        """
        对给定的事件列表进行总结。

        Args:
            events: 对话事件列表

        Returns:
            SummarizationResult: 结构化总结结果
        """
        pass

    @abstractmethod
    def get_scene_type(self) -> str:
        """获取场景类型标识。"""
        pass
