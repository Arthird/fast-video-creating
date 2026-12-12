# Assets and Licensing

The studio prioritizes reuse and legally usable resources. It does not generate
production assets or train models in the MVP.

## Acquisition priority

1. User-provided assets.
2. Already downloaded local assets.
3. Free and openly licensed resources.
4. Public-domain resources.
5. Other sources only when usage rights are clear.

Do not assume that a free download is commercially usable.

## Required provenance

For every external asset, record in the Blueprint:

```json
"source": {
  "url": "https://...",
  "author": "Creator",
  "license": "CC BY 4.0",
  "attribution": "Credit text required by the license",
  "notes": "Downloaded 2026-01-01"
}
```

Also keep a local copy under `assets/`. The Blueprint path must point to that
local file. Do not hotlink assets at render time.

## License checks

- Read the actual license, not just the download page.
- Check whether commercial use, modification, and redistribution are allowed.
- Check attribution requirements and include the required credit in the video or
  project documentation.
- Check model licenses separately from the software license.
- Voice models and source recordings require appropriate permission.
- Fonts have licenses too; register them as `font` assets.

This repository does not implement an automated license-compliance engine. The
agent must make a reasonable human-readable record and ask the user when rights
are unclear.

## Voice and likeness

- Do not clone a voice without permission.
- Do not use a voice model whose license forbids the intended use.
- Record the model source, author, license, and language verification in the
  project configuration.
- Applio conversion is disabled unless the model is verified for the narration
  language.

## Generated placeholders

The example project uses generated placeholders:

- triangle glTF mesh,
- gradient background,
- ambient tone music,
- noise whoosh,
- B-roll color card,
- FFmpeg placeholder scene render.

These exist to demonstrate the production path. They are not a substitute for a
licensed character, animation, background, or music. Replace them before
delivering a real production.

## Attribution in the deliverable

If a license requires attribution, include it in:

- the video description or end card,
- `PROJECT_BRIEF.md` / project documentation,
- the Blueprint asset `source.attribution`.

Do not rely on a URL alone if the license requires a named credit.
