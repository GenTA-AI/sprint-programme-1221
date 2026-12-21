"""Agent 1: Reference Video Format Analyzer (Template Deconstructor)."""

from __future__ import annotations

from ..config import OrchestratorConfig
from ..providers.base import FormatAnalyzerProvider
from ..schemas import FormatBlueprint


class FormatAnalyzerAgent:
    """Extracts reusable pacing, hooks, and beat timings from a winning kids' video."""

    def __init__(self, provider: FormatAnalyzerProvider, config: OrchestratorConfig) -> None:
        self._provider = provider
        self._config = config

    async def run(self, reference_video_uri: str) -> FormatBlueprint:
        model = self._config.model_stack.format_analyzer
        return await self._provider.analyze_video(
            reference_video_uri=reference_video_uri,
            model=model,
        )
