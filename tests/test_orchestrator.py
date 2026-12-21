"""End-to-end tests for presets, parallel orchestration, and 1-template-to-N-ideas swapping."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from kids_video_orchestrator.config import OrchestratorConfig, PresetName, get_preset_models
from kids_video_orchestrator.orchestrator import KidsVideoOrchestrator
from kids_video_orchestrator.schemas import IdeaBrief, SafetyStatus


def test_all_three_presets_assign_expected_video_models() -> None:
    assert "google/veo-3.1" in get_preset_models(PresetName.QUALITY).video_generator
    assert "bytedance/seedance-2.5" in get_preset_models(PresetName.SHORTS).video_generator
    assert "runway/gen-4.5-v2v" in get_preset_models(PresetName.SHORTS).video_generator
    assert "wan/3.0" in get_preset_models(PresetName.SCALE).video_generator


def test_shorts_preset_uses_v2v_template_swap_for_world_reveal(tmp_path: Path) -> None:
    config = OrchestratorConfig(mode="mock", preset=PresetName.SHORTS, output_dir=tmp_path)
    orchestrator = KidsVideoOrchestrator(config=config)
    idea = IdeaBrief(
        idea_id="space_planets",
        topic="Zooming Past the Sleepy Planets",
        learning_goal="Naming planet colors and shapes",
        world_theme="Sparkly pastel star clouds",
    )

    result = asyncio.run(
        orchestrator.run_single("https://example.com/templates/singalong.mp4", idea)
    )

    modes = {c.scene_id: c.generation_mode for c in result.video_clips}
    # Beat 2 is "world_reveal" -> routed to V2V template swap (Runway Gen-4.5)
    assert modes[2] == "v2v_template_swap"
    assert Path(result.manifest_path).is_file()
    assert Path(result.assembled.captions_srt_uri).is_file()


def test_template_swap_batch_reuses_single_blueprint_across_multiple_ideas(tmp_path: Path) -> None:
    batch_data = json.loads(Path("examples/ideas_batch.json").read_text(encoding="utf-8"))
    ideas = [
        IdeaBrief(
            idea_id=item["idea_id"],
            topic=item["topic"],
            learning_goal=item["learning_goal"],
            world_theme=item["world_theme"],
            mascot_name=batch_data["mascot_name"],
            age_band=batch_data["age_band"],
        )
        for item in batch_data["ideas"]
    ]

    config = OrchestratorConfig(mode="mock", preset=PresetName.QUALITY, output_dir=tmp_path)
    orchestrator = KidsVideoOrchestrator(config=config)

    results = asyncio.run(
        orchestrator.run_template_swap_batch(
            reference_video_uri=batch_data["reference_video_uri"],
            ideas=ideas,
        )
    )

    assert len(results) == 4
    template_ids = {r.blueprint.template_id for r in results}
    assert len(template_ids) == 1  # All 4 episodes share the exact same extracted blueprint

    episode_ids = {r.episode_id for r in results}
    assert len(episode_ids) == 4   # Each idea produced its own unique episode

    for res in results:
        assert res.gate3_audit.verdict.status == SafetyStatus.PASS
        assert res.gate3_audit.coppa_made_for_kids is True
        assert Path(res.manifest_path).is_file()
