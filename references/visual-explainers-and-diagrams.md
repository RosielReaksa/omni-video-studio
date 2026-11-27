# Visual Explainers, Animated Arrows, and Process Diagrams

## Coverage and readability

- Give each 4–6 second explanatory beat an active graphic, including factory photos, 3D scenes, and stock B-roll. Show what the mechanism sees, where the object moves, or what changes as a step starts. A persistent flowchart establishes sequence. Add an object-specific graphic when the narration describes a visible movement or part.
- At 1920×1080 use bold 36–44 px target labels on a high-contrast backing with a border of about 3 px. Give motion arrows a stroke of at least 7 px and a short path label when the trajectory needs explanation. Use at least 27 px for process labels and increase to 34–38 px when the layout allows. Scale for other delivery sizes.
- Choose one focal overlay per beat and a quieter area for supporting information. Keep captions in their own safe area. Adjust the graphic to the shot when the subject approaches the edge or leaves view.
- Render sample frames at the smallest intended playback size. Check the opening frame, the start and midpoint of every move, the moment a scanner changes targets, both sides of each cut, and any frames where graphics and subtitles share the screen.

## TrackedCallout

Move the pin and the label together. Put the anchor at a short offset from the current target, and align the label edge with the leader endpoint. Use a frame-driven pulse or leader reveal. Switch the side or offset at a planned cue when the label would cross a subject, caption, or safe margin.

For a 3D scene, derive the target from the same world pose and camera used to render the object. Update the camera world matrix before projecting. Convert normalized device coordinates to pixels with x = (ndc.x + 1) * width / 2 and y = (1 - ndc.y) * height / 2.

For B-roll, use measured tracking data or keyframe visible landmarks at several points in each distinct movement. Interpolate within the shot and add keys around rapid changes in direction. End the overlay when the object leaves the usable area. For Ken Burns, map the annotation through the same crop, scale, and pan as the image.

```tsx
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const times = marks.map((mark) => mark.second);
const target = {
  x: interpolate(localSecond, times, marks.map((mark) => mark.x), clamp),
  y: interpolate(localSecond, times, marks.map((mark) => mark.y), clamp),
};
const anchor = {x: target.x + offset.x, y: target.y + offset.y};

return (
  <>
    <svg width={width} height={height} style={{position: 'absolute', inset: 0}}>
      <line x1={target.x} y1={target.y} x2={anchor.x} y2={anchor.y}
        stroke={accent} strokeWidth={4} />
      <circle cx={target.x} cy={target.y} r={8} fill={accent} stroke="#131e1a" strokeWidth={3} />
    </svg>
    <div style={{
      position: 'absolute', top: anchor.y, left: anchor.x,
      transform: offset.x < 0 ? 'translate(-100%, -50%)' : 'translateY(-50%)',
      padding: '9px 17px', border: '3px solid ' + accent, borderRadius: 10,
      background: '#131e1af5', color: '#f4f5e9', fontSize: 42, fontWeight: 800,
      whiteSpace: 'nowrap',
    }}>{label}</div>
  </>
);
```

## MotionPathArrow

Draw the path next to the part it describes with a high-contrast outline and a short attached label. Set SVG pathLength to 1, use a unique marker ID per arrow, and reveal the head when the stroke reaches the endpoint. Use a small bright segment traveling along the path to show direction without changing its geometry.

```tsx
const frame = useCurrentFrame();
const marker = useId();
if (frame < startFrame || frame >= endFrame) return null;
const age = frame - startFrame;
const drawn = interpolate(age, [0, Math.max(1, Math.min(22, endFrame - startFrame - 1))],
  [0, 1], {extrapolateRight: 'clamp'});
const travel = ((Math.max(0, age - 22) / fps) % 1.65) / 1.65;

return (
  <svg width={width} height={height} style={{position: 'absolute', inset: 0}}>
    <defs>
      <marker id={marker} orient="auto" refX={18} refY={9.5}
        markerWidth={21} markerHeight={19} markerUnits="userSpaceOnUse">
        <path d="M0 0L21 9.5L0 19L5 9.5Z" fill={accent} />
      </marker>
    </defs>
    <g fill="none" strokeLinecap="round" style={{filter: 'drop-shadow(0 3px 4px #0b1710)'}}>
      <path d={path} pathLength={1} stroke="#0e2019" strokeWidth={11}
        strokeDasharray={1} strokeDashoffset={1 - drawn} />
      <path d={path} pathLength={1} stroke={accent} strokeWidth={7}
        strokeDasharray={1} strokeDashoffset={1 - drawn}
        markerEnd={drawn >= 1 ? 'url(#' + marker + ')' : undefined} />
      {drawn >= 1 ? <path d={path} pathLength={1} stroke="#faffd8" strokeWidth={11}
        strokeDasharray="0.012 1.1" strokeDashoffset={-travel} /> : null}
    </g>
  </svg>
);
```

## ScannerTelemetryHUD

Use visible corner brackets and a beam clipped to the region. Repeat the sweep during a sustained scanning beat, with a short pause between passes. Attach the scanner to the fitted photo or tracked video coordinates. If a subject leaves, clear the box and show a searching state until the next visible target.

```tsx
const cycle = ((frame - startFrame) / fps) % 2.35;
const beamY = 5 + (bounds.height - 10) * Math.min(cycle / 1.48, 1);
const beamOpacity = interpolate(cycle, [0, 0.12, 1.27, 1.48], [0, 1, 1, 0],
  {extrapolateRight: 'clamp'});

return (
  <div style={{
    position: 'absolute', left: bounds.x, top: bounds.y,
    width: bounds.width, height: bounds.height, overflow: 'hidden',
  }}>
    <div style={{
      position: 'absolute', top: beamY, left: 0, right: 0, height: 6,
      background: '#ebffad', opacity: beamOpacity, boxShadow: '0 0 17px 5px #d5f27fb0',
    }} />
  </div>
);
```

Place the telemetry card in a quiet upper corner and use a short arrow to connect the sensing region to the card when the narration discusses processing. Show the sensor, object class, confidence if known, and coordinates with their units. Use coordinates from the annotation or detector and name the relevant space, such as source pixels. Label any simulated readout prominently as a demo next to the value or on the card. Report real confidence only when it comes from an actual detector.

## ProcessFlowchart

Keep the stages concise and visible when the explanation begins. Choose the current step from a chronological list of narration cues. Animate the connector on entry to a new stage and differentiate the active stage with a solid fill and high-contrast type. Support revisiting earlier stages when the narration describes a feedback loop. Keep the diagram separate from the subtitle area.

```tsx
const phase = cues.reduce((current, cue) =>
  sceneFrame >= Math.round(cue.second * fps) ? cue : current, cues[0]);
const arrowProgress = interpolate(sceneFrame - Math.round(phase.second * fps),
  [0, 15], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
```
