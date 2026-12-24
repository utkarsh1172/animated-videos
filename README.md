# Monu AI Animation Studio

A local planning, reference-review and editing studio for an original Hindi
storybook series. The React interface and Python API run on your computer.
Ollama Qwen or Llama can write stories locally. A first Godot cutout renderer,
local render queue, and optional offline Hindi voice are connected to the
dashboard. They need approved artwork and human review. MiniMax's paid hosted
generation remains an optional separate tab and is not needed locally. The app
does not automatically download models.

The permanent visual direction is `monu_storybook_v1`: painted watercolor and
gouache, paper texture, warm Indian settings, and the Monu appearance described
in `assets/characters/monu_v1/character.json`. The character manifest is still
a draft. The requested inspiration image and reviewed character sheet are needed
before making a series video.

## Start the studio

Requirements: Python 3.11, Node.js/npm and FFmpeg with FFprobe available on
your PATH. In a terminal from this folder:

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Stop the server with Ctrl+C. Storyboards and dry
checks work without API keys. The existing Mac environment already has the
project dependencies installed; the commands above also document a fresh setup.

For optional hosted services, copy `.env.example` to `.env` and put your own
`MINIMAX_API_KEY` and, only if using Gemini screenplay generation,
`GEMINI_API_KEY` there. Restart the server after changes. Do not share `.env`.
Gemini sends the brief and series continuity notes to Google when explicitly
requested. `MINIMAX_API_BASE` defaults to MiniMax's official HTTPS API; an
alternative base is usable only if it implements the same V2 contract. A
separate open-source self-hosted H3 runtime has not been integrated or tested.

### Optional local screenplay generation

