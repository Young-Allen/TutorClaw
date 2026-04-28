from __future__ import annotations

import asyncio

import pytest

from tutorclaw.evals import EvalMode, evaluate_suite_path, get_builtin_suite_path


def test_fixture_context_continuity_suite_reports_expected_metrics() -> None:
    report = asyncio.run(evaluate_suite_path(get_builtin_suite_path(), mode=EvalMode.FIXTURE))
    layers = {layer.layer: layer for layer in report.layers}

    assert report.overall_accuracy == pytest.approx(1.0)
    assert report.overall_average_score == pytest.approx(1.0)

    summary_layer = layers["conversation_summary"]
    assert summary_layer.accuracy == pytest.approx(1.0)
    assert summary_layer.continuity_turns["H@85"] == 6

    memory_layer = layers["global_profile_memory"]
    assert memory_layer.accuracy == pytest.approx(1.0)
    assert memory_layer.continuity_turns["H@90"] == 3

    notebook_layer = layers["notebook_history_analysis"]
    assert notebook_layer.accuracy == pytest.approx(1.0)
    assert notebook_layer.checkpoints[0].details["selection_f1"] == pytest.approx(1.0)


def test_fixture_interview_suite_reports_full_pass() -> None:
    report = asyncio.run(
        evaluate_suite_path(get_builtin_suite_path("interview"), mode=EvalMode.FIXTURE)
    )
    layers = {layer.layer: layer for layer in report.layers}

    assert report.overall_accuracy == pytest.approx(1.0)
    assert report.overall_average_score == pytest.approx(1.0)

    assert layers["conversation_summary"].continuity_turns["H@85"] == 5
    assert layers["global_profile_memory"].continuity_turns["H@90"] == 4
    assert layers["notebook_history_analysis"].accuracy == pytest.approx(1.0)
