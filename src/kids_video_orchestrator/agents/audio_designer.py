"""Agent 4: Expressive Voices, Kids Songs, and Cartoon SFX Designer."""

from __future__ import annotations

from ..config import OrchestratorConfig
from ..providers.base import AudioGenerationProvider
from ..schemas import AudioTrackBundle, EpisodeScript, FormatBlueprint


class AudioDesignerAgent:
    """Produces character narration, catchy sing-along music, and synced cartoon SFX."""

    def __init__(self, provider: AudioGenerationProvider, config: OrchestratorConfig) -> None:
        self._provider = provider
        self._config = config

    async def run(
        self,
        blueprint: FormatBlueprint,
        script: EpisodeScript,
        regeneration_count: int = 0,
    ) -> AudioTrackBundle:
        stack = self._config.model_stack
        return await self._provider.generate_audio_bundle(
            script=script,
            bpm=blueprint.bpm,
            voice_model=stack.voice_and_sfx,
            music_model=stack.music_generator,
            foley_model=stack.foley_generator,
            regeneration_count=regeneration_count,
        )
