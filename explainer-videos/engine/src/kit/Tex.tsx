// Maths typeset with KaTeX and placed in frame pixels. It is HTML, so place it next to an <Svg>, never within one.
// Words in a formula are translated like any string: `\\text{${t({en: 'mass', 'pt-BR': 'massa'})}}`.
import React from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import { useCurrentFrame } from 'remotion';
import { prog } from './anim';
import { useTheme } from './theme';

const html = (tex: string, display: boolean): string => katex.renderToString(tex, { displayMode: display, throwOnError: true });

/** An inline formula whose left edge, middle or right edge (anchor) sits at x, vertically centred on y. */
export const Tex: React.FC<{
  tex: string; x: number; y: number; size?: number; color?: string; opacity?: number; anchor?: 'start' | 'middle' | 'end';
}> = ({ tex, x, y, size, color, opacity = 1, anchor = 'start' }) => {
  const th = useTheme();
  const tx = anchor === 'middle' ? '-50%' : anchor === 'end' ? '-100%' : '0';
  return (
    <div style={{ position: 'absolute', left: x, top: y, transform: `translate(${tx}, -50%)`, fontSize: size ?? th.size.big,
      color: color ?? th.foreground, opacity, whiteSpace: 'nowrap' }} dangerouslySetInnerHTML={{ __html: html(tex, false) }} />
  );
};

/** A displayed formula centred on (x, y) that fades and rises in at `from` (and out at `to`, when given). */
export const Formula: React.FC<{ tex: string; x?: number; y: number; from: number; to?: number; size?: number; color?: string }> = ({
  tex, x = 960, y, from, to, size, color }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = Math.min(prog(f, from, 16), to === undefined ? 1 : 1 - prog(f, to - 12, 12));
  if (o <= 0) return null;
  return (
    <div style={{ position: 'absolute', left: x, top: y + (1 - prog(f, from, 18)) * 16, transform: 'translate(-50%, -50%)',
      fontSize: size ?? th.size.head, color: color ?? th.foreground, opacity: o, whiteSpace: 'nowrap' }}
      dangerouslySetInnerHTML={{ __html: html(tex, true) }} />
  );
};
