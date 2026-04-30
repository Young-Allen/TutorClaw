"""
Core memory engine for self-evolving memory system.
事件驱动架构，对话监控，场景识别，置信度评估，异步任务调度。
"""

import asyncio
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Protocol

logger = logging.getLogger(__name__)


class SceneType(Enum):
    """场景类型枚举。"""

    COMPLEX_PROBLEM = "complex_problem"
    MATERIAL_STUDY = "material_study"
    ERROR_CORRECTION = "error_correction"
    UNKNOWN = "unknown"


@dataclass
class ConversationEvent:
    """对话事件数据结构。"""

    role: str
    content: str
    timestamp: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SceneCandidate:
    """场景候选数据结构。"""

    scene_type: SceneType
    confidence: float
    events: list[ConversationEvent]
    summary: dict[str, Any] | None = None


class AsyncTaskScheduler:
    """异步任务调度器，确保不阻塞主对话流程。"""

    def __init__(self):
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running = False
        self._workers: list[asyncio.Task] = []

    async def start(self, num_workers: int = 2):
        """启动调度器工作线程。"""
        if self._running:
            return
        self._running = True
        for _ in range(num_workers):
            task = asyncio.create_task(self._worker())
            self._workers.append(task)

    async def stop(self):
        """停止调度器。"""
        self._running = False
        for worker in self._workers:
            worker.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()

    async def submit(self, coro: Callable):
        """提交异步任务。"""
        await self._queue.put(coro)

    async def _worker(self):
        """工作线程处理队列中的任务。"""
        while self._running:
            try:
                coro = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                await coro
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Task execution error: {e}")


class ConfidenceEvaluator:
    """置信度评估模块。"""

    DEFAULT_THRESHOLD = 0.7

    def __init__(self, threshold: float = DEFAULT_THRESHOLD):
        self.threshold = threshold

    def evaluate(self, scene_type: SceneType, events: list[ConversationEvent]) -> float:
        """
        评估场景置信度。

        Returns:
            0.0 到 1.0 之间的置信度分数
        """
        if not events:
            return 0.0

        score = 0.0

        if scene_type == SceneType.COMPLEX_PROBLEM:
            score = self._evaluate_complex_problem(events)
        elif scene_type == SceneType.MATERIAL_STUDY:
            score = self._evaluate_material_study(events)
        elif scene_type == SceneType.ERROR_CORRECTION:
            score = self._evaluate_error_correction(events)

        return min(max(score, 0.0), 1.0)

    def _evaluate_complex_problem(self, events: list[ConversationEvent]) -> float:
        """评估复杂解题场景。"""
        score = 0.3
        if len(events) > 3:
            score += 0.2
        has_code = any("code" in e.content.lower() or "```" in e.content for e in events)
        if has_code:
            score += 0.3
        has_debug = any(
            "error" in e.content.lower() or "bug" in e.content.lower() or "fix" in e.content.lower()
            for e in events
        )
        if has_debug:
            score += 0.2
        return score

    def _evaluate_material_study(self, events: list[ConversationEvent]) -> float:
        """评估资料研读场景。"""
        score = 0.3
        has_long_text = any(len(e.content) > 500 for e in events)
        if has_long_text:
            score += 0.3
        has_concepts = any(
            "concept" in e.content.lower() or "原理" in e.content or "explain" in e.content.lower()
            for e in events
        )
        if has_concepts:
            score += 0.2
        doc_keywords = ["document", "paper", "article", "pdf", "阅读", "研读"]
        has_doc = any(kw in e.content.lower() for e in events for kw in doc_keywords)
        if has_doc:
            score += 0.2
        return score

    def _evaluate_error_correction(self, events: list[ConversationEvent]) -> float:
        """评估错误纠正场景。"""
        score = 0.3
        has_error_msg = any(
            "error" in e.content.lower() or "exception" in e.content.lower() or "failed" in e.content.lower()
            for e in events
        )
        if has_error_msg:
            score += 0.3
        has_debug = any("traceback" in e.content.lower() or "stack" in e.content.lower() for e in events)
        if has_debug:
            score += 0.2
        has_fix = any("fix" in e.content.lower() or "修复" in e.content or "correct" in e.content.lower() for e in events)
        if has_fix:
            score += 0.2
        return score


class MemoryEngine:
    """
    自进化记忆引擎核心类。

    负责：对话监控、场景识别、触发总结、异步调度。
    """

    def __init__(self, confidence_threshold: float = 0.7, skills_dir: str | None = None):
        self.scheduler = AsyncTaskScheduler()
        self.confidence_evaluator = ConfidenceEvaluator(confidence_threshold)
        self.confidence_threshold = confidence_threshold
        self.skills_dir = skills_dir or "skills/self-evolved"
        self._scene_candidates: list[SceneCandidate] = []
        self._running = False

    async def start(self):
        """启动记忆引擎。"""
        if self._running:
            return
        self._running = True
        await self.scheduler.start()
        logger.info("MemoryEngine started")

    async def stop(self):
        """停止记忆引擎。"""
        self._running = False
        await self.scheduler.stop()
        logger.info("MemoryEngine stopped")

    async def record_event(self, role: str, content: str, metadata: dict[str, Any] | None = None):
        """
        记录对话事件（事件驱动触发）。

        Args:
            role: 角色 (user/assistant/system)
            content: 对话内容
            metadata: 额外元数据
        """
        event = ConversationEvent(
            role=role,
            content=content,
            timestamp=asyncio.get_event_loop().time(),
            metadata=metadata or {},
        )
        await self.scheduler.submit(self._process_event(event))

    async def _process_event(self, event: ConversationEvent):
        """处理单个对话事件。"""
        scene_type = self._identify_scene(event)
        if scene_type != SceneType.UNKNOWN:
            candidate = SceneCandidate(
                scene_type=scene_type,
                confidence=0.5,
                events=[event],
            )
            self._scene_candidates.append(candidate)

    def _identify_scene(self, event: ConversationEvent) -> SceneType:
        """识别场景类型。"""
        content_lower = event.content.lower()

        error_keywords = ["error", "exception", "failed", "bug", "traceback", "错误", "异常", "失败"]
        if any(kw in content_lower for kw in error_keywords):
            return SceneType.ERROR_CORRECTION

        code_keywords = ["code", "function", "implement", "algorithm", "solution", "代码", "函数", "实现"]
        if any(kw in content_lower for kw in code_keywords) and len(event.content) > 200:
            return SceneType.COMPLEX_PROBLEM

        doc_keywords = ["document", "paper", "explain", "concept", "understand", "文档", "概念", "理解", "阅读"]
        if any(kw in content_lower for kw in doc_keywords):
            return SceneType.MATERIAL_STUDY

        return SceneType.UNKNOWN
