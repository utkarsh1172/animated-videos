# Monu AI Animation Studio implementation

## Scope

The React/FastAPI studio stores projects, approvals, references, animation
plans, render jobs, and audio assignments in local SQLite. Existing projects
and records are preserved. The default workflow uses local Qwen for planning,
Godot for 2D cutout animation, and an optional project-local Kokoro Hindi voice.
The existing MiniMax H3 and Gemini integrations remain separate, optional
hosted features and are not needed for the local workflow.

Monu's revised sheet is **not approved**. The requested inspiration image and
import pack were not found. Do not produce a Monu video until the owner reviews
and approves the revised sheet. The 10-second windmill test must then be
rendered and reviewed before local episode shots.

## Implemented

- Editable storyboards, scene order and continuity notes; local Qwen
  screenplay generation and bounded-repair, schema-validated motion plans.
  Suggestions are unsaved until explicitly reviewed and saved.
- Reference approvals tied to file hashes. Rig ZIPs are size-limited, checked
  for unsafe paths and invalid artwork, previewed layer by layer, and approved
  against the current character-sheet hash.
- Godot 4.8 cutout scene with a Skeleton2D hierarchy, independently animated
  limbs, approximate two-bone walking foot placement, blinking, mouth layers,
  hand-attached cup and windmill, rotating windmill wheel, optional painted
  scenery overlays, and a simple sparrow body/wing actor.
- Single-worker local render queue persisted in SQLite, with storage checks,
  pause/resume, cancel/retry, progress, failure recovery and a process watchdog.
  A completed take is decoded, inspected with FFprobe, and selected only for
  the matching storyboard version.
- Approximate speaking-mouth timing from an assigned dialogue waveform, with
  optional manually edited mouth intervals. It is not phoneme alignment.
- 24/30 fps silent shot rendering; FFmpeg H.264/AAC assembly with user-supplied
  per-shot narration, dialogue, effect or music audio. Source recordings are
  left untouched. Subtitle cue timing can follow actual recording bounds.
- With approval, local Kokoro-82M and two Hindi voices were installed in an
  isolated project environment. Both generated non-silent local diagnostic
  WAVs. The model and voice files are checked against published SHA-256 values;
  model calls use local files and offline flags. Voice output needs listening
  review. No model is downloaded by the running studio.
- Optional existing H3 payload validation, exact-request confirmation, budgets,
  job recovery and manual take review remain available.

## Verified and remaining work

A real end-to-end local Godot test used only neutral geometric test assets in a
temporary database. It created and decoded a silent 10-second, 640 × 360,
24 fps H.264 MP4. A diagnostic checks movement and approximate foot placement.
This is not a Monu video or a production quality benchmark. The local voice was
also tested through the studio API in an isolated temporary project. See the
test commands and license links in `README.md`.

The actual Monu sheet, layered rig, painted environments, sparrow artwork and
10-second test still need to be supplied or created and reviewed. The
30-second pilot has not been rendered. The cutout motion is preliminary:
no mesh deformation, sophisticated character acting, phoneme-aligned lip sync
or subtitles, voice cloning or automated visual quality scoring.
Scenery sway moves whole approved layers and the sparrow animation is simple.
Uploaded recordings and all generated takes need human review.
