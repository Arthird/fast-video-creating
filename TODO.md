# TODO

- [x] 001 Inspect the repository, OS, hardware, and installed tools
  Result: Documented Ubuntu 26.04, Python 3.12, Node 24, uv, FFmpeg 8; no Blender, Applio, WhisperX, or Rhubarb; no GPU.

- [x] 002 Create the repository foundation and Python/Node configuration
  Result: uv project with locked dependencies, Remotion project, CLI packages, and project layout.

- [x] 003 Implement strict Blueprint models
  Result: Pydantic v2 models with discriminated actions/entities, extra-field rejection, and asset path safety.

- [x] 004 Generate and check the JSON Schema
  Result: `blueprint/schema.json` generated from models; `blueprint schema --check` passes.

- [x] 005 Implement semantic Blueprint validation
  Result: Duplicate IDs, events, assets, entity/action compatibility, scenes, expressions, voice-language checks, and cycles.

- [x] 006 Implement the event graph and cycle detection
  Result: Deterministic topological order, dependency inspection, Mermaid/DOT/JSON output, and cycle paths.

- [x] 007 Implement execution-time timeline resolution
  Result: Durations from real media, exact start refs, bounded end refs, derived intervals, and frame conversion.

- [x] 008 Implement the Blueprint CLI
  Result: `validate`, `inspect`, `graph`, `resolve`, `schema`, and `init` commands with tests.

- [x] 009 Implement TTS provider adapters
  Result: Edge TTS, Piper, eSpeak NG, and test-only mock adapters with language checks and logs.

- [x] 010 Implement the Voice Pipeline CLI
  Result: TTS -> canonical WAV -> Applio/copy -> fixed FFmpeg chain -> alignment -> manifest.

- [x] 011 Implement alignment and viseme adapters
  Result: WhisperX word parsing, Rhubarb mouth cues, language-aware provider checks, and normalized JSON.

- [x] 012 Implement Character Scene CLI and Blender script
  Result: Scene specs, cel shading, outlines, expressions, lip sync, NLA animation, camera, background, and render invocation; real Blender unavailable, boundary tested with a fake executable.

- [x] 013 Implement Video Editor CLI and Remotion composition
  Result: Props builder, public asset staging, Remotion render, overlays, B-roll, audio mixing, fonts, and fades; real Remotion render verified.

- [x] 014 Implement FFmpeg final encoding
  Result: H.264/AAC final encode with loudness normalization, faststart, and ffprobe validation.

- [x] 015 Add automated tests and quality gates
  Result: Unit, property-based, CLI, integration, and e2e tests; Ruff and mypy pass.

- [x] 016 Build the example project
  Result: Real Edge TTS speech, real Remotion/FFmpeg final video, mock alignment, and a labelled placeholder scene.

- [x] 017 Write AGENTS.md, Skills, tool micro-skills, and documentation
  Result: Operational specification, five primary Skills, six tool micro-skills, and setup/Blueprint/voice/testing/troubleshooting docs.

- [x] 018 Add CI and repository hygiene
  Result: GitHub Actions workflow, .gitignore, Makefile, schema check, lint, typecheck, and offline tests.

- [ ] 019 Verify a real Blender render on a machine with Blender 5.x
  Result:

- [ ] 020 Verify real Applio, WhisperX, and Rhubarb integrations
  Result:

- [ ] 021 Replace the example placeholder character/scene with licensed assets
  Result:

- [x] 022 Run the full automated suite and regenerate the example
  Result: 204 tests pass, 1 Blender test skipped; example final MP4 is 6.0s at 1280x720.

