# Local validation • 6 December 2026

All eight unittest cases passed with STUDIO_AI_TEST=1. The suite covered configuration and hardware, external socket blocking, semantic grouping, filename matching, error handling, pause and cancellation, speech recognition and editing with resume, and local inference with frame decoding. The five-step smoke test validated mechanics only. Its image was too abstract for publication.

## Narration example

[Watch the two-shot film](outputs/final_videos/a3447a61f1bd7f1cef287274.mp4) or [inspect the word and scene timings](outputs/clips/a3447a61f1bd7f1cef287274/timeline.json). Windows speech synthesis supplied a local English test recording. Faster Whisper base transcribed the audio. ComfyUI generated two 512×320 SD 1.5 stills with 14 steps each in 104.83 and 106.45 seconds. The first depicts a railway station and the second a city at sunrise. Camera motion and the crossfade were added by FFmpeg. The images are illustrative, with no verified geographic identity.

The first word of the second clause began at 2.36 seconds. The cut starts at frame 71. PyAV decoded all 158 video frames and the AAC audio. The 1920×1080 H.264 export runs at 30 fps, with audio lasting 5.268 seconds versus 5.26866 seconds in the source. Peak absolute decoded audio sample was 0.884. FFmpeg completed a second full decode with error escalation. Both scenes and subtitles were visually checked. A separate portrait test verified Devanagari title rendering. The Gradio client also completed a local portrait export with a supplied image.

The offline guard ran during generation. No paid or hosted generation service was used. No physical network disconnect was performed. Unverified areas include spoken Hindi and Hinglish accuracy, long-form throughput, identity consistency, Ollama and LTX motion synthesis. The full workflow templates and embedded help packages are intentionally absent from the standalone ComfyUI frontend. An optional template error is visible in the backend log. Generated graphs use the local node API independently of these packages.
