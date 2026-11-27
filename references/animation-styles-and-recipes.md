# Animation Styles, Motion Recipes, and Shader Patterns

Choose the visual grammar that fits the story and aspect ratio (`1920×1080` horizontal explainer or `1080×1920` vertical Reel/Short). Drive every value deterministically from `useCurrentFrame()` and `fps` so parallel Remotion workers produce identical frames.

---

## Deterministic Motion Helpers (`src/lib/anim.ts`)

```ts
import {Easing} from 'remotion';

export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const inv = (a: number, b: number, v: number) => clamp((v - a) / (b - a));

/** Seeded PRNG (deterministic across parallel frame renders). */
export function rng(seed: number) {
  let s = seed >>> 0 || 1;
  return () => {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    return ((s >>> 0) % 100000) / 100000;
  };
}

export type Keyframe<T extends number | number[]> = [
  timeSec: number,
  value: T,
  easing?: (t: number) => number,
];

/** Piecewise keyframe evaluator matching per-segment easing. */
export function kf<T extends number | number[]>(
  t: number,
  keys: readonly Keyframe<T>[],
  fallbackEase = Easing.inOut(Easing.cubic),
): T {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 0; i < keys.length - 1; i++) {
    const [t0, v0] = keys[i];
    const [t1, v1, segEase] = keys[i + 1];
    if (t <= t1) {
      const e = (segEase ?? fallbackEase)(inv(t0, t1, t));
      if (Array.isArray(v0) && Array.isArray(v1)) {
        return v0.map((x, j) => lerp(x, v1[j], e)) as T;
      }
      return lerp(v0 as number, v1 as number, e) as T;
    }
  }
  return keys[keys.length - 1][1];
}

/** Multi-harmonic camera / impact shake (pixels or world units). */
export function shake(t: number, amp = 1, freq = 1, seed = 0): [number, number] {
  return [
    amp * (Math.sin(t * 13.1 * freq + seed) * 0.6 + Math.sin(t * 7.3 * freq + 1.3 + seed) * 0.4),
    amp * (Math.sin(t * 11.7 * freq + 2.1 + seed) * 0.6 + Math.sin(t * 5.9 * freq + 0.4 + seed) * 0.4),
  ];
}
```

---

## Flat-vector science (`flat-vector`, previously `kurzgesagt`)

Use original illustrations for planetary scales, biology, space, and scientific comparisons. Give the episode its own shapes, characters, and palette.

- **Palette & Atmosphere:** Deep vertical indigo space gradient (`#140c3f` $\to$ `#0c0830` $\to$ `#26103f`), soft radial purple haze (`#3a1f86` @ 0.45), seeded static/twinkling dot stars + 4-point sparkle stars (`M x,y-s Q x,y x+s,y ...`).
- **One Consistent Light Side:** Clip each spherical planet/cell with an SVG `<clipPath>`, fill its base band/blotch texture, overlay a crescent night-side ellipse shifted left (`#1c1653`, opacity ~0.78), add a small blurred top-right specular circle (`opacity: 0.16`), and a soft blurred outer halo (`r * 1.12`). For ringed bodies, split back ring arc behind the body and front ring arc in front.
- **Choreography:** Alternate parts sliding in from left/right with slight overshoot (`Easing.out(Easing.back(1.25))`), pop bright rounded label pills (`Scale: 0 -> 1`), and finish the payoff with a crisp measurement bracket + hero punchline pill.

---

## Style 2: Self-Drawing Data Graph (`graph`)

Minimalist high-contrast growth charts and numerical trends (black-on-white `#fff`/`#000` or inverted).

- **Smooth Curve Path:** Draw from verified `[x, y]` data. Use a linear or shape-preserving interpolation that respects the actual trend. Derive the on-screen counter from the data position and label schematic values as illustrative.
- **Tip Tracking & Live Counter:** Measure total SVG path length (`L`) or precompute cumulative segment samples in React, animate `strokeDashoffset: L * (1 - p)`, position the cursor ring & halo at `(pt.x, pt.y)`, and format the giant `tabular-nums` counter (`fontVariantNumeric: 'tabular-nums'`) scaled proportionally to `final / lastValue`.
- **Payoff:** When `p === 1`, expand and fade a subtle outer halo (`r: 13 -> 60`) and drop a vertical dashed rule (`strokeDasharray="3 9"`) down to the baseline axis. Never add bloated marketing badges ("83x growth!")—keep labels as plain nouns.

