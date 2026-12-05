# The Samosa Thief

The film lives in outputs/monkey_samosa. The scene MP4 files are silent by design. The final master includes the synchronized soundtrack. All illustration, motion, percussion, tunes and foley are original procedural work. The Hindi line uses the local eSpeak NG synthesizer. Its robotic articulation is reinforced with an on-screen Hindi speech bubble.

From the studio folder on Windows with Node installed, use these commands. The dependency script is needed only on a fresh machine. It checks package archives for Canvas, FFprobe and eSpeak NG against registry digests. Rendering and mixing then work offline.

~~~powershell
.\cartoon\install.ps1
$python = '.\.venv\Scripts\python.exe'
& $python cartoon/produce.py --test
& $python cartoon/voice.py
& $python cartoon/score.py
& $python cartoon/produce.py
& $python cartoon/verify_audio.py
~~~

Use --clips on produce.py for a silent checkpoint pass. It skips validated clips with matching source hashes. The fixed-camera test measures actor and sign motion separately. Per-scene sources are drawn directly at final resolution. The engine streams RGBA pixels through FFmpeg. The final join copies compressed video packets. verify_audio.py measures AAC cue lag against the scheduled 48 kHz master.
