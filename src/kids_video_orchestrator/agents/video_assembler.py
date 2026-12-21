"""Agent 6: Programmatic Video Assembly & Bouncy Captions Editor."""

from __future__ import annotations

from ..config import OrchestratorConfig
from ..providers.base import VideoAssemblyProvider
from ..schemas import AssembledVideo, AudioTrackBundle, EpisodeScript, VideoClipAsset


class VideoAssemblerAgent:
    """Composes approved clips, mixed audio, and karaoke-style captions into 16:9 & 9:16 masters."""

    def __init__(self, provider: VideoAssemblyProvider, config: OrchestratorConfig) -> None:
        self._provider = provider
        self._config = config

    async def run(
        self,
        script: EpisodeScript,
        clips: list[VideoClipAsset],
        audio: AudioTrackBundle,
    ) -> AssembledVideo:
        ordered_clips = sorted(clips, key=lambda c: c.scene_id)
        return await self._provider.assemble(
            script=script,
            clips=ordered_clips,
            audio=audio,
            engine=self._config.model_stack.video_assembler,
        )
