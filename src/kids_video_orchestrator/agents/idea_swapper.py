"""Agent 2: Idea Swapper & Storyboard Scriptwriter."""

from __future__ import annotations

from ..config import OrchestratorConfig
from ..providers.base import ScriptWriterProvider
from ..schemas import EpisodeScript, FormatBlueprint, IdeaBrief


class IdeaSwapperAgent:
    """Injects fresh child-friendly ideas into a locked FormatBlueprint."""

    def __init__(self, provider: ScriptWriterProvider, config: OrchestratorConfig) -> None:
        self._provider = provider
        self._config = config

    async def run(
        self,
        blueprint: FormatBlueprint,
        idea: IdeaBrief,
        rewrite_feedback: list[str] | None = None,
        rewrite_iteration: int = 0,
    ) -> EpisodeScript:
        model = self._config.model_stack.idea_swapper
        return await self._provider.write_episode(
            blueprint=blueprint,
            idea=idea,
            model=model,
            rewrite_feedback=rewrite_feedback,
            rewrite_iteration=rewrite_iteration,
        )
