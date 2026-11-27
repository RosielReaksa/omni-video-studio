# Omni Video Studio quick start

Omni Video Studio is an agent skill for producing animated shorts and explainers in Remotion. It works with recorded narration or exported audio from a voice tool.

1. Put the `omni-video-studio` folder from this archive in the skills directory used by your agent. Keep `SKILL.md`, `references/`, and `scripts/` together.
2. Open your video project's folder with your agent. For a new project, use an empty folder. Local rendering needs Node.js 20.19 or a supported newer LTS release, npm, Python 3.10 or newer, FFmpeg, and ffprobe on your PATH.
3. Ask the agent to use Omni Video Studio and specify the topic, language, platform, and style. In Codex you can invoke it with `$omni-video-studio`.

   Example prompt

   > Use Omni Video Studio to make a 35-second Khmer stickman explainer for YouTube Shorts. Show how a straw works through one character's actions. Keep the same visual style throughout.

4. Review the storyboard and audio script. Record the narration or generate it in your preferred voice tool. Provide the exported WAV or MP3 path to the same chat. For two hosts, provide the master recording and the aligned speaker tracks when available.
5. The agent times the edit from your recording, checks the animation and captions, and delivers the MP4. For publishing, use assets and voices you have permission to use commercially. Keep source links and usage terms with the episode.

Writing, image, and voice providers are optional. The local audio and preview tools run without an AI API key. Review your first complete export at phone size and at normal playback speed before publishing.
