"""Implementation of the 3 blocking Child-Safety Gates from the orchestration flowchart."""

from __future__ import annotations

import uuid

from ..config import OrchestratorConfig
from ..providers.base import MultimodalSafetyProvider, TextModerationProvider
from ..schemas import (
    AssembledVideo,
    AudioTrackBundle,
    CharacterBible,
    EpisodeScript,
    FinalAuditReport,
    Gate2Report,
    SafetyStatus,
    SafetyVerdict,
    SafetyViolation,
    VideoClipAsset,
)
from .policy import check_child_safe_text


class SafetyGate1:
    """Gate 1: Pre-generation script, lyrics, captions, and prompt child-safety check."""

    def __init__(self, moderator: TextModerationProvider, config: OrchestratorConfig) -> None:
        self._moderator = moderator
        self._config = config

    async def evaluate(self, script: EpisodeScript) -> SafetyVerdict:
        violations: list[SafetyViolation] = []

        # 1. Deterministic local child-safety & readability checks
        violations.extend(
            check_child_safe_text(
                script.title, gate="SafetyGate1", location="title"
            )
        )
        violations.extend(
            check_child_safe_text(
                script.hook_line,
                gate="SafetyGate1",
                location="hook_line",
                max_words_per_sentence=self._config.max_words_per_sentence,
            )
        )
        violations.extend(
            check_child_safe_text(
                script.song_lyrics, gate="SafetyGate1", location="song_lyrics"
            )
        )

        for scene in script.scenes:
            violations.extend(
                check_child_safe_text(
                    scene.narration,
                    gate="SafetyGate1",
                    location=f"scene_{scene.scene_id}.narration",
                    max_words_per_sentence=self._config.max_words_per_sentence,
                )
            )
            violations.extend(
                check_child_safe_text(
                    scene.on_screen_text,
                    gate="SafetyGate1",
                    location=f"scene_{scene.scene_id}.on_screen_text",
                )
            )
            violations.extend(
                check_child_safe_text(
                    scene.visual_prompt,
                    gate="SafetyGate1",
                    location=f"scene_{scene.scene_id}.visual_prompt",
                )
            )

        # 2. External AI moderation classifier (OpenAI Moderation + Llama Guard / Azure)
        combined_text = "\n".join(
            [
                script.title,
                script.hook_line,
                script.song_lyrics,
                *[f"{s.narration} | {s.on_screen_text} | {s.visual_prompt}" for s in script.scenes],
            ]
        )
        external_flags = await self._moderator.moderate_text(
            combined_text, self._config.model_stack.gate1_moderation
        )
        for flag in external_flags:
            violations.append(
                SafetyViolation(
                    gate="SafetyGate1",
                    category=str(flag.get("category", "external_moderation")),
                    severity=int(flag.get("severity", 5)),
                    location="episode_script",
                    detail=str(flag.get("detail", "Flagged by external moderation API.")),
                    suggested_fix="Rewrite flagged passage to be gentle, cheerful, and G-rated.",
                )
            )

        status = SafetyStatus.PASS if not violations else SafetyStatus.FAIL
        return SafetyVerdict(
            gate_name="SafetyGate1",
            status=status,
            checked_by_models=[
                "local/child-safety-policy",
                *self._config.model_stack.gate1_moderation,
            ],
            violations=violations,
        )


