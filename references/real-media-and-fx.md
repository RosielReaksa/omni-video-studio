# Media, Captions, Safe Zones, and Effects

Store verified images, B-roll, fonts, and music in the project's `public/` directory. Pass paths relative to `public/` into `staticFile()`. Keep attribution from the fetcher's `.source.json` file with the project.

## B-roll and Ken Burns motion

```tsx
import {Video} from '@remotion/media';
import {
  AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig,
} from 'remotion';

const fill = {width: '100%', height: '100%'} as const;

export const VideoBackground = ({src}: {src: string}) => (
  <AbsoluteFill>
    <Video src={staticFile(src)} style={fill} objectFit="cover" muted loop />
  </AbsoluteFill>
);

export const KenBurnsPhoto = ({src}: {src: string}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const progress = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const x = progress * -2;
  const scale = 1.03 + progress * 0.11;
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <Img src={staticFile(src)} style={{
        ...fill, objectFit: 'cover', transform: `translateX(${x}%) scale(${scale})`,
      }} />
    </AbsoluteFill>
  );
};
```

Use `trimBefore` and `trimAfter` in frames to select B-roll content, and loop only where a repeat looks natural. Choose crops that keep relevant subjects in frame. Keep B-roll muted by default so its source audio does not overlap narration.

## Vertical 9:16 Reels / Shorts Safe Zones (`1080×1920`)

When targeting vertical short-form platforms (Instagram Reels, YouTube Shorts, TikTok), reserve margins so OS controls and platform chrome never cover key subjects, presenter faces, or captions:

- **Safe Content Frame:** `x: 100..980` (`880 px` wide) and `y: 220..1500` (`1280 px` tall). Leave top ~220 px clear of notch/headers and bottom ~420 px clear of platform descriptions, buttons, and progress bars.
- **Short-Form Caption Band:** Anchor punchy vertical captions around `y: 1250..1420` (roughly 70% down), keeping presenter faces and key labels strictly above `y: 1200`.
- **Caption treatment:** Use readable phrases with up to two lines by default. Size them against the actual render at phone width. Use word emphasis when verified word timings and the language support it. Keep Khmer breaks natural and leave the longest phrase enough time to read. Keep both faces clear when a dialogue uses two hosts.

## Contact Sheet Verification (`scripts/contact_sheet.py`)

Make a contact sheet with the target safe-zone guide. Use targeted timestamps for the opening, problem shots, and ending when you know them. Use evenly spaced samples for a broad first pass.

```sh
python "<skill-dir>/scripts/contact_sheet.py" out/final-video.mp4 --out out/final-video.sheet.jpg --at 0 2.3 10.2
```

Replace these example times with measured cues in the actual clip. Use `--count 6` for evenly spaced samples. Inspect the safe-area overlay for text, key props, and subjects. Review a motion preview or playback for lip-sync and transitions.

## Khmer type and subtitles

Bundle Noto Sans Khmer (regular and bold as needed) under `public/fonts/`. Use `@remotion/fonts` at the same version as the other Remotion packages. Load by exact file and weight. Wait for the font before capturing a frame.

```tsx
import {loadFont} from '@remotion/fonts';
import {staticFile} from 'remotion';

export const khmerFont = 'Noto Sans Khmer';

void loadFont({
  family: khmerFont,
  url: staticFile('fonts/NotoSansKhmer-Bold.woff2'),
  weight: '700',
});
```

Use the font on text and captions at a comfortable line height (around 1.45). Avoid forced breaks inside Khmer clusters and avoid letter spacing on Khmer text. Inspect the combining marks, baseline, and stacking in rendered output.

Turn Edge TTS `*.subs.json` word boundaries into short readable caption groups using the first word's `startSec` and the last word's `endSec`, relative to that scene's sequence. When the audio is external, use supplied captions or align and review cues against the recording. A script establishes wording but cannot establish when words are spoken. Convert start to a floor frame and end to a ceiling frame, clamp within the scene, then show a cue for `start <= frame && frame < end`. Use global time for combined-track captions or subtract the enclosing scene's start before rendering. Keep line breaks natural and check at the smallest delivery size.

## Assemble the timeline and mix audio

Import `public/audio/manifest.json` into the Remotion bundle. If TypeScript's JSON imports are disabled, enable `resolveJsonModule` in the project. Type the manifest's `fps`, `totalFrames`, `mode`, optional `fullAudioFile`, and `scenes` rows (`id`, `audioFile`, optional `subtitleFile`, `durationSec`, `startFrame`, and `durationInFrames`).

- Register `<Composition id="MainVideo" component={MainVideo} width={1920} height={1080} fps={manifest.fps} durationInFrames={manifest.totalFrames} />` (or `width={1080} height={1920}` for vertical Reels).
- In `MainVideo`, map manifest rows to scene components by ID. Use `<Sequence from={row.startFrame} durationInFrames={row.durationInFrames}>` for each row. When `row.audioFile` is present, put `<Audio src={staticFile(row.audioFile)} volume={1} />` inside that sequence.
- When `manifest.fullAudioFile` is present, play that file once from frame zero, outside all scene sequences. Import `Audio` from `@remotion/media`.
- For music, build speech intervals in composition frames from reviewed cues or use the optional generated ducking envelope. Play a continuous bed at the root and apply short gain ramps around speech. Start quietly and set levels against the actual recording. Listen at cuts and busy moments and check the rendered mix for clipping. `ffmpeg -hide_banner -i out/final-video.mp4 -vn -af ebur128=peak=true -f null -` reports integrated loudness and true peak. Aim for consistent speech-led levels. Leave roughly 1 dB of true-peak headroom unless delivery requirements say otherwise.
