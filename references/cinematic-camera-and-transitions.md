# Cinematic Camera, Transitions, and Sound

Use these layers for a cinematic or broadcast-style cut. Motivate each move by what the narrator says or what the subject does. Keep labels, key actions, and captions in view, and preserve the locked narration timeline.

## Camera rig

Drive scale, pan, and rotation from the scene's local frames. Ease into a short punch-in as the narrator names the subject, then settle before the next visual. Keep handheld drift at a few pixels with deterministic sine functions. Use small rotations and enough overscan to cover the frame. Avoid adding a second large camera move to a photo that already has a Ken Burns move.

Put the picture and its registered arrows, pins, and boxes in the same transform. Keep titles and subtitles outside that transform. Check overlays near frame edges at the maximum scale, and pay special attention to moving labels.

```tsx
const frame = useCurrentFrame();
const progress = interpolate(frame, [start, peak, settle], [0, 1, 0.25], {
  extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
  easing: Easing.inOut(Easing.sin),
});
const x = -22 * progress + 2 * Math.sin(frame / fps * 2.1);
const y = -8 * progress + 1.4 * Math.cos(frame / fps * 1.7);
const scale = 1.014 + 0.05 * progress;
return (
  <AbsoluteFill style={{overflow: 'hidden'}}>
    <AbsoluteFill style={{
      transform: 'translate3d(' + x + 'px,' + y + 'px,0) scale(' + scale + ')',
    }}>
      {pictureAndTracking}
    </AbsoluteFill>
  </AbsoluteFill>
);
```

## Flash and whip-pan cuts

Use @remotion/transitions at the same version as Remotion. Between manifest scenes, use TransitionSeries.Overlay, available from Remotion 4.0.415, with an even duration such as 14 frames at 30 fps. It centers the visual overlay on the cut and keeps both scene durations intact. On older versions, use a composition-level Sequence centered around the same boundary.

```tsx
<TransitionSeries>
  <TransitionSeries.Sequence durationInFrames={first.durationInFrames}>
    <FirstScene />
  </TransitionSeries.Sequence>
  <TransitionSeries.Overlay durationInFrames={14}>
    <FlashCutOverlay />
  </TransitionSeries.Overlay>
  <TransitionSeries.Sequence durationInFrames={second.durationInFrames}>
    <SecondScene />
  </TransitionSeries.Sequence>
</TransitionSeries>
```

Use the overlay's local frame to peak a warm or neutral light leak at the cut. Ease up and back from a restrained opacity. For a whip pan:
- Push outgoing frames cleanly off (`x = 0 -> -width * 0.22`) with `Easing.in(Easing.cubic)` over the last 6 frames and pull incoming frames in from the opposite side (`x = +width * 0.22 -> 0`) with `Easing.out(Easing.cubic)` over the first 6 frames.
- Add horizontal motion blur via an SVG `<feGaussianBlur stdDeviation="${blurPx} 0.25" />` (seen in `CinematicCameraRig`) OR Canvas multi-tap directional streak averaging during the whip window. Keep keyframe curves proportional to composition width.

Put sound in independent audio sequences aligned to the manifest's frame numbers. A visual overlay sequence can be shorter than the sound tail. Place the hit at the cut, and lead a whip with a short whoosh. Play a UI cue when a callout, motion arrow, or scanner registers. When cues are nearly simultaneous, soften or combine them so narration stays clear.

```tsx
<Sequence from={second.startFrame} layout="none">
  <Audio src={staticFile('sfx/flash_hit.wav')} volume={0.24} />
</Sequence>
<Sequence from={firstScannerFrame} layout="none">
  <Audio src={staticFile('sfx/ui_pop.wav')} volume={0.13} />
</Sequence>
```

## Kinetic lower thirds

Open major sections with a short Khmer title or another useful orientation label. Reveal the text by sliding inside a clipped wrapper, with a small accent bar and a readable backing. Use the project font and preserve the caption safe area. If subtitles are anchored below, shift the chapter label to a clear upper corner. Ease in over about 0.4 seconds and fade once the viewer has had time to read it.

## Seeded Film Grain, Vignette, & Re-Take Time-Warping

- **Deterministic Film Grain & Vignette:** Keep a subtle radial vignette (`radial-gradient`) below subtitles and titles. For canvas-rendered scenes, generate 4 tiled noise buffers with a **seeded PRNG** and pick `grains[frame % 4]` shifted deterministically by `((frame * 37) % 256, (frame * 91) % 256)` composited via `'overlay'` @ ~0.06 opacity—never call `Math.random()`, or Remotion workers will flicker across frames.
- **Re-Take Piecewise Time-Warping:** When a user re-records the exact same script with slightly faster/slower pacing, avoid manually re-timing every inner shot animation: store anchor tuples `[[oldTimeSec, newTimeSec], ...]` at sentence boundaries and piecewise-linearly map `t = warpMap(compositionTime, newToOld)` inside the scene sequence before passing time `t` to procedural motion functions.

## Film finish and expanded SFX mix

Apply light contrast and color adjustments to the picture layers. Generate procedural sound effects through the bundled script before importing them. Set the narration gain first and listen at the cuts and over busy dialogue. Check mixed peaks and synchronization after rendering. Compare the delivered frame count to the manifest, and check the last outgoing frame, the boundary, and the first settled incoming frame.

```sh
python "<skill-dir>/scripts/generate_sfx.py" --out public/sfx
ffmpeg -nostdin -hide_banner -i out/final-video.mp4 -af astats -f null -
```

The generator creates 10 deterministic WAV assets ready for any genre:
- **Broadcast / Cuts:** `whoosh.wav`, `flash_hit.wav`, `ui_pop.wav`, `bass_drop.wav`
- **Impact & Suspense:** `clang.wav` (metallic ring + thud), `heartbeat.wav` (double sub-pulse), `riser.wav` (tension sweep)
- **Payoff, Graph, & Cartoon:** `sparkle.wav` (4-note chime arpeggio), `tick.wav` (step/data counter click), `boing.wav` (playful bounce)

Start with SFX cue volume between 0.09 and 0.24 for narration scenes and tune to the narration and clip levels.

For a dramatic or tech music bed, use the locked duration and FPS. Use the optional narration input to derive one gain per frame from the voiced sections of a 16-bit PCM WAV:

```sh
python "<skill-dir>/scripts/generate_bgm.py" --mood tech --duration-sec 120 --out public/bgm/tech.wav --narration public/audio/full_audio.wav --ducking-out public/audio/ducking.json --fps 30
```

In a composition-level `BackgroundMusic` component, play the full track from frame zero and use the matching frame's gain in `Audio.volume`. Confirm the envelope length matches the locked timeline and listen for stable speech levels at transitions.
