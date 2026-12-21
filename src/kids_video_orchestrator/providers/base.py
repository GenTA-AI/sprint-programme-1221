"""Abstract provider protocols for each stage of the orchestration flowchart."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..schemas import (
    AssembledVideo,
    AudioTrackBundle,
    CharacterBible,
    EpisodeScript,
    FormatBlueprint,
    IdeaBrief,
    SceneKeyframe,
    ScenePlan,
    VideoClipAsset,
)


class FormatAnalyzerProvider(Protocol):
    async def analyze_video(self, reference_video_uri: str, model: str) -> FormatBlueprint: ...


class ScriptWriterProvider(Protocol):
    async def write_episode(
        self,
        blueprint: FormatBlueprint,
        idea: IdeaBrief,
        model: str,
        rewrite_feedback: list[str] | None = None,
        rewrite_iteration: int = 0,
    ) -> EpisodeScript: ...


class TextModerationProvider(Protocol):
    async def moderate_text(self, text: str, models: list[str]) -> list[dict[str, object]]: ...


class VisualGenerationProvider(Protocol):
    async def generate_character_bible(
        self, mascot_name: str, style_tokens: str, model: str
    ) -> CharacterBible: ...

    async def generate_keyframes(
        self,
        scene: ScenePlan,
        character_bible: CharacterBible,
        style_tokens: str,
        model: str,
    ) -> SceneKeyframe: ...


class VideoGenerationProvider(Protocol):
    async def generate_clip(
        self,
        scene: ScenePlan,
        keyframe: SceneKeyframe,
        model: str,
        mode: str,
        regeneration_count: int = 0,
    ) -> VideoClipAsset: ...


class AudioGenerationProvider(Protocol):
    async def generate_audio_bundle(
        self,
        script: EpisodeScript,
        bpm: int,
        voice_model: str,
        music_model: str,
        foley_model: str,
        regeneration_count: int = 0,
    ) -> AudioTrackBundle: ...


class MultimodalSafetyProvider(Protocol):
    async def inspect_clip(
        self, clip: VideoClipAsset, character_bible: CharacterBible, safety_model: str, qa_model: str
    ) -> dict[str, object]: ...

    async def transcribe_audio(self, audio: AudioTrackBundle, transcriber_model: str) -> str: ...

    async def audit_final_video(
        self, assembled: AssembledVideo, audit_model: str
    ) -> dict[str, object]: ...


class VideoAssemblyProvider(Protocol):
    async def assemble(
        self,
        script: EpisodeScript,
        clips: list[VideoClipAsset],
        audio: AudioTrackBundle,
        engine: str,
    ) -> AssembledVideo: ...


@dataclass
class ProviderBundle:
    """Groups all provider adapters required to run the full orchestration graph."""

    format_analyzer: FormatAnalyzerProvider
    script_writer: ScriptWriterProvider
    text_moderator: TextModerationProvider
    visual_generator: VisualGenerationProvider
    video_generator: VideoGenerationProvider
    audio_generator: AudioGenerationProvider
    multimodal_safety: MultimodalSafetyProvider
    video_assembler: VideoAssemblyProvider
