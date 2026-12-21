"""Agent 3: Character Bible & Consistent Keyframes Art Director."""

from __future__ import annotations

import asyncio

from ..config import OrchestratorConfig
from ..providers.base import VisualGenerationProvider
from ..schemas import EpisodeScript, FormatBlueprint, VisualBundle


class VisualDirectorAgent:
    """Locks recurring mascot references and renders consistent scene keyframes in parallel."""

    def __init__(self, provider: VisualGenerationProvider, config: OrchestratorConfig) -> None:
        self._provider = provider
        self._config = config

    async def run(self, blueprint: FormatBlueprint, script: EpisodeScript) -> VisualBundle:
        models = self._config.model_stack.character_keyframes
        primary_model = models[0]
        text_overlay_model = models[1] if len(models) > 1 else primary_model

        character_bible = await self._provider.generate_character_bible(
            mascot_name=script.mascot_name,
            style_tokens=blueprint.visual_style_tokens,
            model=primary_model,
        )

        # Route scenes with on-screen educational words to text-strong model when available.
        tasks = [
            self._provider.generate_keyframes(
                scene=scene,
                character_bible=character_bible,
                style_tokens=blueprint.visual_style_tokens,
                model=text_overlay_model if scene.on_screen_text else primary_model,
            )
            for scene in script.scenes
        ]
        keyframes = list(await asyncio.gather(*tasks))
        return VisualBundle(character_bible=character_bible, keyframes=keyframes)
