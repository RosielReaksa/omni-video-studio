# 3D Characters, Articulated IK, and Impact Shaders in Remotion

Remotion can seek directly to any frame and render frames in parallel. Derive poses, lips, lighting, and camera moves strictly from `useCurrentFrame()` and `fps` relative to the scene sequence. Avoid wrapping a Three Fiber mesh in a DOM node. Use `layout="none"` when placing a `Sequence` inside `ThreeCanvas`.

## Rigged GLB presenter

Use an authorized local GLB, ideally with embedded textures and a compatible animation clip. Mount this component inside a `ThreeCanvas`. Skeleton cloning keeps poses isolated when two scenes use the same cached model. Adjust scale and camera composition after inspecting the asset.

```tsx
import {useLayoutEffect, useMemo} from 'react';
import {useGLTF} from '@react-three/drei';
import {staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {AnimationMixer} from 'three';
import {clone} from 'three/addons/utils/SkeletonUtils.js';

export const RiggedPresenter = ({glbPath, clipIndex = 0}: {
  glbPath: string;
  clipIndex?: number;
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {scene, animations} = useGLTF(staticFile(glbPath));
  const model = useMemo(() => clone(scene), [scene]);
  const mixer = useMemo(() => new AnimationMixer(model), [model]);
  const clip = animations[clipIndex] ?? animations[0];

  useLayoutEffect(() => {
    if (!clip) return;
    mixer.clipAction(clip).reset().play();
    return () => { mixer.uncacheClip(clip); };
  }, [clip, mixer]);

  useLayoutEffect(() => {
    const length = clip?.duration ?? 0;
    if (length > 0) mixer.setTime((frame / fps) % length);
  }, [clip, fps, frame, mixer]);

  return <primitive object={model} position={[0, -1, 0]} />;
};
```

## Procedural fallback and stage

Use a procedural geometry presenter when no GLB is available. Pass audio loudness (`0..1`) computed from `@remotion/media-utils` (`useAudioData` + `visualizeAudio`) rather than raw `Math.sin` loops whenever a speech track is active so the mouth stays shut during pauses.

```tsx
import {Suspense} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import {RiggedPresenter} from './RiggedPresenter';

const ProceduralPresenter = ({mouthOpen}: {mouthOpen: number}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const mouth = 0.03 + mouthOpen * 0.08;
  return (
    <group position={[0, -0.2, 0]} rotation={[0, Math.sin(t * 1.4) * 0.12, 0]}>
      <mesh position={[0, -0.25, 0]}>
        <capsuleGeometry args={[0.37, 0.48, 8, 24]} />
        <meshStandardMaterial color="#275a84" />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * 0.48, -0.2, 0]} rotation={[0, 0, side * (0.3 + Math.sin(t * 3) * 0.12)]}>
          <capsuleGeometry args={[0.1, 0.46, 8, 16]} />
          <meshStandardMaterial color="#275a84" />
        </mesh>
      ))}
      <mesh position={[0, 0.51, 0]}>
        <sphereGeometry args={[0.37, 32, 24]} />
        <meshStandardMaterial color="#e8b994" />
      </mesh>
      {[-0.12, 0.12].map((x) => (
        <mesh key={x} position={[x, 0.58, 0.34]}>
          <sphereGeometry args={[0.031, 16, 12]} />
          <meshStandardMaterial color="#1f2630" />
        </mesh>
      ))}
      <mesh position={[0, 0.42, 0.356]} scale={[0.11, mouth, 0.025]}>
        <sphereGeometry args={[1, 16, 12]} />
        <meshStandardMaterial color="#522b36" />
      </mesh>
    </group>
  );
};
```

## Articulated 3D Cartoon Rig (`17-Joint` + Analytical 2-Bone IK)

For stylized 3D action explainers ("could X stop Y?", crash tests, gesture interactions), build a hierarchical joint skeleton instead of unlinked capsules:

- **Joint Chain:** `pelvis` (root @ `y = 0.95`) $\to$ `spine` $\to$ `chest` (`y = 0.2`) $\to$ `neck` (`y = 0.36`) $\to$ `head` + hinged `jaw` (`y = 0.06`), plus `lSh`/`lEl`/`lWr` and `rSh`/`rEl`/`rWr`, and `lHip`/`lKn`/`lAn` and `rHip`/`rKn`/`rAn`. Use `'YXZ'` Euler rotation order cleanly and apply `pelvis.position.y = 0.95 + drop` for crouch/recoil.
- **Contoured Lathe Torso:** Sample a vertical radius table (`KEYS: [height, radius]`) into `THREE.LatheGeometry(pts, 48)` scaled ellipsoidally (`sx = 1.13, sz = 0.66`) so vests, shirts, or armor shells conform organically without clipping.
- **Pose Blending & Expression Sync:** Define key poses as partial joint maps `{chest: [rx, ry, rz], ...}` and interpolate them linearly (`lerpPose(a, b, easedT)`). Drive `jaw.rotation.x`, brow height/tilt, and eyelid pitch from audio energy `v` (`0..1`).
- **2-Bone Analytical Arm IK (`ikArm`):** When a hand must hold a prop or touch a surface precisely regardless of spine twist, compute the shoulder-to-target law-of-cosines triangle in world space:

