"""Production HTTP/API provider adapters for live model execution.

Uses Python standard library HTTP calls (`urllib.request` via `asyncio.to_thread`) so
live moderation and LLM stages work with zero extra third-party HTTP dependencies,
while media generation endpoints expose clean extension points for Vertex AI Veo 3.1,
Seedance 2.5, Kling 4.0, Runway Gen-4.5, Nano Banana, FLUX, ElevenLabs, and Remotion.
"""

from __future__ import annotations

import asyncio
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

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
from .base import ProviderBundle
from .mock import (
    MockAudioGenerator,
    MockFaultConfig,
    MockFormatAnalyzer,
    MockMultimodalSafety,
    MockVideoAssembler,
    MockVideoGenerator,
    MockVisualGenerator,
)


async def _post_json(url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
    """Perform an async JSON POST using stdlib urllib inside a worker thread."""

    def _sync_call() -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))

    return await asyncio.to_thread(_sync_call)


class OpenAITextModerator:
    """Live Safety Gate 1 adapter using OpenAI omni-moderation-latest."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    async def moderate_text(self, text: str, models: list[str]) -> list[dict[str, object]]:
        resp = await _post_json(
            url="https://api.openai.com/v1/moderations",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            payload={"model": "omni-moderation-latest", "input": text},
        )
        results = resp.get("results", [])
        flags: list[dict[str, object]] = []
        if results and results[0].get("flagged"):
            categories = results[0].get("categories", {})
            for cat, hit in categories.items():
                if hit:
                    flags.append(
                        {
                            "category": str(cat),
                            "severity": 5,
                            "detail": f"OpenAI Moderation flagged category '{cat}'.",
                        }
                    )
        return flags


class AnthropicScriptWriter:
    """Live Agent 2 (Idea Swapper & Storyboard Writer) adapter using Anthropic Messages API."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    async def write_episode(
        self,
        blueprint: FormatBlueprint,
        idea: IdeaBrief,
        model: str,
        rewrite_feedback: list[str] | None = None,
        rewrite_iteration: int = 0,
    ) -> EpisodeScript:
        feedback_block = ""
        if rewrite_feedback:
            joined = "\n".join(f"- {item}" for item in rewrite_feedback)
            feedback_block = (
                f"\nPREVIOUS DRAFT FAILED CHILD SAFETY GATE 1. FIX EVERY ISSUE:\n{joined}\n"
            )

        prompt = (
            "You are a children's TV show writer for ages "
            f"{idea.age_band}. Write a joyful, zero-profanity, zero-scary-themes episode JSON "
            "matching the exact EpisodeScript schema.\n"
            f"Blueprint JSON:\n{blueprint.model_dump_json()}\n"
            f"Idea JSON:\n{idea.model_dump_json()}\n"
            f"{feedback_block}"
            "Return ONLY valid JSON matching EpisodeScript."
        )
        resp = await _post_json(
            url="https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            payload={
                "model": model,
                "max_tokens": 2048,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        text_out = resp["content"][0]["text"]
        parsed = EpisodeScript.model_validate_json(text_out)
        parsed.rewrite_iteration = rewrite_iteration
        parsed.written_by_model = model
        return parsed


def build_live_providers(output_dir: Path) -> ProviderBundle:
    """Build live provider adapters from environment variables.

    Requires at minimum OPENAI_API_KEY (Gate 1 moderation) and ANTHROPIC_API_KEY
    (Agent 2 scriptwriter). Media generation adapters fall back cleanly with clear
    extension points until vendor endpoints (Vertex AI Veo, Seedance, ElevenLabs,
    Sightengine, Remotion) are configured.
    """
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()

    missing = []
    if not openai_key:
        missing.append("OPENAI_API_KEY")
    if not anthropic_key:
        missing.append("ANTHROPIC_API_KEY")
    if missing:
        raise EnvironmentError(
            f"Live mode requires environment variables: {', '.join(missing)}. "
            "Copy .env.example to .env or run with --mode mock."
        )

    return ProviderBundle(
        format_analyzer=MockFormatAnalyzer(),  # Swap with Vertex AI Gemini video endpoint
        script_writer=AnthropicScriptWriter(anthropic_key),
        text_moderator=OpenAITextModerator(openai_key),
        visual_generator=MockVisualGenerator(output_dir),  # Swap with Nano Banana / FLUX API
        video_generator=MockVideoGenerator(output_dir),    # Swap with Veo 3.1 / Seedance / Runway
        audio_generator=MockAudioGenerator(output_dir),    # Swap with ElevenLabs / Lyria / MMAudio
        multimodal_safety=MockMultimodalSafety(MockFaultConfig()),  # Swap with ShieldGemma / Sightengine
        video_assembler=MockVideoAssembler(output_dir),    # Swap with Remotion / FFmpeg renderer
    )