Install and start [Ollama for macOS](https://ollama.com/download) separately.
For a smaller starting model, explicitly download Qwen 2.5 1.5B in your own
terminal (approximately 1 GB of model files):

```sh
ollama pull qwen2.5:1.5b
ollama list
```

In **Story**, select **Qwen 2.5 · 1.5B** and **Generate with local Ollama**.
The selected model must already be installed in the local Ollama server on
`127.0.0.1:11434`; the studio does not pull it or fall back to a cloud model.
The installed [Qwen 2.5 3B license](https://ollama.com/library/qwen2.5:3b/blobs/b5c0e5cf74cf)
permits research and evaluation and requires a separate license for commercial
use. Qwen 2.5 1.5B and 7B are available under Apache 2.0; the 1.5B model has
been tested with a short screenplay on this Mac, while 7B is not yet tested.
Llama 3.2 3B and the other listed models can also be selected after separate
installation. Local inference needs no Gemini API key or per-request API fee,
but uses local storage, memory, electricity and time. The local generator
creates 4–120 seconds of editable shots at a time; review its Hindi and story
continuity. The 1.5B model sometimes produced English or awkward Hindi in local
tests; revise its output before production. Larger models and longer prompts
need more memory and time.

Ollama generates text and structured plans here, not animation. On this Mac the
real `qwen2.5:1.5b` and `qwen2.5:3b` models produced short test screenplays.
An independent animation engine such as Godot is needed to render the plans.

### Local animation status

With approval, Godot 4.8 was installed only under `.tools/godot-4.8/`. Its
[Movie Maker mode](https://docs.godotengine.org/en/4.8/tutorials/animation/creating_movies.html)
was tested on this M4 with two five-second, 320 × 180, 24 fps diagnostic scenes.
The scenes use neutral geometric figures; they are not Monu or a finished
episode. One tests a skeletal walking cycle and the other a crouch and a
hand-attached test prop. Each recorded in about 1.8–2.2 seconds of wall time;
this does not predict production performance or animation quality.

Godot is connected to a persistent, single-worker queue. It loads an approved
layered PNG rig, animates independently jointed limbs and expressions, attaches
a cup or a rotating windmill to the hand, moves optional transparent scenery
layers, and can animate a simple sparrow made from three approved PNGs. Walking
uses approximate two-bone foot planting. These are basic cutout animations,
not generative video or finished character animation; each rig and take needs
visual review. The queue can pause, resume, cancel and retry jobs. Interrupted
running jobs are marked failed and can be retried; queued jobs survive restart.
The renderer outputs silent H.264 clips for review and checks full decoding.

An end-to-end diagnostic using temporary, neutral geometry and separate
approved test layers rendered 10 seconds at 640 × 360 and 24 fps in about
five seconds including test setup, encoding and validation. This is not Monu
or a production benchmark. Qwen can choose the wrong action or emotion; review
and save each suggestion explicitly.

The requested `Monu_Studio_Import_Pack.zip` and the character inspiration image
were not found. Provide the pack or inspiration artwork so the revised sheet can
be created and reviewed before a Monu video is produced. The available disk
space was approximately 7.6 GiB at the latest check. The renderer estimates
working space, keeps 2 GiB free, and asks for acknowledgement when an estimate
is at least 512 MiB.

### Offline Hindi voice

With the owner's approval, [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M)
and two Hindi voice files were installed under `.tools/kokoro`, with dependencies
in `.tools/voice-venv`; together they use roughly 1.2 GiB. The model card lists
Apache-2.0; the eSpeak/phonemizer components carry separate GPL terms. The
studio supplies local files and sets Hugging Face offline flags, so synthesis
does not need a cloud API or automatically download weights. Both voices
produced non-silent Hindi test WAVs on this Mac. Listen for pronunciation and
voice suitability; their quality has not been approved.

In **Timeline**, choose a shot and narration or dialogue, select a local voice,
and generate a recording. The recording is attached only when it fits the shot;
otherwise it remains in the library for review. WAV/MP3 recordings supplied by
the user can also be placed on narration, dialogue, effect or music tracks.
Only use audio you have permission to include. Original uploaded files are not
modified. Subtitles use recording bounds where available, not word alignment.
For spoken dialogue, an optional mouth layer can follow approximate loudness
or manually edited intervals; this is not phoneme-aligned lip sync.

## Workflow

1. In **Characters**, upload the revised character sheet and a painted
   environment reference. Inspect them and approve each exact file. Approving
   Monu copies the reviewed asset and its hash into `assets/characters/monu_v1/`
   and updates `character.json`. Import, inspect, and approve a separately
   prepared layered rig ZIP following [the rig format](local_renderer/RIG_FORMAT.md).
   Replacing the sheet requires a new rig review.
2. Open **Monu and the paper windmill** for the requested 10-second motion test,
   or the draft **मोनू और नन्ही चिड़िया** pilot. Edit, add and
   reorder shots in **Storyboard**; record series facts in **Continuity**.
3. In **Generate → Local workflow**, generate a motion-plan suggestion with
   local Qwen. Review and save it, add the windmill for the test, and choose
   the approved rig, environment and any scenery layers. Check the storage
   estimate, then render. For a sparrow shot, add approved body and wing PNGs
   and configure its motion in the plan.
4. In **Timeline**, watch and review the 10-second windmill test before episode
   shots are enabled. Assign local or uploaded audio to each shot as needed.
   Review all takes and select them for **Export**. The project can use 24 or
   30 fps; captions are available as editable SRT.

The separate optional **MiniMax hosted** tab can submit paid H3 shots after an
explicit dry check and confirmation. H3 is called once per approved shot. The budget records estimates, including
prior attempts; provider billing can differ. If submission status is unknown,
check the MiniMax account before retrying; the app does not repeat an ambiguous
submission automatically. A known task ID can be resumed from the timeline.
MiniMax documents a seven-day query window; download completed tasks promptly.

## Current limits

- The revised Monu reference sheet and the 10-second Monu motion test have not
  been produced or approved. No Monu episode has been rendered.
- Local Ollama screenplay generation requires a separately installed model;
  its Hindi and continuity should be reviewed by a person.
- Godot's cutout renderer has only been tested with neutral diagnostic artwork.
  Rigging, foot placement, simple sparrow motion, hand props, background layers,
  camera framing and expressions require review and refinement with actual art.
  There is no mesh deformation or automatic visual quality assessment.
- The local Kokoro voices need human pronunciation and suitability review.
  Voice cloning, emotion control and phoneme-accurate Hindi lip sync are not implemented.
  SRT timing is at recording or shot boundaries, not phoneme or word level.
- The installed macOS Hindi voice was tested only as a diagnostic; the
  applicable [Apple software license](https://images.apple.com/legal/sla/docs/macOS27.pdf)
  restricts system voices to personal, noncommercial use. The optional Kokoro
  path does not use the Apple voice.
- Reference conditioning and shot prompts cannot guarantee consistent faces,
  natural movement or stable textures. Review each real take by eye.
- The interface supports character and environment image references. The
  provider's lower-level payload builder also handles documented keyframe,
  video and audio reference roles, but those modes have no studio UI yet.
- Full episodes are assembled from short shots. Automated editing, automatic
  visual quality scoring and a self-hosted H3 pipeline remain future work.

## Tests

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
cd frontend && npm run build
```

The default suite skips slow real-engine checks. To rerun them explicitly:

```sh
MONU_REAL_GODOT_TEST=1 .venv/bin/python -m unittest discover -s tests -p 'test_local_render_integration.py'
MONU_REAL_VOICE_TEST=1 .venv/bin/python -m unittest discover -s tests -p 'test_local_voice.py'
```

These tests use isolated temporary databases and neutral diagnostic artwork.
They do not approve or render Monu. See `IMPLEMENTATION.md` for details.
