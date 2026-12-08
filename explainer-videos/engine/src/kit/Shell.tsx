// Scene: the background and the fades in and out at its ends. Also small SVG helpers for text and arrows.
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { prog, span } from './anim';
import { H, W, useTheme } from './theme';
import { sceneDur } from './timeline';

/** An SVG the size of the frame, for lines, shapes and <Txt>. */
export const Svg: React.FC<{ children: React.ReactNode; style?: React.CSSProperties }> = ({ children, style }) => (
  <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ position: 'absolute', left: 0, top: 0, ...style }}>
    {children}
  </svg>
);

/** One scene, on the theme's background, fading up from it and back down into it. */
export const Scene: React.FC<{
  id: number;
  fadeIn?: number; // length of the opening fade in frames; 0 starts the scene at full opacity
  fadeOut?: number;
  children?: React.ReactNode;
}> = ({ id, fadeIn = 12, fadeOut = 12, children }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const dur = sceneDur(id);
  const o = Math.min(fadeIn ? prog(f, 0, fadeIn) : 1, fadeOut ? 1 - prog(f, dur - fadeOut, fadeOut) : 1);
  return (
    <AbsoluteFill style={{ background: th.background, fontFamily: th.font, color: th.foreground }}>
      <AbsoluteFill style={{ opacity: o }}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/** SVG text. Use inside <Svg>. */
export const Txt: React.FC<{
  x: number; y: number; children: React.ReactNode; size?: number; color?: string; anchor?: 'start' | 'middle' | 'end';
  weight?: number; opacity?: number; italic?: boolean; mono?: boolean;
}> = ({ x, y, children, size, color, anchor = 'start', weight = 500, opacity = 1, italic, mono }) => {
  const th = useTheme();
  return (
    <text x={x} y={y} fontFamily={mono ? th.mono : th.font} fontSize={size ?? th.size.body} fontWeight={weight}
      fill={color ?? th.foreground} textAnchor={anchor} opacity={opacity} fontStyle={italic ? 'italic' : undefined}>
      {children}
    </text>
  );
};

/** A caption bar at the foot of the frame (a credit, a name) from `from` to `to`. */
export const LowerThird: React.FC<{ text: string; from: number; to: number; x?: number }> = ({ text, from, to, x }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, from, to);
  if (o <= 0) return null;
  return (
    <div
      style={{
        position: 'absolute', left: x ?? th.stage.x, bottom: 44, opacity: o,
        transform: `translateY(${(1 - prog(f, from, 14)) * 16}px)`, padding: '10px 26px',
        borderLeft: `6px solid ${th.dim}`, background: th.panel, fontFamily: th.font, fontSize: th.size.body,
        fontWeight: 500, color: th.foreground, borderRadius: 6,
      }}
    >
      {text}
    </div>
  );
};

/** A straight arrow. Use inside <Svg>. */
export const Arrow: React.FC<{
  x1: number; y1: number; x2: number; y2: number; color?: string; width?: number; head?: number; opacity?: number; dash?: string;
}> = ({ x1, y1, x2, y2, color, width = 5, head = 18, opacity = 1, dash }) => {
  const th = useTheme();
  const a = Math.atan2(y2 - y1, x2 - x1);
  if (Math.hypot(x2 - x1, y2 - y1) < 1) return null;
  const c = color ?? th.foreground;
  const hx = x2 - Math.cos(a) * head * 0.9, hy = y2 - Math.sin(a) * head * 0.9;
  const p = (da: number) => `${x2 - Math.cos(a + da) * head},${y2 - Math.sin(a + da) * head}`;
  return (
    <g opacity={opacity}>
      <line x1={x1} y1={y1} x2={hx} y2={hy} stroke={c} strokeWidth={width} strokeLinecap="round" strokeDasharray={dash} />
      <polygon points={`${x2},${y2} ${p(0.45)} ${p(-0.45)}`} fill={c} />
    </g>
  );
};
