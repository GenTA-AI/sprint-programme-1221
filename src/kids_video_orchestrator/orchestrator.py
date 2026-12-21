"""Main async orchestration state machine implementing the 6-agent, 3-gate flowchart."""

from __future__ import annotations

import asyncio
from pathlib import Path

from .agents import (
    AudioDesignerAgent,
    FormatAnalyzerAgent,
    IdeaSwapperAgent,
    VideoAnimatorAgent,
    VideoAssemblerAgent,
    VisualDirectorAgent,
)
from .config import OrchestratorConfig
from .providers import ProviderBundle, build_live_providers, build_mock_providers
from .safety import SafetyGate1, SafetyGate2, SafetyGate3
from .schemas import (
    AudioTrackBundle,
    FormatBlueprint,
    Gate2Report,
    IdeaBrief,
    PipelineRunResult,
    SafetyStatus,
    SafetyVerdict,
    VideoClipAsset,
)


class SafetyGateError(RuntimeError):
    """Raised when a blocking child-safety gate fails after exhausting retries."""


class KidsVideoOrchestrator:
    """Coordinates the end-to-end child-safe video creation and template-swap graph."""

    def __init__(
        self,
        config: OrchestratorConfig | None = None,
        providers: ProviderBundle | None = None,
    ) -> None:
        self.config = config or OrchestratorConfig.from_env()
        self.config.output_dir.mkdir(parents=True, exist_ok=True)

        if providers is not None:
            self.providers = providers
        elif self.config.mode == "live":
            self.providers = build_live_providers(self.config.output_dir)
        else:
            self.providers = build_mock_providers(self.config.output_dir)

        # Initialize the 6 agents
        self.format_analyzer = FormatAnalyzerAgent(self.providers.format_analyzer, self.config)
        self.idea_swapper = IdeaSwapperAgent(self.providers.script_writer, self.config)
        self.visual_director = VisualDirectorAgent(self.providers.visual_generator, self.config)
        self.audio_designer = AudioDesignerAgent(self.providers.audio_generator, self.config)
        self.video_animator = VideoAnimatorAgent(self.providers.video_generator, self.config)
        self.video_assembler = VideoAssemblerAgent(self.providers.video_assembler, self.config)

        # Initialize the 3 blocking child-safety gates
        self.gate1 = SafetyGate1(self.providers.text_moderator, self.config)
        self.gate2 = SafetyGate2(self.providers.multimodal_safety, self.config)
        self.gate3 = SafetyGate3(self.providers.multimodal_safety, self.config)

    async def analyze_reference_video(self, reference_video_uri: str) -> FormatBlueprint:
        """Agent 1: Deconstruct a winning kids' video into a reusable FormatBlueprint."""
        return await self.format_analyzer.run(reference_video_uri)

    async def produce_episode(
        self,
        blueprint: FormatBlueprint,
        idea: IdeaBrief,
    ) -> PipelineRunResult:
        """Run the full 6-agent, 3-gate orchestration for a single idea on a blueprint."""
        # --- PHASE 1: Agent 2 (Idea Swapper) <-> Safety Gate 1 (Text & Child Language) ---
        gate1_history: list[SafetyVerdict] = []
        rewrite_feedback: list[str] | None = None
        approved_script = None

        for attempt in range(self.config.max_script_rewrites):
            candidate = await self.idea_swapper.run(
                blueprint=blueprint,
                idea=idea,
                rewrite_feedback=rewrite_feedback,
                rewrite_iteration=attempt,
            )
            verdict = await self.gate1.evaluate(candidate)
            gate1_history.append(verdict)
            if verdict.passed:
                approved_script = candidate
                break
            rewrite_feedback = [
                f"[{v.location}] {v.detail} -> {v.suggested_fix}" for v in verdict.violations
            ]

        if approved_script is None:
            raise SafetyGateError(
                f"Safety Gate 1 blocked episode '{idea.idea_id}' after "
                f"{self.config.max_script_rewrites} rewrite attempts. "
                f"Violations: {rewrite_feedback}"
            )

        # --- PHASE 2: Parallel Media Generation (Visuals + Video || Audio + Music + SFX) ---
        async def _run_visual_track():
            visuals = await self.visual_director.run(blueprint, approved_script)
            clips = await self.video_animator.render_all(approved_script, visuals.keyframes)
            return visuals, clips

        (visuals, clips), audio = await asyncio.gather(
            _run_visual_track(),
            self.audio_designer.run(blueprint, approved_script),
        )

        # --- SAFETY GATE 2: Visual, Continuity & Audio Back-Check with Selective Retries ---
        gate2_history: list[Gate2Report] = []
        scenes_by_id = {s.scene_id: s for s in approved_script.scenes}
        keyframes_by_id = {kf.scene_id: kf for kf in visuals.keyframes}
        clips_by_id: dict[int, VideoClipAsset] = {c.scene_id: c for c in clips}
        current_audio: AudioTrackBundle = audio

        max_gate2_loops = max(
            self.config.max_shot_regenerations, self.config.max_audio_regenerations
        )
        gate2_passed = False

        for _ in range(max_gate2_loops + 1):
            ordered_clips = [clips_by_id[sid] for sid in sorted(clips_by_id)]
            report = await self.gate2.evaluate(
                clips=ordered_clips,
                audio=current_audio,
                character_bible=visuals.character_bible,
            )
            gate2_history.append(report)
            if report.verdict.passed:
                gate2_passed = True
                break

            regen_tasks = []

            # Selectively regenerate ONLY failed video clips
            for scene_id in report.failed_scene_ids:
                prev_clip = clips_by_id[scene_id]
                if prev_clip.regeneration_count >= self.config.max_shot_regenerations:
                    raise SafetyGateError(
                        f"Safety Gate 2 blocked scene {scene_id} after "
                        f"{self.config.max_shot_regenerations} clip regenerations."
                    )
                regen_tasks.append(
                    self._regenerate_clip(
                        scene=scenes_by_id[scene_id],
                        keyframe=keyframes_by_id[scene_id],
                        next_count=prev_clip.regeneration_count + 1,
                        clips_by_id=clips_by_id,
                    )
                )

            # Regenerate audio if back-transcription caught any unsafe/slurred word
            if report.audio_failed:
                if current_audio.regeneration_count >= self.config.max_audio_regenerations:
                    raise SafetyGateError(
                        f"Safety Gate 2 blocked audio after "
                        f"{self.config.max_audio_regenerations} regenerations."
                    )
                current_audio = await self.audio_designer.run(
                    blueprint=blueprint,
                    script=approved_script,
                    regeneration_count=current_audio.regeneration_count + 1,
                )

            if regen_tasks:
                await asyncio.gather(*regen_tasks)

        if not gate2_passed:
            raise SafetyGateError(
                f"Safety Gate 2 failed for episode '{approved_script.episode_id}'."
            )

        final_clips = [clips_by_id[sid] for sid in sorted(clips_by_id)]

        # --- PHASE 3: Agent 6 (Assembly & Captions) -> Safety Gate 3 (Final Audit) ---
        assembled = await self.video_assembler.run(
            script=approved_script,
            clips=final_clips,
            audio=current_audio,
        )
        gate3_audit = await self.gate3.evaluate(assembled)
        if gate3_audit.verdict.status == SafetyStatus.FAIL:
            raise SafetyGateError(
                f"Safety Gate 3 quarantined episode '{approved_script.episode_id}': "
                f"{[v.detail for v in gate3_audit.verdict.violations]}"
            )

        manifest_path = self._write_manifest(
            episode_id=approved_script.episode_id,
            blueprint=blueprint,
            script=approved_script,
            gate1_history=gate1_history,
            visuals=visuals,
            video_clips=final_clips,
            audio=current_audio,
            gate2_history=gate2_history,
            assembled=assembled,
            gate3_audit=gate3_audit,
        )

        return PipelineRunResult(
            episode_id=approved_script.episode_id,
            preset=self.config.preset.value,
            blueprint=blueprint,
            script=approved_script,
            gate1_history=gate1_history,
            visuals=visuals,
            video_clips=final_clips,
            audio=current_audio,
            gate2_history=gate2_history,
            assembled=assembled,
            gate3_audit=gate3_audit,
            manifest_path=str(manifest_path),
        )

    async def run_single(
        self, reference_video_uri: str, idea: IdeaBrief
    ) -> PipelineRunResult:
        """Convenience wrapper: analyze reference video and produce one episode."""
        blueprint = await self.analyze_reference_video(reference_video_uri)
        return await self.produce_episode(blueprint=blueprint, idea=idea)

    async def run_template_swap_batch(
        self, reference_video_uri: str, ideas: list[IdeaBrief]
    ) -> list[PipelineRunResult]:
        """Clone one winning format blueprint and generate N distinct kid-safe videos in parallel."""
        blueprint = await self.analyze_reference_video(reference_video_uri)
        tasks = [self.produce_episode(blueprint=blueprint, idea=idea) for idea in ideas]
        return list(await asyncio.gather(*tasks))

    async def _regenerate_clip(
        self,
        scene,
        keyframe,
        next_count: int,
        clips_by_id: dict[int, VideoClipAsset],
    ) -> None:
        clips_by_id[scene.scene_id] = await self.video_animator.render_scene(
            scene=scene,
            keyframe=keyframe,
            regeneration_count=next_count,
        )

    def _write_manifest(self, *, episode_id: str, **payload) -> Path:
        ep_dir = self.config.output_dir / episode_id
        ep_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = ep_dir / "manifest.json"
        result_preview = PipelineRunResult(
            episode_id=episode_id,
            preset=self.config.preset.value,
            manifest_path=str(manifest_path),
            **payload,
        )
        manifest_path.write_text(result_preview.model_dump_json(indent=2), encoding="utf-8")
        return manifest_path
