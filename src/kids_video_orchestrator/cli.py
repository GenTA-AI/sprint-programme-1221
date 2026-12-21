"""Command-line interface for running the child-safe video orchestration pipeline."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from .config import OrchestratorConfig, PresetName, get_preset_models
from .orchestrator import KidsVideoOrchestrator
from .schemas import IdeaBrief


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kids-video",
        description="Child-safe multi-agent AI video creation & template-swapping orchestrator.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Subcommand: presets
    sub.add_parser("presets", help="Display all AI model stack presets and stage assignments.")

    # Subcommand: run (single idea)
    run_p = sub.add_parser("run", help="Produce one child-safe video from a reference template.")
    run_p.add_argument("--reference", required=True, help="Reference video URI/path to clone format from.")
    run_p.add_argument("--idea-id", required=True, help="Short slug for the episode idea (e.g., friendly_dinos).")
    run_p.add_argument("--topic", required=True, help="Child-friendly episode topic.")
    run_p.add_argument("--learning-goal", required=True, help="Educational or playful goal.")
    run_p.add_argument("--world-theme", required=True, help="Visual world/setting to swap in.")
    run_p.add_argument("--mascot", default="Pip the Curious Fox", help="Recurring mascot name.")
    run_p.add_argument("--age-band", default="4-7", help="Target children's age range.")
    run_p.add_argument("--preset", choices=["quality", "shorts", "scale"], default="quality")
    run_p.add_argument("--mode", choices=["mock", "live"], default="mock")
    run_p.add_argument("--output-dir", default="outputs", help="Directory for rendered outputs & manifests.")
    run_p.add_argument("--human-review", action="store_true", help="Hold Gate 3 for human approval.")

    # Subcommand: batch-swap (1 template -> N ideas)
    batch_p = sub.add_parser(
        "batch-swap",
        help="Clone one winning reference video format across a batch JSON of multiple ideas.",
    )
    batch_p.add_argument("--batch-file", required=True, help="Path to JSON file (see examples/ideas_batch.json).")
    batch_p.add_argument("--preset", choices=["quality", "shorts", "scale"], default="shorts")
    batch_p.add_argument("--mode", choices=["mock", "live"], default="mock")
    batch_p.add_argument("--output-dir", default="outputs")
    batch_p.add_argument("--human-review", action="store_true")

    return parser


def _print_presets() -> None:
    for preset in PresetName:
        stack = get_preset_models(preset)
        print(f"\n=== Preset: {preset.value.upper()} ===")
        print(json.dumps(stack.model_dump(), indent=2))


async def _run_single(args: argparse.Namespace) -> None:
    config = OrchestratorConfig(
        mode=args.mode,
        preset=PresetName(args.preset),
        output_dir=Path(args.output_dir),
        age_band=args.age_band,
        require_human_approval=args.human_review,
    )
    orchestrator = KidsVideoOrchestrator(config=config)
    idea = IdeaBrief(
        idea_id=args.idea_id,
        topic=args.topic,
        learning_goal=args.learning_goal,
        world_theme=args.world_theme,
        mascot_name=args.mascot,
        age_band=args.age_band,
    )
    result = await orchestrator.run_single(reference_video_uri=args.reference, idea=idea)
    print(f"Episode ready: {result.episode_id}")
    print(f"  Preset:      {result.preset}")
    print(f"  Gate 1 runs: {len(result.gate1_history)} ({result.gate1_history[-1].status.value})")
    print(f"  Gate 2 runs: {len(result.gate2_history)} ({result.gate2_history[-1].verdict.status.value})")
    print(f"  Gate 3:      {result.gate3_audit.verdict.status.value} (COPPA={result.gate3_audit.coppa_made_for_kids})")
    print(f"  16:9 Master: {result.assembled.master_16x9_uri}")
    print(f"  9:16 Master: {result.assembled.master_9x16_uri}")
    print(f"  Manifest:    {result.manifest_path}")


async def _run_batch(args: argparse.Namespace) -> None:
    data = json.loads(Path(args.batch_file).read_text(encoding="utf-8"))
    age_band = data.get("age_band", "4-7")
    mascot = data.get("mascot_name", "Pip the Curious Fox")
    ideas = [
        IdeaBrief(
            idea_id=item["idea_id"],
            topic=item["topic"],
            learning_goal=item["learning_goal"],
            world_theme=item["world_theme"],
            mascot_name=item.get("mascot_name", mascot),
            age_band=item.get("age_band", age_band),
        )
        for item in data["ideas"]
    ]
    config = OrchestratorConfig(
        mode=args.mode,
        preset=PresetName(args.preset),
        output_dir=Path(args.output_dir),
        age_band=age_band,
        require_human_approval=args.human_review,
    )
    orchestrator = KidsVideoOrchestrator(config=config)
    results = await orchestrator.run_template_swap_batch(
        reference_video_uri=data["reference_video_uri"],
        ideas=ideas,
    )
    print(f"Produced {len(results)} episodes from 1 shared blueprint ({results[0].blueprint.template_id}):")
    for res in results:
        print(
            f"  - {res.episode_id} | Gate3={res.gate3_audit.verdict.status.value} | "
            f"Manifest={res.manifest_path}"
        )


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    if args.command == "presets":
        _print_presets()
    elif args.command == "run":
        asyncio.run(_run_single(args))
    elif args.command == "batch-swap":
        asyncio.run(_run_batch(args))


if __name__ == "__main__":
    main()
