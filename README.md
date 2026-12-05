# AI Cinematic Video Studio

Windows editor with [Free tier Gemini planning](GOOGLE.md) and local rendering. Start with **Media** for footage you already own or **SD** for generated stills animated with camera moves. **LTX** is an optional, untested generative motion path with high memory demand. Read [the hardware assessment](HARDWARE.md) before installing more models.

## Run

Open PowerShell in the project directory. On this workstation, use the installed environments. Local modes need no activation or API key. The separate .google environment handles explicitly selected Google features. The SDK worker reads GEMINI_API_KEY from the ignored .env file. OneDrive may synchronize it. Keep sensitive files outside synced storage where possible.

~~~powershell
.\start.ps1
~~~

Use the URL printed by the launcher, normally [port 7860](http://127.0.0.1:7860) or [port 7861](http://127.0.0.1:7861) when the earlier dashboard is still running. Use -EditorOnly to skip ComfyUI, or -EngineOnly to launch only the CPU backend at 127.0.0.1 port 8188. If a service is already running the launcher reuses it. Stop a foreground dashboard with Ctrl+C. The backend stays loaded between jobs. The launcher prints its process ID. To close it, use Task Manager on that Python process tree after jobs finish.

This directory is under OneDrive. Media editing and SD inference stay local. Gemini receives text when selected. Windows may synchronize files independently. Keep inputs, models and cache available offline. For sensitive material, use a nonsynced workspace and recreate environments with setup. Do not expose either server on a LAN. Use trusted files only.

## Fresh install

Use x64 Windows with PowerShell, curl.exe and an internet connection for setup. The installer bootstraps uv, local CPython 3.11, hash-pinned wheels and ComfyUI v0.49.0. All runtime commands use the project environments. The separate engine avoids conflicting PyAV versions. No WSL, driver changes or global Python required.

~~~powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
.\.venv\Scripts\python.exe models.py
~~~

The second command lists exact sizes. Only after selecting and approving the corresponding files, run the following to fetch or verify the speech and still-image models. The manager resumes partial files and verifies the pinned revision's SHA-256 or Git blob digest. Rerunning setup is unnecessary for offline generation.

~~~powershell
.\.venv\Scripts\python.exe models.py --approve speech sd
~~~

Use setup.ps1 -EditorOnly for a smaller installation without visual inference. LTX requires a full installation, separate approval for both ltx and t5, and a machine with adequate memory. No H3 download is performed. Dependencies in requirements.txt are for reference. The Windows locks drive setup.

## First film

1. Choose **SD**, **Draft**, a short English prompt and 3–6 seconds. The SD model is English-oriented. Enter consistent character and location details in Direction. For a story, upload a UTF-8 text file with one concise sentence per shot.
2. For spoken content, upload the narration and choose hi for Hindi or auto for mixed language. Speech takes priority over the script and duration. The recognizer estimates word timing and confidence. The planner groups by punctuation, pauses, discourse markers and length. It assigns gaps to the prior shot. In silent scripts, relative word counts allocate the requested running time.
3. Under Direction, confirm Free tier text processing or select Offline. Press **Plan**. Review each line, timing and proposed prompt. For Hindi with the Offline planner, replace each SD prompt with an accurate English description. Edit the prompt and effect columns, then use **Save prompts and effects**. The speech column is for reference. For transcript corrections, edit text and words in outputs/clips/JOB_ID/timeline.json while stopped. Maintain contiguous start_frame and exclusive end_frame values at 30 fps. Adjust prompts after transcript edits.
4. **Resume** renders the saved job, including manual edits. **Render** plans and renders using the current inputs. An identical job reuses the saved timeline. Copy the job ID to resume after restart. Pause takes effect at the next polling point. It does not suspend a running native kernel or transcription. Continue releases the pause. Cancel interrupts FFmpeg or requests a ComfyUI interruption at a polling point. Completed scenes remain. Avoid running the same job concurrently in the CLI and dashboard.
5. Inspect the latest checkpoint and download the MP4. Generated shots carry a reenactment label. Enable the label for imported reenactments. Always verify faces, locations and claims before publishing.

**Media** takes one image or video per planned scene in upload order. Without narration or script, filenames supply shot names. Optional filename matching uses overlapping words and rejects missing or ambiguous matches. It does not inspect video content. Supply descriptive names in the narration language. Use cuts for matched compositions. Short video clips slow up to 1.5× in duration, then hold the last frame. Input clip audio is discarded. Still animation uses alternating zoom and pan. Only LTX can synthesize subject motion from a reference. Give it one reference or one per scene.

**Output** uses H.264 and AAC at 30 fps. Draft is 384×216, HD is 1280×720 and FullHD is 1920×1080. Portrait reverses those dimensions. SD defaults to 512×320 per image. LTX defaults to 384×224 and 25 frames at 24 fps. The editor crops to fill and scales to the export canvas. Upscaling adds no native detail. Choose 360–900 seconds for long scripts. Narration uses the original duration with video quantized to the nearest frame. Expect long CPU render times. Test one shot before committing to a long film.

## Music, effects and type

Use audio you have permission to use. Upload a music override or select Auto and place a track in assets/music with a filename beginning with mystery, horror, emotional, documentary, investigation or reveal. The dominant keyword mood selects one looping bed. The mixer fades the bed, compresses it under speech, normalizes narration and limits the sum. It never changes narration speed or writes to the original. For cleaner loops supply seamless recordings.

Put WAV, FLAC, MP3, M4A or OGG files in assets/sound_effects. Filenames can start with rain, train, sea, street, forest, a mood or your own effect tag. Missing matches yield no added sound. No library audio is bundled. Subtitles use Nirmala UI through FFmpeg libass. Place licensed supplemental fonts in assets/fonts. The generated ASS file is kept next to the timeline.

## CLI

Start the backend first for SD or LTX. These examples use files you supply.

~~~powershell
$py = '.\.venv\Scripts\python.exe'
& $py main.py --model SD --text 'A Mumbai train pulls into a sunlit station.' --seconds 4 --no-subs
& $py main.py --model SD --script inputs/scripts/story.txt --profile FullHD --seconds 360 --bible 'Asha, indigo sari and silver glasses'
& $py main.py --model SD --audio inputs/audio/voice.wav --language hi --plan
& $py main.py --resume JOB_ID
& $py main.py --media inputs/images/portrait.jpg --seconds 6 --vertical --profile FullHD --no-subs
& $py main.py --audio inputs/audio/voice.wav --media inputs/train.mp4 inputs/market.mp4 --music Auto --transition Cut
& $py main.py --help
~~~

Optional Ollama integration requires a separately installed local Ollama server on 127.0.0.1 port 11434 with the exact local tag qwen2.5:1.5b. Disable cloud features with OLLAMA_NO_CLOUD=1 before starting Ollama. After separate download approval, pull that tag once during installation. Use --qwen for continuity and prompt generation or --qwen --story for local premise expansion. There is no automatic pull or remote fallback. Character consistency uses recurring descriptions and deterministic seeds. It does not guarantee identical faces.

## Testing and troubleshooting

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:STUDIO_AI_TEST='1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

The optional AI test requires the running CPU server and SD weights. Tests use Windows local speech synthesis, installed wallpapers and a Windows alarm solely as decoder and mixing fixtures. The short AI test uses a low-resolution five-step image for speed. The Python audit hook blocks non-loopback connections and DNS resolution in the app and wrapped backend. Gradio analytics and Hugging Face downloads are disabled at runtime. FFmpeg input protocols are limited for local media. These are application controls, not a machine-wide firewall. The tests do not disconnect Windows or audit unrelated programs.

Check logs/studio.log, logs/engine.err and logs/engine.out on failure. Verify port 8188 and the selected checkpoint if a prompt fails. Check config.yaml and restart after configuration changes. Each failed shot gets one retry by default. Cached uploads, transcripts, generated images and clips are intentionally retained to support resume. To reclaim space after backing up a project, remove its job folder and unneeded cache files while idle. Removing referenced assets breaks resume. No generated assets are sent to a hosted inference service.
