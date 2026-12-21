"""Tests verifying the 3-Gate Child-Safety Shield and automatic retry/rewrite loops."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from kids_video_orchestrator.config import OrchestratorConfig, PresetName
from kids_video_orchestrator.orchestrator import KidsVideoOrchestrator, SafetyGateError
from kids_video_orchestrator.providers.mock import MockFaultConfig, build_mock_providers
from kids_video_orchestrator.safety.policy import check_child_safe_text
from kids_video_orchestrator.schemas import IdeaBrief, SafetyStatus


def _sample_idea() -> IdeaBrief:
    return IdeaBrief(
        idea_id="friendly_dinos",
        topic="Friendly Dinosaurs Count to 5",
        learning_goal="Counting from 1 to 5",
        world_theme="Sunny pastel dino valley",
    )


def test_deterministic_policy_blocks_inappropriate_language_and_scary_terms() -> None:
    violations = check_child_safe_text(
        "That stupid scary monster will fight you!",
        gate="SafetyGate1",
        location="scene_1.narration",
    )
    categories = {v.category for v in violations}
    assert "inappropriate_language" in categories
    assert "violence_or_scary_theme" in categories


def test_deterministic_policy_passes_warm_kids_text() -> None:
    violations = check_child_safe_text(
        "Whoa! Look at the sparkly baby dinosaur smiling in the sunny meadow!",
        gate="SafetyGate1",
        location="scene_1.narration",
        max_words_per_sentence=14,
    )
    assert violations == []


def test_gate1_blocks_unsafe_script_and_triggers_auto_rewrite(tmp_path: Path) -> None:
    config = OrchestratorConfig(mode="mock", preset=PresetName.QUALITY, output_dir=tmp_path)
    providers = build_mock_providers(
        output_dir=tmp_path,
        faults=MockFaultConfig(inject_unsafe_script_on_first_try=True),
    )
    orchestrator = KidsVideoOrchestrator(config=config, providers=providers)

    result = asyncio.run(
        orchestrator.run_single("https://example.com/template.mp4", _sample_idea())
    )

    assert len(result.gate1_history) == 2
    assert result.gate1_history[0].status == SafetyStatus.FAIL
    assert result.gate1_history[1].status == SafetyStatus.PASS
    assert result.script.rewrite_iteration == 1
    assert result.gate3_audit.verdict.status == SafetyStatus.PASS


def test_gate1_raises_when_rewrite_budget_exhausted(tmp_path: Path) -> None:
    config = OrchestratorConfig(
        mode="mock",
        preset=PresetName.QUALITY,
        output_dir=tmp_path,
        max_script_rewrites=1,
    )
    providers = build_mock_providers(
        output_dir=tmp_path,
        faults=MockFaultConfig(inject_unsafe_script_on_first_try=True),
    )
    orchestrator = KidsVideoOrchestrator(config=config, providers=providers)

    with pytest.raises(SafetyGateError, match="Safety Gate 1 blocked"):
        asyncio.run(orchestrator.run_single("https://example.com/template.mp4", _sample_idea()))


def test_gate2_selectively_regenerates_only_failed_clip_and_audio(tmp_path: Path) -> None:
    config = OrchestratorConfig(mode="mock", preset=PresetName.SHORTS, output_dir=tmp_path)
    providers = build_mock_providers(
        output_dir=tmp_path,
        faults=MockFaultConfig(
            fail_scene_ids_on_first_render={2},
            inject_slurred_audio_on_first_try=True,
        ),
    )
    orchestrator = KidsVideoOrchestrator(config=config, providers=providers)

    result = asyncio.run(
        orchestrator.run_single("https://example.com/template.mp4", _sample_idea())
    )

    assert len(result.gate2_history) == 2
    assert result.gate2_history[0].verdict.status == SafetyStatus.FAIL
    assert result.gate2_history[0].failed_scene_ids == [2]
    assert result.gate2_history[0].audio_failed is True
    assert result.gate2_history[1].verdict.status == SafetyStatus.PASS

    # Only scene 2 was regenerated; scenes 1, 3, 4, 5 kept their initial passing renders.
    regen_counts = {c.scene_id: c.regeneration_count for c in result.video_clips}
    assert regen_counts[2] == 1
    assert regen_counts[1] == 0
    assert regen_counts[3] == 0
    assert result.audio.regeneration_count == 1


def test_gate3_holds_for_human_review_when_enabled(tmp_path: Path) -> None:
    config = OrchestratorConfig(
        mode="mock",
        preset=PresetName.QUALITY,
        output_dir=tmp_path,
        require_human_approval=True,
    )
    orchestrator = KidsVideoOrchestrator(config=config)

    result = asyncio.run(
        orchestrator.run_single("https://example.com/template.mp4", _sample_idea())
    )

    assert result.gate3_audit.verdict.status == SafetyStatus.NEEDS_HUMAN_REVIEW
    assert result.gate3_audit.human_approved is False
    assert result.gate3_audit.coppa_made_for_kids is True
