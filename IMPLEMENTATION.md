# Monu AI Animation Studio implementation

## Scope and architecture

At the owner's direction, keep the earlier Windows/Gradio project deletions and
build the new studio in the existing repository. The new React/FastAPI app
stores projects, references, approvals, takes and continuity notes in local
SQLite. The hosted MiniMax H3 V2 API is the configured video provider. Gemini
screenplay generation is optional and requires an explicit request; local
screenplays can instead use a separately installed Ollama Qwen or Llama model.

The permanent `monu_storybook_v1` art direction is compiled into every shot
prompt. The selected Monu and environment files must be approved and unchanged
before a request can be submitted. The 10-second windmill shot and a 30-second
storyboard are prepared as drafts. Monu's manifest is unapproved until the
owner reviews the revised character sheet.

## Implemented

- Editable storyboards, shot order and supporting character selection; shared
  series continuity notes; optional Gemini or local Ollama screenplay generation.
- H3 V2 payload validation, model and resolution selection, image references,
  exact-request confirmation, estimates and per-project budget checks.
- Durable submission and polling records, duplicate prevention, task recovery,
  silent-video enforcement, full video decoding and local media validation.
- Manual review of each completed clip, take selection, FFmpeg 24 fps MP4
  assembly, optional uploaded dialogue and editable shot-timed SRT captions.
- Reference approval bound to file hashes, with the Monu manifest updated when
  its reference is approved. Approved artwork is not pre-populated.

## Remaining production work

The inspiration image is still needed to create the revised Monu sheet. The
owner must approve that sheet before any video is made, and approve a concrete
paid request separately. Generate and inspect the 10-second motion test before
beginning episodes. The real H3 API has not been exercised in this project;
the automated end-to-end test uses a fake provider and synthetic silent clip.
Identity, motion quality, texture stability and lip synchronization cannot be
assumed from a prompt or mock test.

The UI currently supports character and environment images. Although the
provider module can build other documented H3 payload modes, keyframe and video
or audio reference workflows are not exposed in the UI. The open-source
self-hosted H3 inference runtime, automatic voice generation, voice cloning,
lip synchronization, automated visual quality scoring and automatic editing
are not integrated. No weights are downloaded automatically. Ollama integration
has only been tested with a mocked local API, not a real model on this machine.

See `README.md` for setup, operation and test commands.
