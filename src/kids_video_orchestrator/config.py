"""Configuration, model stack presets, and safety policy settings."""

from __future__ import annotations

import os
from enum import Enum
from pathlib import Path
from pydantic import BaseModel, Field


class PresetName(str, Enum):
    """Pre-configured AI model stacks matching the orchestration flowchart."""

    QUALITY = "quality"  # Pixar-grade quality (Veo 3.1 + Kling 4.0 + Nano Banana Pro + Lyria 3.5)
    SHORTS = "shorts"    # Viral shorts & V2V template swap (Seedance 2.5 + Runway Gen-4.5 + FLUX Kontext)
    SCALE = "scale"      # High-volume / cost-optimized (Wan 3.0 + MiniMax H3 + Nano Banana 2)


class ModelStack(BaseModel):
    """Concrete AI models selected for every stage of the pipeline."""

    preset: PresetName
    format_analyzer: str
    idea_swapper: str
    gate1_moderation: list[str]
    character_keyframes: list[str]
    video_generator: list[str]
    voice_and_sfx: str
    music_generator: str
    foley_generator: str
    gate2_visual_safety: str
    gate2_multimodal_qa: str
    gate2_audio_transcriber: str
    video_assembler: str
    gate3_final_audit: str


PRESET_STACKS: dict[PresetName, ModelStack] = {
    PresetName.QUALITY: ModelStack(
        preset=PresetName.QUALITY,
        format_analyzer="gemini-4-neon",
        idea_swapper="claude-fable-5.2",
        gate1_moderation=["openai/omni-moderation-latest", "meta/llama-guard-4"],
        character_keyframes=["google/nano-banana-pro", "midjourney/v7"],
        video_generator=["google/veo-3.1", "kling/4.0"],
        voice_and_sfx="elevenlabs/tts-sfx",
        music_generator="google/lyria-3.5",
        foley_generator="elevenlabs/sfx",
        gate2_visual_safety="google/shieldgemma-2",
        gate2_multimodal_qa="gemini-3.8-flash",
        gate2_audio_transcriber="openai/whisper-large-v3",
        video_assembler="remotion+whisperx+ffmpeg",
        gate3_final_audit="sightengine/video-safety",
    ),
    PresetName.SHORTS: ModelStack(
        preset=PresetName.SHORTS,
        format_analyzer="gemini-3.8-flash",
        idea_swapper="claude-sonnet-5.5",
        gate1_moderation=["openai/omni-moderation-latest", "azure/content-safety"],
        character_keyframes=["bfl/flux-kontext-max", "ideogram/4.6"],
        video_generator=["bytedance/seedance-2.5", "runway/gen-4.5-v2v"],
        voice_and_sfx="elevenlabs/tts-sfx",
        music_generator="suno/v6",
        foley_generator="mmaudio/v2",
        gate2_visual_safety="google/shieldgemma-2",
        gate2_multimodal_qa="gemini-3.8-flash",
        gate2_audio_transcriber="openai/whisper-large-v3",
        video_assembler="remotion+whisperx+ffmpeg",
        gate3_final_audit="sightengine/video-safety",
    ),
    PresetName.SCALE: ModelStack(
        preset=PresetName.SCALE,
        format_analyzer="gemini-3.8-flash",
        idea_swapper="openai/gpt-6.2-sol",
        gate1_moderation=["openai/omni-moderation-latest", "google/shieldgemma"],
        character_keyframes=["google/nano-banana-2", "bfl/flux-2-klein"],
        video_generator=["wan/3.0", "minimax/h3"],
        voice_and_sfx="fish-audio/expressive",
        music_generator="google/lyria-3-clip",
        foley_generator="mmaudio/v2",
        gate2_visual_safety="google/shieldgemma-2",
        gate2_multimodal_qa="gemini-3.8-flash",
        gate2_audio_transcriber="openai/whisper-large-v3",
        video_assembler="ffmpeg+remotion-templates",
        gate3_final_audit="openai/omni-moderation-latest",
    ),
}


def get_preset_models(preset: PresetName | str) -> ModelStack:
    """Return the ModelStack for the requested preset."""
    key = preset if isinstance(preset, PresetName) else PresetName(preset)
    return PRESET_STACKS[key]


class OrchestratorConfig(BaseModel):
    """Runtime settings for the child-safe video orchestration pipeline."""

    mode: str = Field(default="mock", pattern="^(mock|live)$")
    preset: PresetName = PresetName.QUALITY
    output_dir: Path = Path("outputs")
    age_band: str = "4-7"
    max_script_rewrites: int = Field(default=3, ge=1, le=10)
    max_shot_regenerations: int = Field(default=3, ge=1, le=10)
    max_audio_regenerations: int = Field(default=3, ge=1, le=10)
    require_human_approval: bool = False
    max_words_per_sentence: int = 12
    max_uncanny_score: float = Field(default=0.15, ge=0.0, le=1.0)
    min_character_consistency: float = Field(default=0.85, ge=0.0, le=1.0)

    @property
    def model_stack(self) -> ModelStack:
        return get_preset_models(self.preset)

    @classmethod
    def from_env(cls) -> "OrchestratorConfig":
        """Load runtime configuration from environment variables."""
        return cls(
            mode=os.getenv("KVO_MODE", "mock").lower(),
            preset=PresetName(os.getenv("KVO_PRESET", "quality").lower()),
            output_dir=Path(os.getenv("KVO_OUTPUT_DIR", "outputs")),
            age_band=os.getenv("KVO_AGE_BAND", "4-7"),
            require_human_approval=os.getenv("KVO_REQUIRE_HUMAN_APPROVAL", "false").lower()
            in {"1", "true", "yes"},
        )
