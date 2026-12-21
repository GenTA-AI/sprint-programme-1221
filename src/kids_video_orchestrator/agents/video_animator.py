"""Agent 5: Video Generation & V2V Template Swap Animator."""

from __future__ import annotations

import asyncio

from ..config import OrchestratorConfig, PresetName
from ..providers.base import VideoGenerationProvider
from ..schemas import EpisodeScript, SceneKeyframe, ScenePlan, VideoClipAsset


class VideoAnimatorAgent:
    """Animates locked keyframes in parallel and supports selective single-shot regeneration."""

    def __init__(self, provider: VideoGenerationProvider, config: OrchestratorConfig) -> None:
        self._provider = provider
        self._config = config

    def _select_model_and_mode(self, scene: ScenePlan) -> tuple[str, str]:
        models = self._config.model_stack.video_generator
        if self._config.preset == PresetName.SHORTS and scene.beat_role == "world_reveal":
            # Use V2V template swap model (e.g., Runway Gen-4.5) for camera choreography locks
            v2v_model = models[1] if len(models) > 1 else models[0]
            return v2v_model, "v2v_template_swap"
        if scene.duration_sec > 8.0 and len(models) > 1:
            # Longer continuous scenes route to long-clip model (e.g., Kling 4.0)
            return models[1], "i2v_keyframe"
        return models[0], "i2v_keyframe"

    async def render_scene(
        self,
        scene: ScenePlan,
        keyframe: SceneKeyframe,
        regeneration_count: int = 0,
    ) -> VideoClipAsset:
        model, mode = self._select_model_and_mode(scene)
        return await self._provider.generate_clip(
            scene=scene,
            keyframe=keyframe,
            model=model,
            mode=mode,
            regeneration_count=regeneration_count,
        )

    async def render_all(
        self, script: EpisodeScript, keyframes: list[SceneKeyframe]
    ) -> list[VideoClipAsset]:
        kf_by_scene = {kf.scene_id: kf for kf in keyframes}
        tasks = [
            self.render_scene(scene=scene, keyframe=kf_by_scene[scene.scene_id])
            for scene in script.scenes
        ]
        return list(await asyncio.gather(*tasks))
