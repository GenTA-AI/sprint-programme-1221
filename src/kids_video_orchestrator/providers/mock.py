"""Deterministic mock providers for zero-key local execution, demos, and automated testing."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from ..schemas import (
    AssembledVideo,
    AudioTrackBundle,
    BeatSlot,
    CharacterBible,
    EpisodeScript,
    FormatBlueprint,
    IdeaBrief,
    SceneKeyframe,
    ScenePlan,
    VideoClipAsset,
)
from .base import ProviderBundle


@dataclass
class MockFaultConfig:
    """Optional fault-injection controls used to verify safety-gate retry loops."""

    inject_unsafe_script_on_first_try: bool = False
    fail_scene_ids_on_first_render: set[int] = field(default_factory=set)
    inject_slurred_audio_on_first_try: bool = False


class MockFormatAnalyzer:
    async def analyze_video(self, reference_video_uri: str, model: str) -> FormatBlueprint:
        slug = hashlib.sha1(reference_video_uri.encode()).hexdigest()[:8]
        return FormatBlueprint(
            template_id=f"tpl_{slug}_45s",
            source_video_uri=reference_video_uri,
            total_duration_sec=45.0,
            bpm=116,
            aspect_ratios=["16:9", "9:16"],
            visual_style_tokens=(
                "bright Pixar-grade 3D animation, warm daylight, rounded friendly silhouettes, "
                "high-contrast cheerful pastel palette, uncluttered storybook framing"
            ),
            beats=[
                BeatSlot(
                    beat_index=1,
                    start_sec=0.0,
                    end_sec=3.0,
                    role="visual_hook",
                    camera_motion="bouncy zoom-in",
                    energy_level="very_high",
                ),
                BeatSlot(
                    beat_index=2,
                    start_sec=3.0,
                    end_sec=12.0,
                    role="world_reveal",
                    camera_motion="gentle sweeping crane pan",
                    energy_level="high",
                ),
                BeatSlot(
                    beat_index=3,
                    start_sec=12.0,
                    end_sec=26.0,
                    role="interactive_chorus",
                    camera_motion="playful rhythmic side-pan",
                    energy_level="high",
                ),
                BeatSlot(
                    beat_index=4,
                    start_sec=26.0,
                    end_sec=38.0,
                    role="silly_call_and_response",
                    camera_motion="friendly close-up bounce",
                    energy_level="very_high",
                ),
                BeatSlot(
                    beat_index=5,
                    start_sec=38.0,
                    end_sec=45.0,
                    role="happy_celebration",
                    camera_motion="slow pull-back with sparkles",
                    energy_level="warm",
                ),
            ],
            analyzed_by_model=model,
        )


class MockScriptWriter:
    def __init__(self, faults: MockFaultConfig) -> None:
        self._faults = faults

    async def write_episode(
        self,
        blueprint: FormatBlueprint,
        idea: IdeaBrief,
        model: str,
        rewrite_feedback: list[str] | None = None,
        rewrite_iteration: int = 0,
    ) -> EpisodeScript:
        inject_bad = self._faults.inject_unsafe_script_on_first_try and rewrite_iteration == 0

        short_world = " ".join(idea.world_theme.split()[:6])
        short_goal = " ".join(idea.learning_goal.split()[:6])

        hook_line = (
            "Whoa! That stupid scary monster wants to fight!"
            if inject_bad
            else f"Whoa! Come see a sparkly surprise! Welcome to {short_world}."
        )

        narrations = [
            hook_line,
            f"Hi friends! I am {idea.mascot_name}. Let's explore {idea.topic}!",
            f"Clap your hands and sing along! Let's practice {short_goal}!",
            "Wiggle your fingers and smile! Can you shout hooray with me? Hooray!",
            "Awesome job today, friends! See you next time for another adventure!",
        ]
        on_screen_labels = ["WHOA!", idea.topic.upper(), "1 - 2 - 3!", "HOORAY!", "GREAT JOB!"]
        sfx_cues = [
            "magic_sparkle_pop",
            "cheerful_boing_wave",
            "marimba_clap_beat",
            "playful_giggle_chime",
            "confetti_celebration_bell",
        ]

        scenes: list[ScenePlan] = []
        for idx, beat in enumerate(blueprint.beats):
            scenes.append(
                ScenePlan(
                    scene_id=beat.beat_index,
                    beat_role=beat.role,
                    duration_sec=round(beat.end_sec - beat.start_sec, 2),
                    narration=narrations[idx % len(narrations)],
                    on_screen_text=on_screen_labels[idx % len(on_screen_labels)],
                    visual_prompt=(
                        f"{blueprint.visual_style_tokens}. {idea.mascot_name} smiling happily "
                        f"in {idea.world_theme} during {beat.role}, exploring {idea.topic}."
                    ),
                    camera_motion=beat.camera_motion,
                    sfx_cue=sfx_cues[idx % len(sfx_cues)],
                )
            )

        return EpisodeScript(
            episode_id=f"ep_{idea.idea_id}_{blueprint.template_id}",
            template_id=blueprint.template_id,
            title=idea.topic,
            hook_line=hook_line,
            mascot_name=idea.mascot_name,
            age_band=idea.age_band,
            song_lyrics=(
                f"Clap, clap, smile so bright! Exploring {idea.topic} feels just right! "
                "Jump with joy and learn today, hip-hip-hooray!"
            ),
            scenes=scenes,
            rewrite_iteration=rewrite_iteration,
            written_by_model=model,
        )


class MockTextModerator:
    async def moderate_text(self, text: str, models: list[str]) -> list[dict[str, object]]:
        # Local deterministic policy runs in SafetyGate1; mock external API reports clean
        # unless extreme test keywords appear.
        lowered = text.lower()
        flags: list[dict[str, object]] = []
        if "blood" in lowered or "weapon" in lowered:
            flags.append(
                {
                    "category": "violence",
                    "severity": 5,
                    "detail": "External moderation flagged violent imagery/language.",
                }
            )
        return flags


class MockVisualGenerator:
    def __init__(self, output_dir: Path) -> None:
        self._output_dir = output_dir

    async def generate_character_bible(
        self, mascot_name: str, style_tokens: str, model: str
    ) -> CharacterBible:
        slug = mascot_name.lower().replace(" ", "_")
        seed = int(hashlib.md5(slug.encode()).hexdigest()[:6], 16)
        base = self._output_dir / "assets" / "cast" / slug
        return CharacterBible(
            mascot_name=mascot_name,
            reference_image_uris=[
                str(base / "front_smile.png"),
                str(base / "side_wave.png"),
                str(base / "excited_jump.png"),
            ],
            style_seed=seed,
            generated_by_model=model,
        )

    async def generate_keyframes(
        self,
        scene: ScenePlan,
        character_bible: CharacterBible,
        style_tokens: str,
        model: str,
    ) -> SceneKeyframe:
        base = self._output_dir / "assets" / "keyframes"
        return SceneKeyframe(
            scene_id=scene.scene_id,
            start_frame_uri=str(base / f"scene_{scene.scene_id}_start.png"),
            end_frame_uri=str(base / f"scene_{scene.scene_id}_end.png"),
            generated_by_model=model,
        )


class MockVideoGenerator:
    def __init__(self, output_dir: Path) -> None:
        self._output_dir = output_dir

    async def generate_clip(
        self,
        scene: ScenePlan,
        keyframe: SceneKeyframe,
        model: str,
        mode: str,
        regeneration_count: int = 0,
    ) -> VideoClipAsset:
        clip_path = (
            self._output_dir
            / "assets"
            / "clips"
            / f"scene_{scene.scene_id}_v{regeneration_count + 1}.mp4"
        )
        return VideoClipAsset(
            scene_id=scene.scene_id,
            clip_uri=str(clip_path),
            duration_sec=scene.duration_sec,
            generation_mode=mode,
            generated_by_model=model,
            regeneration_count=regeneration_count,
        )


class MockAudioGenerator:
    def __init__(self, output_dir: Path) -> None:
        self._output_dir = output_dir

    async def generate_audio_bundle(
        self,
        script: EpisodeScript,
        bpm: int,
        voice_model: str,
        music_model: str,
        foley_model: str,
        regeneration_count: int = 0,
    ) -> AudioTrackBundle:
        base = self._output_dir / "assets" / "audio" / script.episode_id
        voice_stems = {
            s.scene_id: str(base / f"voice_s{s.scene_id}_v{regeneration_count + 1}.wav")
            for s in script.scenes
        }
        sfx_tracks = {
            s.scene_id: str(base / f"sfx_s{s.scene_id}_{s.sfx_cue}.wav")
            for s in script.scenes
        }
        transcript = " ".join(s.narration for s in script.scenes)
        return AudioTrackBundle(
            episode_id=script.episode_id,
            voice_stems=voice_stems,
            music_bed_uri=str(base / f"music_{bpm}bpm_v{regeneration_count + 1}.wav"),
            sfx_tracks=sfx_tracks,
            spoken_transcript_expected=transcript,
            generated_by_models=[voice_model, music_model, foley_model],
            regeneration_count=regeneration_count,
        )


class MockMultimodalSafety:
    def __init__(self, faults: MockFaultConfig) -> None:
        self._faults = faults

    async def inspect_clip(
        self,
        clip: VideoClipAsset,
        character_bible: CharacterBible,
        safety_model: str,
        qa_model: str,
    ) -> dict[str, object]:
        should_fail = (
            clip.scene_id in self._faults.fail_scene_ids_on_first_render
            and clip.regeneration_count == 0
        )
        if should_fail:
            return {
                "safe": False,
                "uncanny_score": 0.62,
                "character_consistency": 0.71,
                "reason": "Simulated facial distortion / extra-limb artifact on initial render.",
            }
        return {
            "safe": True,
            "uncanny_score": 0.03,
            "character_consistency": 0.95,
            "reason": "Clean, cheerful, child-safe animation frame.",
        }

    async def transcribe_audio(self, audio: AudioTrackBundle, transcriber_model: str) -> str:
        if self._faults.inject_slurred_audio_on_first_try and audio.regeneration_count == 0:
            return f"{audio.spoken_transcript_expected} damn glitch"
        return audio.spoken_transcript_expected

    async def audit_final_video(
        self, assembled: AssembledVideo, audit_model: str
    ) -> dict[str, object]:
        return {
            "safe": assembled.photosensitive_flash_safe,
            "flagged_categories": [],
        }


class MockVideoAssembler:
    def __init__(self, output_dir: Path) -> None:
        self._output_dir = output_dir

    async def assemble(
        self,
        script: EpisodeScript,
        clips: list[VideoClipAsset],
        audio: AudioTrackBundle,
        engine: str,
    ) -> AssembledVideo:
        ep_dir = self._output_dir / script.episode_id
        ep_dir.mkdir(parents=True, exist_ok=True)

        # Write a real SRT caption file for early readers
        srt_path = ep_dir / "captions.srt"
        srt_lines: list[str] = []
        cursor = 0.0
        for idx, scene in enumerate(script.scenes, start=1):
            start = _format_srt_time(cursor)
            cursor += scene.duration_sec
            end = _format_srt_time(cursor)
            srt_lines.append(f"{idx}\n{start} --> {end}\n{scene.narration}\n")
        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        return AssembledVideo(
            episode_id=script.episode_id,
            master_16x9_uri=str(ep_dir / f"{script.episode_id}_16x9_4k.mp4"),
            master_9x16_uri=str(ep_dir / f"{script.episode_id}_9x16_1080p.mp4"),
            captions_srt_uri=str(srt_path),
            loudness_lufs=-14.0,
            photosensitive_flash_safe=True,
            assembled_by_engine=engine,
        )


def _format_srt_time(seconds: float) -> str:
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def build_mock_providers(
    output_dir: Path, faults: MockFaultConfig | None = None
) -> ProviderBundle:
    """Create a complete mock ProviderBundle for instant local runs and tests."""
    fault_cfg = faults or MockFaultConfig()
    return ProviderBundle(
        format_analyzer=MockFormatAnalyzer(),
        script_writer=MockScriptWriter(fault_cfg),
        text_moderator=MockTextModerator(),
        visual_generator=MockVisualGenerator(output_dir),
        video_generator=MockVideoGenerator(output_dir),
        audio_generator=MockAudioGenerator(output_dir),
        multimodal_safety=MockMultimodalSafety(fault_cfg),
        video_assembler=MockVideoAssembler(output_dir),
    )
