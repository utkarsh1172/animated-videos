# Monu AI Animation Studio

A local planning, reference-review and editing studio for an original Hindi
storybook series. The React interface and Python API run on your computer;
when you explicitly submit a shot, the MiniMax hosted API generates the video
and receives the prompt and selected reference images. For story writing, the
studio can optionally use a local Ollama Qwen or Llama model instead of Gemini.
No model checkpoints are downloaded automatically.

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
For a smaller starting model, explicitly download Qwen 2.5 3B in your own
terminal (approximately 1.9 GB of model files):

```sh
ollama pull qwen2.5:3b
ollama list
```

In **Story**, select **Qwen 2.5 · 3B** and **Generate with local Ollama**.
The selected model must already be installed in the local Ollama server on
`127.0.0.1:11434`; the studio does not pull it or fall back to a cloud model.
Llama 3.2 3B and the other listed models can also be selected after separate
installation. Local inference needs no Gemini API key or per-request API fee,
but uses local storage, memory, electricity and time. The local generator
creates 4–120 seconds of editable shots at a time; review its Hindi and story
continuity. Larger models and longer prompts need more memory and time.

Ollama generates text here, not animation. The current video path still uses
the hosted MiniMax API. Local text generation has been tested with a mocked
Ollama server but not a real installed model on this Mac.

## Workflow

1. In **Characters**, upload the revised character sheet and a painted
   environment reference. Inspect them and approve each exact file. Approving
   Monu copies the reviewed asset and its hash into `assets/characters/monu_v1/`
   and updates `character.json`. Replacing a reference requires a new review.
2. Open **Monu and the paper windmill** from the dashboard for the requested
   10-second motion test, or create an episode in **Story**. Edit, add and
   reorder shots in **Storyboard**; record series facts in **Continuity**.
3. Select a shot and environment in **Generate**, then run the dry check. It
   previews the prompt, references, estimated price and exact confirmation;
   it does not send a video request. Set a positive project spending limit in
   **Settings** and confirm the exact request only after reviewing the cost.
4. In **Timeline**, watch completed takes, review identity and motion, and
   select a take for each shot. **Export** assembles them into a 24 fps MP4;
   an uploaded dialogue track and an editable, shot-timed SRT are optional.

H3 is called once per approved shot. The budget records estimates, including
prior attempts; provider billing can differ. If submission status is unknown,
check the MiniMax account before retrying; the app does not repeat an ambiguous
submission automatically. A known task ID can be resumed from the timeline.
MiniMax documents a seven-day query window; download completed tasks promptly.

## Current limits

- The reference sheet and 10-second motion test have not been produced or
  approved. No real H3 generation has been submitted or validated.
- Local Ollama screenplay generation requires a separately installed model;
  real model quality and speed have not been verified on this computer.
- H3 output is requested and checked as silent video. An authorized dialogue
  recording can be added at export, but automatic voice generation, voice
  cloning, and reliable lip sync are not implemented. SRT timings follow shot
  boundaries and need editing to match speech.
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

The production-flow test uses a fake provider and a synthetic silent video; it
does not connect to MiniMax or demonstrate real model output. See
`IMPLEMENTATION.md` for the implementation details.
