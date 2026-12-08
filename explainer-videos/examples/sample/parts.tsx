// Parts shared by this video's scenes. The kit's own parts come from '@ev/kit'.
import React from 'react';
import { useCurrentFrame } from 'remotion';
import { span, useTheme } from '@ev/kit';

/** The colours of light, the same as the Blender shot's materials (blender/slab.py). */
export const LIGHT = {
  violet: '#8a5cf0',
  blue: '#4f8fe8',
  green: '#5cc47a',
  yellow: '#f2d14b',
  red: '#e5533d',
  warm: '#ffd08a',
  sky: '#6fa8ec',
};

/** A sine wave of `cycles` periods drawn from x to x + w around the line y, revealed from the left as `t` goes 0 → 1. */
export const wavePath = (x: number, y: number, w: number, amp: number, cycles: number, t = 1): string => {
  const n = 240;
  const pts: string[] = [];
  for (let i = 0; i <= n * t; i++) {
    const u = i / n;
    pts.push(`${(x + u * w).toFixed(1)},${(y - amp * Math.sin(u * cycles * 2 * Math.PI)).toFixed(1)}`);
  }
  return pts.length > 1 ? `M ${pts.join(' L ')}` : '';
};

/** A dark rounded panel behind a diagram, fading in at `from` and out at `to`. */
export const Panel: React.FC<{ x: number; y: number; w: number; h: number; from: number; to: number; children?: React.ReactNode }> = ({
  x, y, w, h, from, to, children }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, from, to, 14);
  if (o <= 0) return null;
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: w, height: h, opacity: o, background: th.panel,
      borderRadius: 18, boxShadow: '0 20px 70px rgba(0,0,0,0.55)', overflow: 'hidden' }}>
      {children}
    </div>
  );
};
