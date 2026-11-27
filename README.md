# Omni Video Studio

An agent skill for producing animated shorts and explainers in [Remotion](https://remotion.dev) — 2D stickman reels, flat-vector explainers, two-host dialogues, animated diagrams, and 3D scenes. Audio-first: the video timeline is built from measured narration, not guessed frame counts.

## Requirements

- Node.js 20.19+ (or a supported newer LTS), npm
- Python 3.10+
- FFmpeg and ffprobe on `PATH`
- Optional: Pexels API key (`PEXELS_API_KEY`) for stock footage, `edge-tts` for voice generation, an image/TTS provider of your choice

No AI API key is needed for the local audio, preview, and render tools.

## Install

Copy this folder into your agent's skills directory and keep `SKILL.md`, `references/`, and `scripts/` together.

| Agent | Location |
|---|---|
| Claude Code | `~/.claude/skills/omni-video-studio/` |
| Codex | `~/.codex/skills/omni-video-studio/` |
| Other | whatever directory your agent scans for skills |

```sh
git clone https://github.com/RosielReaksa/omni-video-studio.git ~/.claude/skills/omni-video-studio
```

## Use

Open an empty folder for a new video project with your agent, then:

> Use Omni Video Studio to make a 35-second Khmer stickman explainer for YouTube Shorts. Show how a straw works through one character's actions. Keep the same visual style throughout.

The agent writes `storyboard.json` and `AUDIO_SCRIPT.txt` and **stops**. Record or generate the narration in any voice tool, hand back the WAV/MP3 path, and it builds the timeline from the measured audio and renders the MP4.

## Contents

```
SKILL.md                          the skill instructions (entry point)
AGENTS.md                         mandatory audio-first stage gate
QUICKSTART.md                     five-step getting started
references/                       production guides: stickman, 3D rigs, recipes,
                                  camera, media/FX, captions, diagrams, tone
scripts/analyze_audio.py          probe narration, silence-detect scene cuts, write manifest.json
scripts/split_dialogue.py         split a combined dialogue track into per-speaker stems
scripts/generate_tts.py           optional Edge TTS narration
scripts/generate_sfx.py           optional procedural sound effects
scripts/generate_bgm.py           optional procedural background music
scripts/fetch_media.py            optional Pexels stock fetch with attribution
scripts/contact_sheet.py          contact sheet for visual QA
```

## Attribution and rights

Use assets and voices you have permission to use commercially. Keep source links and usage terms with each episode — stock media, fonts, music, and voice are the user's responsibility.

## License

Not set. Add one before redistributing.
