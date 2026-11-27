# Audio-Synced Talking Character Presenters (Solo, Dual-Host, & 2D Cartoon Rigs)

Use this reference for on-camera dialogue or a speaking character. Drive mouth movement from the character's audio with `@remotion/media-utils` (`useAudioData` and `visualizeAudio`). For an off-screen narrator, use the rig for purposeful actions and reactions.

## Install Dependency
```bash
npm i @remotion/media-utils@4.0.546
```

Replace the example version with the exact Remotion version already installed in the project.

## Pattern 1: Expressive Solo or Dual-Host SVG Presenter (`src/components/TalkingPresenter.tsx`)

Supports real-time audio lip-sync, automatic eye blinking (~3.5s cycle), idle breathing bob, speaking head nod & arm gestures, gender/wardrobe variants (`"male" | "female"`), emotion presets (`"neutral" | "excited" | "shocked" | "serious"`), and active-speaker badge glow (`isSpeaking`).

For two hosts, stage the speakers where both faces and the action fit. Use positions, expressions, and clothes that match the shot. The left and right positions below are examples.

- For a combined recording, use full-length speaker stems starting at frame zero. Pass each presenter its own stem. Play the master audio once in the composition. Use the stems only for mouth movement.
- `useCurrentFrame()` is local inside a Remotion `Sequence`. Add the enclosing sequence's composition offset when analyzing a full-length stem or master. For an individual scene's audio file that starts with that scene, use the local frame. Keep the listening mouth closed outside its cues.
- Keep captions clear of both faces. Use a speaker name only where the active speaker would otherwise be ambiguous.

