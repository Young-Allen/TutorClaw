"""Repo-native continuity evaluation for summary, memory, and notebook context."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import json
from pathlib import Path
import shutil
import tempfile
from typing import Any

import yaml
from pydantic import BaseModel, Field

from tutorclaw.core.stream import StreamEvent, StreamEventType
from tutorclaw.services.notebook.service import NotebookManager, RecordType
from tutorclaw.services.session.sqlite_store import SQLiteSessionStore

DEFAULT_THRESHOLDS: dict[str, float] = {
    "H@50": 0.50,
    "H@75": 0.75,
    "H@85": 0.85,
    "H@90": 0.90,
}


class EvalMode(str, Enum):
    """Evaluation execution mode."""

    FIXTURE = "fixture"
    LIVE = "live"


class SummaryTarget(str, Enum):
    """Summary evaluation target."""

    CONTEXT_TEXT = "context_text"
    SUMMARY = "summary"


class MemoryTarget(str, Enum):
    """Memory evaluation target."""

    PROFILE = "profile"
    SUMMARY = "summary"
    MEMORY_CONTEXT = "memory_context"


class TextExpectation(BaseModel):
    """Substring-based expectation rules."""

    contains_all: list[str] = Field(default_factory=list)
    contains_any: list[str] = Field(default_factory=list)
    excludes: list[str] = Field(default_factory=list)


class DialogueTurn(BaseModel):
    """One dialogue turn pair."""

    user: str
    assistant: str


class MemoryTurn(DialogueTurn):
    """One dialogue turn pair plus fixture memory rewrites."""

    fixture_profile: str | None = None
    fixture_summary: str | None = None


class SummaryCheckpoint(BaseModel):
    """One summary checkpoint after replaying a target turn."""

    id: str
    after_turn: int
    expected: TextExpectation = Field(default_factory=TextExpectation)
    target: SummaryTarget = SummaryTarget.CONTEXT_TEXT
    fixture_summary: str | None = None
    history_budget: int | None = None
    summary_budget: int | None = None
    recent_budget: int | None = None


class MemoryCheckpoint(BaseModel):
    """One memory checkpoint after replaying a target turn."""

    id: str
    after_turn: int
    expected: TextExpectation = Field(default_factory=TextExpectation)
    target: MemoryTarget = MemoryTarget.PROFILE


class SummaryCase(BaseModel):
    """Conversation-summary evaluation case."""

    id: str
    description: str = ""
    language: str = "en"
    turns: list[DialogueTurn] = Field(default_factory=list)
    checkpoints: list[SummaryCheckpoint] = Field(default_factory=list)


class MemoryCase(BaseModel):
    """Global-memory evaluation case."""

    id: str
    description: str = ""
    language: str = "en"
    turns: list[MemoryTurn] = Field(default_factory=list)
    checkpoints: list[MemoryCheckpoint] = Field(default_factory=list)


class NotebookSeedRecord(BaseModel):
    """Seed record for a notebook."""

    alias: str
    type: RecordType | str = RecordType.CHAT
    title: str
    summary: str = ""
    user_query: str
    output: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    kb_name: str | None = None


class NotebookSeed(BaseModel):
    """Seed notebook for notebook-history evaluation."""

    alias: str
    name: str
    description: str = ""
    color: str = "#3B82F6"
    icon: str = "book"
    records: list[NotebookSeedRecord] = Field(default_factory=list)


class NotebookReference(BaseModel):
    """Notebook reference expressed in stable aliases."""

    notebook_alias: str
    record_aliases: list[str] = Field(default_factory=list)


class NotebookCase(BaseModel):
    """Notebook-history evaluation case."""

    id: str
    description: str = ""
    language: str = "en"
    notebooks: list[NotebookSeed] = Field(default_factory=list)
    references: list[NotebookReference] = Field(default_factory=list)
    user_question: str
    expected: TextExpectation = Field(default_factory=TextExpectation)
    expected_record_aliases: list[str] = Field(default_factory=list)
    fixture_selected_record_aliases: list[str] = Field(default_factory=list)
    fixture_observation: str = ""


class ContinuityEvalSuite(BaseModel):
    """Top-level continuity evaluation suite."""

    id: str = "context-continuity"
    title: str = "TutorClaw Context Continuity Eval"
    summary_cases: list[SummaryCase] = Field(default_factory=list)
    memory_cases: list[MemoryCase] = Field(default_factory=list)
    notebook_cases: list[NotebookCase] = Field(default_factory=list)


@dataclass
class CheckReport:
    """One scored checkpoint result."""

    layer: str
    case_id: str
    checkpoint_id: str
    turn_index: int
    score: float
    passed: bool
    matched: list[str]
    missing: list[str]
    unexpected: list[str]
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LayerReport:
    """Aggregate metrics for one evaluation layer."""

    layer: str
    total: int
    passed: int
    accuracy: float
    average_score: float
    continuity_turns: dict[str, int]
    checkpoints: list[CheckReport]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["checkpoints"] = [check.to_dict() for check in self.checkpoints]
        return payload


@dataclass
class SuiteReport:
    """Aggregate metrics for the full evaluation suite."""

    suite_id: str
    title: str
    mode: str
    overall_accuracy: float
    overall_average_score: float
    layers: list[LayerReport]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["layers"] = [layer.to_dict() for layer in self.layers]
        return payload


@dataclass
class _MemorySnapshot:
    profile: str
    summary: str


class _FixtureMemoryService:
    """Memory service that uses deterministic fixture rewrites."""

    def __init__(
        self,
        *,
        fixture_turns: list[MemoryTurn],
        path_service: Any,
        store: SQLiteSessionStore,
    ) -> None:
        self._fixture_turns = fixture_turns
        self._active_turn_index = 0
        self._memory_dir = path_service.get_memory_dir()
        self._memory_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, which: str) -> Path:
        return self._memory_dir / ("PROFILE.md" if which == "profile" else "SUMMARY.md")

    def read_file(self, which: str) -> str:
        path = self._path(which)
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8").strip()

    def write_file(self, which: str, content: str) -> None:
        normalized = str(content or "").strip()
        path = self._path(which)
        path.parent.mkdir(parents=True, exist_ok=True)
        if normalized:
            path.write_text(normalized, encoding="utf-8")
        elif path.exists():
            path.unlink()

    def read_profile(self) -> str:
        return self.read_file("profile")

    def read_summary(self) -> str:
        return self.read_file("summary")

    def read_snapshot(self) -> _MemorySnapshot:
        return _MemorySnapshot(profile=self.read_profile(), summary=self.read_summary())

    def build_memory_context(self, max_chars: int = 4000) -> str:
        parts: list[str] = []
        profile = self.read_profile()
        if profile:
            parts.append(f"### User Profile\n{profile}")
        summary = self.read_summary()
        if summary:
            parts.append(f"### Learning Context\n{summary}")
        combined = "\n\n".join(parts)
        if len(combined) > max_chars:
            combined = combined[:max_chars].rstrip() + "\n...[truncated]"
        if not combined:
            return ""
        return (
            "## Background Memory\n"
            "Use this memory sparingly only when directly relevant.\n\n"
            f"{combined}"
        )

    def set_active_turn(self, turn_index: int) -> None:
        self._active_turn_index = turn_index

    async def refresh_from_turn(
        self,
        *,
        user_message: str,
        assistant_message: str,
        session_id: str = "",
        capability: str = "",
        language: str = "en",
        timestamp: str = "",
    ) -> _MemorySnapshot:
        if self._active_turn_index <= 0:
            return self.read_snapshot()
        turn = self._fixture_turns[self._active_turn_index - 1]
        if turn.fixture_profile is not None:
            self.write_file("profile", turn.fixture_profile)
        if turn.fixture_summary is not None:
            self.write_file("summary", turn.fixture_summary)
        return self.read_snapshot()


class _FixtureNotebookAnalyzer:
    """Notebook analyzer that returns deterministic fixture outputs."""

    def __init__(self, case: NotebookCase, alias_to_record_id: dict[str, str]) -> None:
        self.case = case
        self.alias_to_record_id = alias_to_record_id

    async def analyze(
        self,
        *,
        user_question: str,
        records: list[dict[str, Any]],
        emit=None,
    ) -> str:
        selected_ids = [
            self.alias_to_record_id[alias]
            for alias in self.case.fixture_selected_record_aliases
            if alias in self.alias_to_record_id
        ]
        if emit is not None:
            await emit(
                StreamEvent(
                    type=StreamEventType.RESULT,
                    source="notebook_analysis",
                    metadata={
                        "observation": self.case.fixture_observation,
                        "selected_record_ids": selected_ids,
                    },
                )
            )
        return self.case.fixture_observation


def get_builtin_suite_path(name: str = "demo") -> Path:
    """Return a built-in suite path by name."""
    normalized = str(name or "demo").strip().lower()
    mapping = {
        "demo": "context_continuity_demo.yaml",
        "interview": "context_continuity_interview.yaml",
        "professional": "context_continuity_interview.yaml",
    }
    filename = mapping.get(normalized, normalized)
    suite_path = Path(__file__).with_name("suites") / filename
    if suite_path.suffix.lower() not in {".yaml", ".yml", ".json"}:
        suite_path = suite_path.with_suffix(".yaml")
    return suite_path


def load_eval_suite(path: str | Path) -> ContinuityEvalSuite:
    """Load a YAML or JSON continuity suite from disk."""
    suite_path = Path(path)
    raw = suite_path.read_text(encoding="utf-8")
    if suite_path.suffix.lower() == ".json":
        payload = json.loads(raw)
    else:
        payload = yaml.safe_load(raw)
    data = payload or {}
    if hasattr(ContinuityEvalSuite, "model_validate"):
        return ContinuityEvalSuite.model_validate(data)
    return ContinuityEvalSuite.parse_obj(data)


def _normalize_text(value: str) -> str:
    return " ".join(str(value or "").lower().split())


def _clip(value: str, limit: int = 240) -> str:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "..."


def _make_temp_dir(prefix: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=prefix))


def _safe_cleanup(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _estimate_tokens(text: str) -> int:
    return max(1, len(str(text or "").strip()) // 4) if str(text or "").strip() else 0


def _build_fixture_context_text(
    messages: list[dict[str, Any]],
    checkpoint: SummaryCheckpoint,
) -> tuple[str, str, int, int]:
    summary = str(checkpoint.fixture_summary or "").strip()
    history_budget = checkpoint.history_budget or 256
    recent_budget = checkpoint.recent_budget or max(32, history_budget // 2)
    selected: list[dict[str, Any]] = []
    total = 0
    for item in reversed(messages):
        content = str(item.get("content", "") or "").strip()
        tokens = _estimate_tokens(content)
        if selected and total + tokens > recent_budget:
            break
        selected.insert(0, item)
        total += tokens

    lines: list[str] = []
    if summary:
        lines.append(f"Conversation summary:\n{summary}")
    for item in selected:
        role = str(item.get("role", "user"))
        content = str(item.get("content", "") or "").strip()
        if not content:
            continue
        if role == "assistant":
            lines.append(f"Assistant: {content}")
        elif role == "system":
            lines.append(f"Conversation summary:\n{content}")
        else:
            lines.append(f"User: {content}")
    context_text = "\n\n".join(lines)
    return context_text, summary, _estimate_tokens(context_text), history_budget


def _score_text_expectation(text: str, expected: TextExpectation) -> tuple[float, bool, list[str], list[str], list[str]]:
    normalized = _normalize_text(text)
    matched: list[str] = []
    missing: list[str] = []
    unexpected: list[str] = []

    for phrase in expected.contains_all:
        if _normalize_text(phrase) in normalized:
            matched.append(phrase)
        else:
            missing.append(phrase)

    if expected.contains_any:
        any_match = next(
            (phrase for phrase in expected.contains_any if _normalize_text(phrase) in normalized),
            None,
        )
        if any_match:
            matched.append(f"ANY:{any_match}")
        else:
            missing.append("ANY(" + " | ".join(expected.contains_any) + ")")

    exclude_hits = 0
    for phrase in expected.excludes:
        if _normalize_text(phrase) in normalized:
            unexpected.append(phrase)
        else:
            exclude_hits += 1

    total = len(expected.contains_all) + (1 if expected.contains_any else 0) + len(expected.excludes)
    if total == 0:
        return 1.0, True, matched, missing, unexpected

    earned = len(expected.contains_all) - len(missing)
    if expected.contains_any and any(item.startswith("ANY:") for item in matched):
        earned += 1
    earned += exclude_hits

    score = max(0.0, min(1.0, earned / total))
    passed = not missing and not unexpected
    return score, passed, matched, missing, unexpected


def _combine_scores(text_score: float, selection_score: float | None) -> float:
    if selection_score is None:
        return text_score
    return (text_score + selection_score) / 2


def _compute_selection_score(
    selected_aliases: list[str],
    expected_aliases: list[str],
) -> tuple[float | None, dict[str, Any]]:
    if not expected_aliases:
        return None, {
            "selected_record_aliases": selected_aliases,
            "expected_record_aliases": expected_aliases,
        }

    selected = [alias for alias in selected_aliases if alias]
    expected = [alias for alias in expected_aliases if alias]
    selected_set = set(selected)
    expected_set = set(expected)
    true_positive = len(selected_set & expected_set)
    precision = true_positive / len(selected_set) if selected_set else 0.0
    recall = true_positive / len(expected_set) if expected_set else 0.0
    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return f1, {
        "selected_record_aliases": selected,
        "expected_record_aliases": expected,
        "selection_precision": precision,
        "selection_recall": recall,
        "selection_f1": f1,
    }


def _build_layer_report(layer: str, checkpoints: list[CheckReport]) -> LayerReport:
    total = len(checkpoints)
    passed = sum(1 for check in checkpoints if check.passed)
    accuracy = passed / total if total else 1.0
    average_score = sum(check.score for check in checkpoints) / total if total else 1.0

    continuity_turns: dict[str, int] = {}
    ordered = sorted(
        [check for check in checkpoints if check.turn_index > 0],
        key=lambda item: item.turn_index,
    )
    for label, threshold in DEFAULT_THRESHOLDS.items():
        effective_turn = 0
        for check in ordered:
            if check.score + 1e-9 < threshold:
                break
            effective_turn = check.turn_index
        continuity_turns[label] = effective_turn

    return LayerReport(
        layer=layer,
        total=total,
        passed=passed,
        accuracy=accuracy,
        average_score=average_score,
        continuity_turns=continuity_turns,
        checkpoints=checkpoints,
    )


def format_suite_report(report: SuiteReport) -> str:
    """Format a suite report for terminal output."""
    lines = [
        f"Suite: {report.title} ({report.suite_id})",
        f"Mode: {report.mode}",
        f"Overall accuracy: {report.overall_accuracy:.1%}",
        f"Overall average score: {report.overall_average_score:.2f}",
    ]
    for layer in report.layers:
        lines.append("")
        lines.append(f"[{layer.layer}] accuracy={layer.accuracy:.1%} avg={layer.average_score:.2f}")
        if layer.continuity_turns:
            continuity = ", ".join(
                f"{label}={turn}"
                for label, turn in layer.continuity_turns.items()
            )
            lines.append(f"Continuity: {continuity}")
        for checkpoint in layer.checkpoints:
            status = "PASS" if checkpoint.passed else "FAIL"
            lines.append(
                f"- {status} {checkpoint.case_id}/{checkpoint.checkpoint_id} "
                f"(turn={checkpoint.turn_index}, score={checkpoint.score:.2f})"
            )
            if checkpoint.missing:
                lines.append(f"  missing: {', '.join(checkpoint.missing)}")
            if checkpoint.unexpected:
                lines.append(f"  unexpected: {', '.join(checkpoint.unexpected)}")
    return "\n".join(lines)


class ContextContinuityEvaluator:
    """Evaluate summary, memory, and notebook continuity inside the repo."""

    async def evaluate_suite(
        self,
        suite: ContinuityEvalSuite,
        *,
        mode: EvalMode = EvalMode.FIXTURE,
    ) -> SuiteReport:
        layers = [
            await self._evaluate_summary_layer(suite.summary_cases, mode=mode),
            await self._evaluate_memory_layer(suite.memory_cases, mode=mode),
            await self._evaluate_notebook_layer(suite.notebook_cases, mode=mode),
        ]
        all_checks = [check for layer in layers for check in layer.checkpoints]
        overall_accuracy = (
            sum(1 for check in all_checks if check.passed) / len(all_checks)
            if all_checks
            else 1.0
        )
        overall_average_score = (
            sum(check.score for check in all_checks) / len(all_checks)
            if all_checks
            else 1.0
        )
        return SuiteReport(
            suite_id=suite.id,
            title=suite.title,
            mode=mode.value,
            overall_accuracy=overall_accuracy,
            overall_average_score=overall_average_score,
            layers=layers,
        )

    async def _evaluate_summary_layer(
        self,
        cases: list[SummaryCase],
        *,
        mode: EvalMode,
    ) -> LayerReport:
        checkpoints: list[CheckReport] = []
        for case in cases:
            case_checks = await self._evaluate_summary_case(case, mode=mode)
            checkpoints.extend(case_checks)
        return _build_layer_report("conversation_summary", checkpoints)

    async def _evaluate_summary_case(
        self,
        case: SummaryCase,
        *,
        mode: EvalMode,
    ) -> list[CheckReport]:
        outcomes: list[CheckReport] = []
        checkpoints_by_turn: dict[int, list[SummaryCheckpoint]] = {}
        for checkpoint in case.checkpoints:
            checkpoints_by_turn.setdefault(checkpoint.after_turn, []).append(checkpoint)

        temp_dir = _make_temp_dir("tutorclaw-eval-summary-")
        try:
            store = SQLiteSessionStore(temp_dir / "chat_history.db")
            session = await store.create_session(title=case.id, session_id=f"summary_{case.id}")

            for turn_index, turn in enumerate(case.turns, start=1):
                await store.add_message(session["id"], "user", turn.user, capability="chat")
                await store.add_message(session["id"], "assistant", turn.assistant, capability="chat")

                for checkpoint in checkpoints_by_turn.get(turn_index, []):
                    if mode == EvalMode.FIXTURE:
                        messages = await store.get_messages_for_context(session["id"])
                        context_text, conversation_summary, token_count, budget = (
                            _build_fixture_context_text(messages, checkpoint)
                        )
                        actual_text = (
                            context_text
                            if checkpoint.target == SummaryTarget.CONTEXT_TEXT
                            else conversation_summary
                        )
                    else:
                        from tutorclaw.services.session.context_builder import ContextBuilder

                        builder = ContextBuilder(store)
                        self._configure_summary_builder(builder, checkpoint)
                        result = await builder.build(
                            session_id=session["id"],
                            llm_config=object(),
                            language=case.language,
                        )
                        context_text = result.context_text
                        conversation_summary = result.conversation_summary
                        token_count = result.token_count
                        budget = result.budget
                        actual_text = (
                            context_text
                            if checkpoint.target == SummaryTarget.CONTEXT_TEXT
                            else conversation_summary
                        )
                    score, passed, matched, missing, unexpected = _score_text_expectation(
                        actual_text,
                        checkpoint.expected,
                    )
                    outcomes.append(
                        CheckReport(
                            layer="conversation_summary",
                            case_id=case.id,
                            checkpoint_id=checkpoint.id,
                            turn_index=turn_index,
                            score=score,
                            passed=passed,
                            matched=matched,
                            missing=missing,
                            unexpected=unexpected,
                            details={
                                "target": checkpoint.target.value,
                                "conversation_summary": conversation_summary,
                                "context_excerpt": _clip(actual_text),
                                "token_count": token_count,
                                "budget": budget,
                            },
                        )
                    )
        finally:
            _safe_cleanup(temp_dir)
        return outcomes

    @staticmethod
    def _configure_summary_builder(builder: Any, checkpoint: SummaryCheckpoint) -> None:
        if checkpoint.history_budget is None:
            return

        history_budget = max(32, int(checkpoint.history_budget))
        summary_budget = checkpoint.summary_budget
        if summary_budget is None:
            summary_budget = max(32, int(history_budget * 0.4))
        recent_budget = checkpoint.recent_budget
        if recent_budget is None:
            recent_budget = max(32, history_budget - summary_budget)

        setattr(builder, "_history_budget", lambda _cfg, value=history_budget: value)
        setattr(builder, "_summary_budget", lambda _budget, value=summary_budget: value)
        setattr(builder, "_recent_budget", lambda _budget, value=recent_budget: value)

    async def _evaluate_memory_layer(
        self,
        cases: list[MemoryCase],
        *,
        mode: EvalMode,
    ) -> LayerReport:
        checkpoints: list[CheckReport] = []
        for case in cases:
            case_checks = await self._evaluate_memory_case(case, mode=mode)
            checkpoints.extend(case_checks)
        return _build_layer_report("global_profile_memory", checkpoints)

    async def _evaluate_memory_case(
        self,
        case: MemoryCase,
        *,
        mode: EvalMode,
    ) -> list[CheckReport]:
        outcomes: list[CheckReport] = []
        checkpoints_by_turn: dict[int, list[MemoryCheckpoint]] = {}
        for checkpoint in case.checkpoints:
            checkpoints_by_turn.setdefault(checkpoint.after_turn, []).append(checkpoint)

        temp_root = _make_temp_dir("tutorclaw-eval-memory-")
        try:
            store = SQLiteSessionStore(temp_root / "chat_history.db")
            path_service = type(
                "EvalPathService",
                (),
                {"get_memory_dir": lambda self: temp_root / "memory"},
            )()
            if mode == EvalMode.FIXTURE:
                service: Any = _FixtureMemoryService(
                    fixture_turns=case.turns,
                    path_service=path_service,
                    store=store,
                )
            else:
                from tutorclaw.services.memory.service import MemoryService

                service = MemoryService(path_service=path_service, store=store)

            for turn_index, turn in enumerate(case.turns, start=1):
                if isinstance(service, _FixtureMemoryService):
                    service.set_active_turn(turn_index)
                await service.refresh_from_turn(
                    user_message=turn.user,
                    assistant_message=turn.assistant,
                    session_id=f"memory_{case.id}",
                    capability="chat",
                    language=case.language,
                )

                for checkpoint in checkpoints_by_turn.get(turn_index, []):
                    if checkpoint.target == MemoryTarget.PROFILE:
                        actual_text = service.read_profile()
                    elif checkpoint.target == MemoryTarget.SUMMARY:
                        actual_text = service.read_summary()
                    else:
                        actual_text = service.build_memory_context()

                    score, passed, matched, missing, unexpected = _score_text_expectation(
                        actual_text,
                        checkpoint.expected,
                    )
                    snapshot = service.read_snapshot()
                    outcomes.append(
                        CheckReport(
                            layer="global_profile_memory",
                            case_id=case.id,
                            checkpoint_id=checkpoint.id,
                            turn_index=turn_index,
                            score=score,
                            passed=passed,
                            matched=matched,
                            missing=missing,
                            unexpected=unexpected,
                            details={
                                "target": checkpoint.target.value,
                                "profile_excerpt": _clip(snapshot.profile),
                                "summary_excerpt": _clip(snapshot.summary),
                                "context_excerpt": _clip(actual_text),
                            },
                        )
                    )
        finally:
            _safe_cleanup(temp_root)
        return outcomes

    async def _evaluate_notebook_layer(
        self,
        cases: list[NotebookCase],
        *,
        mode: EvalMode,
    ) -> LayerReport:
        checkpoints: list[CheckReport] = []
        for case in cases:
            case_checks = await self._evaluate_notebook_case(case, mode=mode)
            checkpoints.extend(case_checks)
        return _build_layer_report("notebook_history_analysis", checkpoints)

    async def _evaluate_notebook_case(
        self,
        case: NotebookCase,
        *,
        mode: EvalMode,
    ) -> list[CheckReport]:
        temp_dir = _make_temp_dir("tutorclaw-eval-notebook-")
        try:
            manager = NotebookManager(base_dir=str(temp_dir))
            notebook_alias_to_id: dict[str, str] = {}
            record_alias_to_id: dict[str, str] = {}
            record_id_to_alias: dict[str, str] = {}

            for notebook_seed in case.notebooks:
                notebook = manager.create_notebook(
                    notebook_seed.name,
                    description=notebook_seed.description,
                    color=notebook_seed.color,
                    icon=notebook_seed.icon,
                )
                notebook_alias_to_id[notebook_seed.alias] = notebook["id"]

                for record_seed in notebook_seed.records:
                    result = manager.add_record(
                        notebook_ids=[notebook["id"]],
                        record_type=record_seed.type,
                        title=record_seed.title,
                        user_query=record_seed.user_query,
                        output=record_seed.output,
                        summary=record_seed.summary,
                        metadata={
                            **record_seed.metadata,
                            "eval_alias": record_seed.alias,
                            "eval_notebook_alias": notebook_seed.alias,
                        },
                        kb_name=record_seed.kb_name,
                    )
                    record_id = str(result["record"]["id"])
                    record_alias_to_id[record_seed.alias] = record_id
                    record_id_to_alias[record_id] = record_seed.alias

            notebook_references: list[dict[str, Any]] = []
            for ref in case.references:
                notebook_id = notebook_alias_to_id.get(ref.notebook_alias)
                if not notebook_id:
                    continue
                record_ids = [
                    record_alias_to_id[alias]
                    for alias in ref.record_aliases
                    if alias in record_alias_to_id
                ]
                notebook_references.append(
                    {
                        "notebook_id": notebook_id,
                        "record_ids": record_ids,
                    }
                )

            records = manager.get_records_by_references(notebook_references)
            events: list[StreamEvent] = []

            async def _emit(event: StreamEvent) -> None:
                events.append(event)

            if mode == EvalMode.FIXTURE:
                analyzer = _FixtureNotebookAnalyzer(case, record_alias_to_id)
            else:
                from tutorclaw.agents.notebook import NotebookAnalysisAgent

                analyzer = NotebookAnalysisAgent(language=case.language)

            observation = await analyzer.analyze(
                user_question=case.user_question,
                records=records,
                emit=_emit,
            )
            selected_ids: list[str] = []
            for event in events:
                if event.type != StreamEventType.RESULT:
                    continue
                metadata = event.metadata or {}
                selected_ids = [str(item) for item in metadata.get("selected_record_ids", [])]
            selected_aliases = [
                record_id_to_alias[record_id]
                for record_id in selected_ids
                if record_id in record_id_to_alias
            ]

            text_score, text_passed, matched, missing, unexpected = _score_text_expectation(
                observation,
                case.expected,
            )
            selection_score, selection_details = _compute_selection_score(
                selected_aliases,
                case.expected_record_aliases,
            )
            score = _combine_scores(text_score, selection_score)
            passed = text_passed and (
                selection_score is None or abs(selection_score - 1.0) < 1e-9
            )
            return [
                CheckReport(
                    layer="notebook_history_analysis",
                    case_id=case.id,
                    checkpoint_id="notebook_observation",
                    turn_index=1,
                    score=score,
                    passed=passed,
                    matched=matched,
                    missing=missing,
                    unexpected=unexpected,
                    details={
                        "observation_excerpt": _clip(observation),
                        **selection_details,
                    },
                )
            ]
        finally:
            _safe_cleanup(temp_dir)


async def evaluate_suite_path(
    path: str | Path,
    *,
    mode: EvalMode = EvalMode.FIXTURE,
) -> SuiteReport:
    """Load and evaluate a continuity suite from disk."""
    suite = load_eval_suite(path)
    evaluator = ContextContinuityEvaluator()
    return await evaluator.evaluate_suite(suite, mode=mode)


__all__ = [
    "ContinuityEvalSuite",
    "ContextContinuityEvaluator",
    "EvalMode",
    "LayerReport",
    "SuiteReport",
    "evaluate_suite_path",
    "format_suite_report",
    "get_builtin_suite_path",
    "load_eval_suite",
]
