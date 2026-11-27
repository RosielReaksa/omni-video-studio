# Audio-First Video Production Rule (Mandatory)

Every narrated video or explainer built in this workspace MUST follow a strict two-stage Audio-First workflow:

1. **Stage 1 — Script & Storyboard First:**
   - When given a new video topic (including 2-character dialogues or explainers), write `storyboard.json` and a copy-pasteable `AUDIO_SCRIPT.txt` (with Voice Direction Header and `[Speaker]` labels for multi-host scripts).
   - Output the full TTS script directly in chat so the user can generate the audio in their preferred tool (e.g., Google AI Studio / Gemini TTS / ElevenLabs / recording).
2. **Mandatory Stop Gate — Wait for Audio:**
   - **STOP** immediately after presenting `AUDIO_SCRIPT.txt` and wait for the user to supply the generated audio file(s) or path.
   - Do **NOT** auto-synthesize Edge TTS, run unprompted voice generation, build final video timelines, or render MP4s before receiving the audio—even if the prompt says "make now"—unless the user has already provided the audio file(s) or explicitly instructed `use edge-tts`.
3. **Stage 2 — Video Build & Render from Measured Audio:**
   - Only once the audio is supplied, probe duration and speaker/scene silence cuts (`analyze_audio.py` / `ffprobe` / `silencedetect`), isolate per-speaker stems if 2+ hosts speak, lock `manifest.json`, assemble scenes, captions, ducked BGM, and SFX strictly to the measured audio frames, inspect stills/`contact_sheet.py`, and render the final MP4.
