# Gemini Free tier setup

Run .\start.ps1 and open the address it prints. The dashboard discovers models when opened. Check the status banner or refresh with **Google AI ? Test connection and discover models**. The worker reads only GEMINI_API_KEY from the project .env. Leave the masked override empty. Keep .env out of Git, screenshots and support bundles. OneDrive may sync this folder separately.

## Make a story

1. Choose SD for generated stills with camera motion, Media for supplied clips or LTX if you installed compatible weights.
2. Enter a premise. In Direction, choose **Gemini**, select a cartoon style and enable **Expand premise** to write an original story. Leave expansion off when providing an existing script. Audio always uses the locally timestamped transcript.
3. Check **Use my Free tier Gemini key** to allow sending text to Google. Click **Plan** and review the timeline. Use **Resume** to render the saved job locally. Select **Offline** to keep your script on this PC. Ollama is optional.
4. For a local cartoon example, use **Load monkey cartoon for local SD** and confirm text processing. SD animates the camera over stills. It cannot animate individual limbs.

CLI example for text-only planning with the project key

~~~powershell
.\.venv\Scripts\python.exe main.py --gemini --story --text "A monkey shares a samosa" --style "Expressive 2D cartoon" --seconds 12 --model SD --plan
~~~

The Free tier profile uses the Developer API and prefers [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) then [Gemini 3.6 Flash](https://aistudio.google.com/docs/models/gemini-3.6-flash). Only listed models advertising generateContent qualify. There is no paid fallback or automatic retry on quota errors. One structured text request covers story, continuity and shot prompts. The timeline records the selected model. Model discovery does not prove your billing tier or remaining quota. Use this profile only with a Free tier project. If billing changes, stop using this key for free planning. Free tier input may be used to improve Google products. Avoid sensitive material.

[Omni 1.2 Flash](https://aistudio.google.com/docs/models/gemini-omni-flash) has no free video tier. The worker blocks Omni submissions even when the model is listed. The studio cannot enable Cloud Billing.

## Separate enterprise video workflow

The optional enterprise route requires explicitly configured service account credentials, model access, budget and a matching job approval. Use Offline planning for that route. [Veo 3.1](https://docs.cloud.google.com/gemini/platform/models/veo/3-1-generate) video with sound is budgeted at USD 0.40 per second. Verify entitlement, pricing and quota first. Select a discovered model, then Plan, review the quote and approve only if authorized. Changing the source or settings requires a new plan.

- **Enterprise** uses a Google-issued service account file on a local drive. Specify its full path in the tab or set GOOGLE_APPLICATION_CREDENTIALS. GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION can be overridden in the tab. Project defaults to the JSON project. Location defaults to us-central1. Only use a trusted service account you are authorized to use.
- **Auto** prioritizes an explicitly entered credential. Select the desired method if both are configured. Click **Test connection and discover models**. This lists the catalog without submitting a generation. Select an available model after discovery. The enterprise path also checks [billing status](https://docs.cloud.google.com/billing/docs/reference/rest/v1/projects/getBillingInfo) and looks for Veo entries on the first [quota page](https://docs.cloud.google.com/docs/quotas/reference/rest/v1/projects.locations.services.quotaInfos/list) where permitted. Missing information is unknown. A catalog entry does not guarantee prediction rights or remaining quota. Confirm Veo entitlement in the enterprise console before checking its approval box.

## Production and recovery

Use one sentence per event. Set duration to 30, 60 or longer. Narration overrides duration. Local Faster Whisper groups actual speech and records word timings. Long events are subdivided to fit the chosen maximum. Short events round up to supported billable durations and are trimmed to the planned frame count. Use the Google reference field for one reusable identity image. First frame is a prompt instruction on Omni and a first-image input on Veo. Repeated prompts and references improve continuity without guaranteeing identity. Explicitly describe the movement and quote dialogue in each prompt. Generated sound is kept unless narration replaces it. The existing music, effects, subtitles, crossfades and H.264/AAC export remain available. HD is the 720p delivery canvas. FullHD scales these inputs.

The SQLite ledger at cache/google.sqlite records an attempt before submission and saves the returned operation ID. Do not clear the ledger, move jobs between machines or edit request data during generation. An interrupted poll can resume with the same credentials and job ID. Refresh the estimate before Resume. Cancellation stops local work and polling. A submitted remote operation may finish and incur charges. No automatic retry of a billable submission occurs. For a confirmed terminal failure, enter its shot number, click **Requote failed shot**, review costs and explicitly approve again. Prior reservations remain charged against the estimated maximum. If acceptance is uncertain the row remains unknown and blocked. Reconcile it in Google's console before starting any replacement. Keep a backup of the cache. Local models and Google generated files may contain sensitive material.

## Verification

Run the standard tests in README.md. tests/sdk_contract.py intercepts SDK HTTP calls before transport, with external sockets blocked, and checks both providers' submission, polling and planning request shapes. The offline integration suite uses a previously rendered local narration export for audio regression. These tests do not authenticate a live account or validate Google-generated motion.