```tsx
import React from 'react';
import { staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { useAudioData, visualizeAudio } from '@remotion/media-utils';

export type CharacterMood = 'neutral' | 'excited' | 'shocked' | 'serious';
export type CharacterVariant = 'male' | 'female';

interface TalkingPresenterProps {
  audioSrc: string;           // e.g. "audio/full_audio.wav" or isolated speaker stem
  audioOffsetFrames?: number; // Frame offset inside Sequence
  mood?: CharacterMood;
  variant?: CharacterVariant;
  position?: 'left' | 'right' | 'center';
  scale?: number;
  shirtColor?: string;
  skinColor?: string;
  label?: string;
  isSpeaking?: boolean;
}

export const TalkingPresenter: React.FC<TalkingPresenterProps> = ({
  audioSrc,
  audioOffsetFrames = 0,
  mood = 'neutral',
  variant = 'male',
  position = 'left',
  scale = 1,
  shirtColor = variant === 'male' ? '#1E293B' : '#0D9488',
  skinColor = '#F1C27D',
  label,
  isSpeaking,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const audioData = useAudioData(staticFile(audioSrc));

  let mouthOpen = 0;
  if (audioData && isSpeaking !== false) {
    const visualization = visualizeAudio({
      fps,
      frame: Math.max(0, frame + audioOffsetFrames),
      audioData,
      numberOfSamples: 16,
    });
    const avgEnergy =
      visualization.slice(0, 8).reduce((sum, val) => sum + val, 0) / 8;
    mouthOpen = Math.min(1, Math.max(0, (avgEnergy - 0.01) * 6.8));
  }

  const activeTalking = isSpeaking !== undefined ? isSpeaking : mouthOpen > 0.12;
  const blinkCycle = frame % Math.round(fps * 3.5);
  const isBlinking = blinkCycle >= 0 && blinkCycle <= 4;

  const idleBob = Math.sin(frame * 0.12) * 5;
  const speakTilt = (mouthOpen - 0.08) * Math.sin(frame * 0.45) * 5;
  const armWave = Math.sin(frame * 0.18) * (activeTalking ? 15 : 3);

  const posStyle: React.CSSProperties =
    position === 'left'
      ? { left: 40, bottom: 80 }
      : position === 'right'
        ? { right: 40, bottom: 80 }
        : { left: '50%', bottom: 80, marginLeft: -160 };

  const browOffset = mood === 'shocked' ? -9 : mood === 'serious' ? 6 : 0;
  const browAngle = mood === 'serious' ? 14 : mood === 'excited' ? -9 : 0;
  const accentColor = variant === 'male' ? '#38bdf8' : '#f43f5e';

  return (
    <div
      style={{
        position: 'absolute',
        ...posStyle,
        width: 320,
        height: 390,
        transform: `scale(${scale}) translateY(${idleBob}px)`,
        transformOrigin: 'bottom center',
        pointerEvents: 'none',
        zIndex: 55,
        filter: activeTalking
          ? `drop-shadow(0 0 24px ${accentColor}88) drop-shadow(0 16px 26px rgba(0,0,0,0.65))`
          : 'drop-shadow(0 14px 24px rgba(0,0,0,0.55))',
      }}
    >
      <svg viewBox="0 0 320 390" width="320" height="390">
        {variant === 'female' && (
          <path
            d="M 80 130 C 65 200 68 280 82 320 C 105 325 115 280 108 230 C 98 180 95 140 105 110 Z
               M 240 130 C 255 200 252 280 238 320 C 215 325 205 280 212 230 C 222 180 225 140 215 110 Z"
            fill="#1E293B"
          />
        )}
        <path
          d="M 75 380 Q 80 245 160 245 Q 240 245 245 380 Z"
          fill={shirtColor}
          stroke="#0F172A"
          strokeWidth="6"
        />
        {variant === 'male' ? (
          <>
            <polygon points="145,245 175,245 160,295" fill="#F8FAFC" />
            <polygon points="154,265 166,265 162,320 158,320" fill="#FACC15" />
          </>
        ) : (
          <>
            <path d="M 130 245 Q 160 295 190 245 Z" fill="#F8FAFC" />
            <circle cx="160" cy="272" r="5" fill="#FDE047" stroke="#0F172A" strokeWidth="2" />
          </>
        )}

        <g transform={`rotate(${armWave} ${position === 'right' ? 90 : 230} 290)`}>
          <path
            d={position === 'right' ? 'M 95 280 Q 45 260 35 210' : 'M 225 280 Q 275 260 285 210'}
            fill="none"
            stroke={shirtColor}
            strokeWidth="26"
            strokeLinecap="round"
          />
          <circle
            cx={position === 'right' ? 35 : 285}
            cy={205}
            r={18}
            fill={skinColor}
            stroke="#0F172A"
            strokeWidth="4"
          />
        </g>

        <rect x="142" y="210" width="36" height="42" rx="12" fill={skinColor} />

        <g transform={`rotate(${speakTilt} 160 170)`}>
          <ellipse cx="160" cy="145" rx="68" ry="76" fill={skinColor} stroke="#0F172A" strokeWidth="6" />
          {variant === 'male' ? (
            <path
              d="M 92 135 Q 92 60 160 58 Q 228 60 228 135 Q 205 95 160 95 Q 115 95 92 135 Z"
              fill="#1E293B"
              stroke="#0F172A"
              strokeWidth="5"
            />
          ) : (
            <path
              d="M 88 150 Q 82 52 160 52 Q 238 52 232 150 Q 212 90 160 88 Q 108 90 88 150 Z"
              fill="#1E293B"
              stroke="#0F172A"
              strokeWidth="5"
            />
          )}
          <line
            x1="120" y1={118 + browOffset}
            x2="146" y2={118 + browOffset + browAngle * 0.4}
            stroke="#0F172A" strokeWidth="6" strokeLinecap="round"
          />
          <line
            x1="174" y1={118 + browOffset + browAngle * 0.4}
            x2="200" y2={118 + browOffset}
            stroke="#0F172A" strokeWidth="6" strokeLinecap="round"
          />
          {isBlinking ? (
            <>
              <line x1="126" y1="138" x2="144" y2="138" stroke="#0F172A" strokeWidth="5" strokeLinecap="round" />
              <line x1="176" y1="138" x2="194" y2="138" stroke="#0F172A" strokeWidth="5" strokeLinecap="round" />
            </>
          ) : (
            <>
              <circle cx="135" cy="138" r="8" fill="#0F172A" />
              <circle cx="138" cy="135" r="2.5" fill="#FFFFFF" />
              <circle cx="185" cy="138" r="8" fill="#0F172A" />
              <circle cx="188" cy="135" r="2.5" fill="#FFFFFF" />
            </>
          )}
          <ellipse
            cx="160" cy="182"
            rx={15 + mouthOpen * 9}
            ry={3 + mouthOpen * 20}
            fill="#7F1D1D"
            stroke="#0F172A"
            strokeWidth="4"
          />
          {mouthOpen > 0.32 && (
            <ellipse cx="160" cy={190 + mouthOpen * 4} rx="9" ry="5" fill="#F87171" />
          )}
        </g>
      </svg>

      {label && (
        <div
          style={{
            position: 'absolute',
            bottom: 4,
            left: '50%',
            transform: 'translateX(-50%)',
            background: activeTalking ? 'rgba(15, 23, 42, 0.98)' : 'rgba(15, 23, 42, 0.88)',
            border: activeTalking ? `2px solid ${accentColor}` : '2px solid rgba(255, 255, 255, 0.2)',
            borderRadius: 8,
            padding: '5px 14px',
            color: '#FFFFFF',
            fontSize: 19,
            fontWeight: 800,
            fontFamily: "'Noto Sans Khmer', sans-serif",
            whiteSpace: 'nowrap',
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}
        >
          {activeTalking && (
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: '50%',
                background: accentColor,
                display: 'inline-block',
              }}
            />
          )}
          <span>{label}</span>
        </div>
      )}
    </div>
  );
};
```