```ts
import * as THREE from 'three';

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _pq = new THREE.Quaternion();
const _x = new THREE.Vector3(), _y = new THREE.Vector3(), _z = new THREE.Vector3();

export function aimNegY(group: THREE.Object3D, dir: THREE.Vector3, hint: THREE.Vector3) {
  _y.copy(dir).normalize().negate();
  _z.copy(hint).addScaledVector(_y, -hint.dot(_y));
  if (_z.lengthSq() < 1e-8) _z.set(0, 0, 1).addScaledVector(_y, -_y.z);
  _z.normalize();
  _x.crossVectors(_y, _z).normalize();
  _m.makeBasis(_x, _y, _z);
  _q.setFromRotationMatrix(_m);
  group.parent!.getWorldQuaternion(_pq);
  group.quaternion.copy(_pq.invert().multiply(_q));
  group.updateMatrixWorld(true);
}

/** Position upper arm (a) & forearm (b) so wrist hits world target while elbow aims toward pole. */
export function ikArm(
  sh: THREE.Object3D, el: THREE.Object3D, wr: THREE.Object3D,
  root: THREE.Object3D, target: THREE.Vector3, pole: THREE.Vector3, hint: THREE.Vector3,
  a = 0.30, b = 0.335,
) {
  root.updateMatrixWorld(true);
  const S = sh.getWorldPosition(new THREE.Vector3());
  const D = target.clone().sub(S);
  const d = Math.min(Math.max(D.length(), 1e-3), a + b - 1e-3);
  const dir = D.normalize();
  const cosA = Math.min(1, Math.max(-1, (a * a + d * d - b * b) / (2 * a * d)));
  const sinA = Math.sqrt(1 - cosA * cosA);
  const p = pole.clone().sub(S);
  p.addScaledVector(dir, -p.dot(dir)).normalize();
  const E = S.clone().addScaledVector(dir, a * cosA).addScaledVector(p, a * sinA);
  aimNegY(sh, E.clone().sub(S), hint);
  aimNegY(el, S.clone().addScaledVector(dir, d).sub(E), hint);
  wr.rotation.set(0, 0, 0);
  wr.updateMatrixWorld(true);
}
```

## Slow-Motion Impact Physics & Shader Effects

- **Impact Force Ripple (`rippleOverlay` GLSL):** Clone the impacted mesh's geometry with an additive/transparent `ShaderMaterial` (`polygonOffset: true, polygonOffsetFactor: -2, depthWrite: false`). Pass `uCenter` (hit point in local coordinates), `uRadius` (expanding wavefront), `uAmp`, and `uTime`. Render high-frequency concentric shockwave rings (`pow(0.5 + 0.5 * sin(d * uRings - uTime * 9.0), 7.0)`) modulated by 3D value noise so forces visibly propagate across armor, shields, or vehicle panels.
- **Deterministic Sparks & Tracers:** Pre-compute particle velocities & lifetimes from a **seeded PRNG** (`sparks(count, {seed})`), then update `pos[i] = v * t + 0.5 * g * t * t` cleanly inside `useCurrentFrame()`—never accumulate velocity frame-to-frame in mutable React state, because Remotion renders frames out of order. Pair high-speed projectiles with glowing cylinder `streak(a, b)` tracers and brief slow-motion time dilation curves before impact snaps.
- **Studio Lighting & Grade:** Use procedural environment reflections (`PMREMGenerator` over synthetic key/rim softbox panels) with `ACESFilmicToneMapping`, subtle depth-of-field bokeh on macro close-ups, restrained bloom (`toneMapped: false` on sparks), and `ShadowMaterial` contact shadows under feet and props.

## Studio Environment Notes

Choose the procedural presenter up front for a missing or invalid asset. Suspense is for loading, so use a render error boundary if runtime asset failures must fall back automatically. Use local textures and light rigs for reproducible offline rendering. Pass `chromiumOptions: {gl: 'angle'}` when using Remotion's Node renderer, or set `Config.setChromiumOpenGlRenderer('angle')` in `remotion.config.ts` when rendering via CLI.

Preview the first visible frame, a frame in the middle of the animation, and a seek directly to the last visible frame. Check framing, rig placement, lighting, and a silent mouth on narration pauses.
