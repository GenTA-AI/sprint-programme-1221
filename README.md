# Kids Video Orchestrator

A child-safe multi-agent AI video creation and template-swapping orchestration pipeline.

Deconstruct a winning kids' video format once into a reusable **Format Blueprint**, swap in endless kid-friendly ideas (dinosaurs, space, ocean animals, rainbow kitchen, etc.), render vibrant visuals and audio in parallel, and enforce a **3-Gate Child-Safety Shield** so zero inappropriate language or scary visuals ever slip through.

## Architecture Flowchart

```mermaid
flowchart TD
    A["Reference Video (Winning Kids Format)"] --> B["1. Format Analyzer — Gemini 4 Neon / 3.8 Flash"]
    B --> C["Reusable Format Blueprint (Hooks, Pacing, Beats)"]
    I["New Idea (Dinos, Space, Ocean...)"] --> D
    C --> D["2. Idea Swapper & Scriptwriter — Claude Fable 5.2 / Sonnet 5.5"]

    D --> G1{"Safety Gate 1: Text & Language Check — OpenAI Moderation + Llama Guard 4"}
    G1 -- "Fail: Auto-Rewrite" --> D
    G1 -- "Pass" --> V1["3. Character & Keyframes — Nano Banana Pro / FLUX Kontext Max / Ideogram 4.6"]
    G1 -- "Pass" --> A1["4. Voices, Songs & SFX — ElevenLabs + Lyria 3.5 / Suno v6 + MMAudio"]

    V1 --> V2["5. Video Generation & V2V Swap — Veo 3.1 / Seedance 2.5 / Kling 4.0 / Runway Gen-4.5"]

    V2 --> G2{"Safety Gate 2: Frame, Quality & Audio Back-Check — ShieldGemma 2 + Gemini 3.8 Flash + Whisper"}
    A1 --> G2
    G2 -- "Regenerate Clip" --> V2
    G2 -- "Regenerate Audio" --> A1

    G2 -- "Pass" --> E["6. Assembly & Bouncy Captions — Remotion + WhisperX + FFmpeg"]
    E --> G3["Safety Gate 3: Final Audit — Sightengine Video + Optional Human Approval"]
    G3 --> OUT["Published Child-Safe Video"]
```

## Key Features

- **1 Format → Many Ideas (`batch-swap`)**: Agent 1 extracts hooks, BPM, camera motion, and beat timings once; Agent 2 injects any number of fresh kid-friendly concepts into the exact same high-retention structure.
- **3 Blocking Child-Safety Gates**:
  - **Safety Gate 1 (Pre-Generation)**: Deterministic profanity, harsh-slang, scary-theme, unsafe-stunt, and sentence-readability checks + AI moderation (`OpenAI omni-moderation-latest`, `Llama Guard 4` / `Azure Content Safety`). Automatically loops failed drafts back to Agent 2 for safe rewrites.
  - **Safety Gate 2 (Multimodal QA)**: Inspects every rendered clip for scary/uncanny artifacts or character drift (`ShieldGemma 2` + `Gemini 3.8 Flash`) and back-transcribes generated audio (`Whisper`) to guarantee zero accidental inappropriate words. Regenerates **only** failed clips or audio tracks.
  - **Safety Gate 3 (Final Audit)**: Final composite scan (`Sightengine`), photosensitive flash check, COPPA `Made-for-Kids` metadata tagging, and optional human-in-the-loop approval.
- **3 Switchable AI Model Presets**:
  - `quality`: Pixar-grade (`Veo 3.1`, `Kling 4.0`, `Nano Banana Pro`, `ElevenLabs`, `Lyria 3.5`)
  - `shorts`: Viral Shorts & V2V Template Swap (`Seedance 2.5`, `Runway Gen-4.5`, `FLUX Kontext Max`, `Ideogram 4.6`, `Suno v6`, `MMAudio`)
  - `scale`: High-volume cost-optimized (`Wan 3.0`, `MiniMax H3`, `Nano Banana 2`, `Fish Audio`, `Lyria 3 Clip`)
- **Instant Zero-Key Local Mode**: Runs end-to-end in `mock` mode out of the box and writes complete episode manifests and `.srt` captions to `outputs/`.

## Quickstart

```bash
# 1. Install in editable mode
pip install -e ".[dev]"

# 2. View all AI model presets
kids-video presets

# 3. Run a 4-episode template-swap batch (zero API keys needed in mock mode)
kids-video batch-swap --batch-file examples/ideas_batch.json --preset shorts --mode mock

# 4. Run a single custom idea
kids-video run \
  --reference "https://example.com/templates/curious_singalong_45s.mp4" \
  --idea-id "friendly_robots" \
  --topic "Happy Robots Learn Shapes" \
  --learning-goal "Recognizing circles, squares, and stars" \
  --world-theme "Bright pastel toy workshop with bouncy glowing blocks" \
  --preset quality \
  --mode mock
```

## Switching to Live Model APIs

```bash
cp .env.example .env
# Populate your API keys in .env (OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY, etc.)
kids-video batch-swap --batch-file examples/ideas_batch.json --preset quality --mode live
```

## Project Layout

```text
├── examples/ideas_batch.json          # Sample 1-template-to-4-ideas batch file
├── src/kids_video_orchestrator/
│   ├── config.py                      # Model presets (quality / shorts / scale) & thresholds
│   ├── schemas.py                     # Pydantic v2 contracts across all agents & gates
│   ├── orchestrator.py                # Async DAG state machine, parallel tracks & retry loops
│   ├── cli.py                         # CLI (`kids-video run | batch-swap | presets`)
│   ├── agents/                        # The 6 specialized agents from the flowchart
│   ├── safety/                        # Deterministic kids policy + Safety Gates 1, 2 & 3
│   └── providers/                     # Provider protocols, mock suite & live API adapters
└── tests/                             # Automated tests for safety gates & full orchestration
```

## Running Tests

```bash
pytest -v
```