---

## Pattern 2: Full-Body 2D Stick-Figure / Cartoon IK Rig (`stick-figure` style)

When building playful full-body cartoon/stick-figure stories where characters walk, jump, squash-and-stretch, hold objects, or react dramatically across a painted world:

- **2-Bone Analytical 2D IK (`ik2D`):** Solve upper-limb and elbow/knee angles directly in SVG or `<canvas>` coordinates so a hand locks accurately onto moving props or controls without drifting:

```ts
export function ik2D(
  side: -1 | 1, sx: number, sy: number, tx: number, ty: number,
  l1: number, l2: number, bend: -1 | 1 = 1,
): [number, number] {
  const vx = tx - sx, vy = ty - sy;
  const maxD = (l1 + l2) * 0.999;
  const d = Math.min(Math.max(Math.hypot(vx, vy), Math.abs(l1 - l2) + 1e-4), maxD);
  const at = Math.atan2(side * vx, vy);
  const al = Math.acos(Math.min(1, Math.max(-1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))));
  const be = Math.acos(Math.min(1, Math.max(-1, (l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2))));
  return [at + bend * al, -bend * (Math.PI - be)];
}
```

- **Discrete Cartoon Face Vocabulary:** Drive crisp vector states instead of muddy interpolation between incompatible curves:
  - **Eyes:** `'normal' | 'wide' | 'squint' | 'happy' | 'spiral' | 'x' | 'smug' | 'half'`
  - **Mouth:** `'smile' | 'flat' | 'frown' | 'smirk' | 'o' | 'grin' | 'teeth'` (or smooth `0..1` audio lip-sync during spoken dialogue).
- **Polish Touches:** Add grounding elliptic contact shadows (`rgba(40,20,30,0.22)`), heavy ink outlines (`#221c22`), clipped 1-side cel shading, squash-and-stretch on landings (`squash: 0.85 -> 1.05 -> 1.0`), and comic accents (`burst` stars, `puff` dust clouds, `sparkle` glints, and `sweat` drops).