class SafetyGate2:
    """Gate 2: Multimodal visual frame, character consistency, and audio back-check."""

    def __init__(
        self, multimodal_safety: MultimodalSafetyProvider, config: OrchestratorConfig
    ) -> None:
        self._safety = multimodal_safety
        self._config = config

    async def evaluate(
        self,
        clips: list[VideoClipAsset],
        audio: AudioTrackBundle,
        character_bible: CharacterBible,
    ) -> Gate2Report:
        stack = self._config.model_stack
        violations: list[SafetyViolation] = []
        failed_scene_ids: list[int] = []
        consistency_scores: dict[int, float] = {}
        uncanny_scores: dict[int, float] = {}

        # 1. Inspect each generated video clip for scary artifacts, unsafe frames & cast drift
        for clip in clips:
            result = await self._safety.inspect_clip(
                clip=clip,
                character_bible=character_bible,
                safety_model=stack.gate2_visual_safety,
                qa_model=stack.gate2_multimodal_qa,
            )
            uncanny = float(result.get("uncanny_score", 0.0))
            consistency = float(result.get("character_consistency", 1.0))
            is_safe = bool(result.get("safe", True))

            uncanny_scores[clip.scene_id] = uncanny
            consistency_scores[clip.scene_id] = consistency

            clip_failed = False
            if not is_safe:
                clip_failed = True
                violations.append(
                    SafetyViolation(
                        gate="SafetyGate2",
                        category="unsafe_visual_frame",
                        severity=5,
                        location=f"scene_{clip.scene_id}",
                        detail=str(result.get("reason", "Unsafe visual detected in clip.")),
                        suggested_fix="Regenerate clip with locked friendly keyframe.",
                    )
                )
            if uncanny > self._config.max_uncanny_score:
                clip_failed = True
                violations.append(
                    SafetyViolation(
                        gate="SafetyGate2",
                        category="uncanny_or_scary_artifact",
                        severity=4,
                        location=f"scene_{clip.scene_id}",
                        detail=(
                            f"Uncanny score {uncanny:.2f} exceeds child-safe ceiling "
                            f"{self._config.max_uncanny_score:.2f}."
                        ),
                        suggested_fix="Regenerate shot with stronger keyframe anchor.",
                    )
                )
            if consistency < self._config.min_character_consistency:
                clip_failed = True
                violations.append(
                    SafetyViolation(
                        gate="SafetyGate2",
                        category="character_drift",
                        severity=3,
                        location=f"scene_{clip.scene_id}",
                        detail=(
                            f"Character consistency {consistency:.2f} below minimum "
                            f"{self._config.min_character_consistency:.2f}."
                        ),
                        suggested_fix="Re-anchor video clip to CharacterBible reference sheet.",
                    )
                )

            if clip_failed:
                failed_scene_ids.append(clip.scene_id)

        # 2. Audio Back-Check: transcribe rendered audio back to text & re-verify zero bad words
        transcript = await self._safety.transcribe_audio(
            audio=audio,
            transcriber_model=stack.gate2_audio_transcriber,
        )
        audio_violations = check_child_safe_text(
            transcript,
            gate="SafetyGate2",
            location="audio_backcheck_transcript",
        )
        audio_failed = len(audio_violations) > 0
        violations.extend(audio_violations)

        status = SafetyStatus.PASS if not violations else SafetyStatus.FAIL
        verdict = SafetyVerdict(
            gate_name="SafetyGate2",
            status=status,
            checked_by_models=[
                stack.gate2_visual_safety,
                stack.gate2_multimodal_qa,
                stack.gate2_audio_transcriber,
            ],
            violations=violations,
        )
        return Gate2Report(
            verdict=verdict,
            failed_scene_ids=failed_scene_ids,
            audio_failed=audio_failed,
            audio_backcheck_transcript=transcript,
            character_consistency_scores=consistency_scores,
            uncanny_scores=uncanny_scores,
        )


class SafetyGate3:
    """Gate 3: Final composite video safety audit, COPPA tagging, and optional human sign-off."""

    def __init__(
        self, multimodal_safety: MultimodalSafetyProvider, config: OrchestratorConfig
    ) -> None:
        self._safety = multimodal_safety
        self._config = config

    async def evaluate(self, assembled: AssembledVideo) -> FinalAuditReport:
        audit_model = self._config.model_stack.gate3_final_audit
        result = await self._safety.audit_final_video(assembled, audit_model)

        violations: list[SafetyViolation] = []
        if not bool(result.get("safe", True)):
            violations.append(
                SafetyViolation(
                    gate="SafetyGate3",
                    category="final_video_moderation",
                    severity=6,
                    location=assembled.master_16x9_uri,
                    detail=f"Final composite failed audit: {result.get('flagged_categories')}",
                    suggested_fix="Quarantine video for manual inspection.",
                )
            )

        if violations:
            status = SafetyStatus.FAIL
            human_approved = False
        elif self._config.require_human_approval:
            status = SafetyStatus.NEEDS_HUMAN_REVIEW
            human_approved = False
        else:
            status = SafetyStatus.PASS
            human_approved = True

        verdict = SafetyVerdict(
            gate_name="SafetyGate3",
            status=status,
            checked_by_models=[audit_model],
            violations=violations,
        )
        return FinalAuditReport(
            verdict=verdict,
            coppa_made_for_kids=True,
            human_approved=human_approved,
            audit_log_id=f"aud_{uuid.uuid4().hex[:10]}",
        )