---

## Style 3: 3D Exploded Teardown (`breakdown`)

Hardware teardowns, architecture stacks, or layered component explainers in `<ThreeCanvas>`.

- **Rounded Layered Slabs:** Build parts from beveled 2D `THREE.Shape` paths (`ExtrudeGeometry` with `bevelEnabled: true`) rotated onto XZ and staggered cleanly along Y (`Y0 -> Y1` in top-down stagger `ORDER`). Paint PCB traces, battery labels, or displays onto offscreen HTML5 canvases as `CanvasTexture`s with `SRGBColorSpace`.
- **World-to-Screen Leader Lines:** In the same frame update after turntable rotation (`camera.updateMatrixWorld()`), project each part's `[x, y, z]` anchor point to screen pixels (`[(v.x + 1) / 2 * width, (1 - v.y) / 2 * height]`). Draw a 2-segment SVG elbow (`anchor -> midX,labelY -> labelX,labelY`) into a dedicated right-hand label column.
- **Anti-Collision Spacing Pass:** Sort target anchors by projected Y and enforce a minimum vertical `GAP` (`Math.max(y, prev + GAP)`) clamped inside the safe region so labels stay ordered `01..06` and never overlap.

---

## Style 4: 3D Architectural Map Route (`map-route`)

Location journeys, logistics flows, commute visualizations, and regional coverage maps.

- **Procedural City Stage:** Generate clean matte white/off-white building blocks on a square street grid (`seeded PRNG` excluding street lanes), accented by flat green parks and a winding blue river plane under soft directional sunlight + shadows.
- **Self-Drawing Waypoint Route:** Grow the colored route ribbon/tube smoothly between `[x, z]` street intersections while a smooth-damped camera rides slightly behind/above the active leading dot (`target = lerp(camTarget, headPos)`).
- **Destination Arrival:** Drop a red 3D pin from above with `Easing.bounce` / `back.out`, count down an inline floating ETA badge (`9 min` $\to$ `Arrived`), and reveal a compact destination card inside the safe frame without covering the pin.

---

## Monochrome line art and branching trees (`minimalistic-graphics`)

Reflective aphorisms, habits, decision trees, compounding metaphors, and quiet thesis statements.

- **Discipline:** Pure `#000` background with `#fff` hairline strokes (`1.5–2.5 px`) or inverted `#fff` / `#000`. One moving solid white dot (`r ~ 8 px`) plus at most one short, lowercase punchline (`fontWeight: 400–500`, ending with `.`, zero emojis, zero neon gradients).
- **Motifs:** Either rising wireframe steps with a parabolic hopping dot that gains a drawing circular orbit + subtle spark drift at the peak, or a seeded binary hairline tree (`depth: 6..10`) bifurcating smoothly up the frame whose crown tips ignite with a single concentric pulse ring.

---

## Retro low-poly and voxel builds (`low-poly` / `voxel`)

- **PS1 Low-Poly Retro Look:** Render `<ThreeCanvas>` (or WebGL target) at chunky resolution (`360×640` or `640×360`) and scale up 3x with `imageRendering: 'pixelated'`. In vertex shader (`onBeforeCompile`), snap clip-space vertices to a grid (`floor(pos * res) / res`), quantize color channels + apply 4×4 Bayer dithering in fragment shader, and paint 16–64px `NearestFilter` textures.
- **Voxel Block-by-Block Assembly:** Sort blocks cleanly (`foundation -> walls -> roof -> focal finale`), driving each block's `y` drop offset + overshoot scale purely from `frame / fps - block.dropSec` (stateless!). Generate crisp `16×16` procedural pixel textures in code (`NearestFilter`, `magFilter = NearestFilter`) and trigger warm window glow + rising square smoke puffs when the final block lands.
