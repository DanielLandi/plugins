// Ready-made pieces for explainers: captions, tags, stamps, narration text lit word by word, framed and full-frame
// pictures, cut-outs, title cards, glows and a thumbnail. Pieces specific to one video belong in its parts.tsx.
import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { lin, mix, prog, span } from './anim';
import { norm } from './phrases';
import { H, W, useTheme } from './theme';
import { sceneT } from './timeline';

/** A file in the video's _source folder (images/, generated/, ...), or a URL as it is. */
export const img = (path: string): string => (/^(https?:|data:)/.test(path) ? path : staticFile(path));

/** Text that drifts up into place as it fades in at `from`, and fades away by `to`. `font` sets any typeface (a
 *  typed page, a handwritten note); without it `mono` or `serif` pick the theme's, else the theme's body font. */
export const Say: React.FC<{
  x: number; y: number; w?: number; from: number; to: number; size?: number; color?: string;
  align?: 'left' | 'center' | 'right'; weight?: number; italic?: boolean; mono?: boolean; serif?: boolean;
  font?: string; children: React.ReactNode;
}> = ({ x, y, w, from, to, size, color, align = 'left', weight = 500, italic, mono, serif, font, children }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, from, to, 12);
  if (o <= 0) return null;
  return (
    <div style={{ position: 'absolute', left: x, top: y + (1 - prog(f, from, 16)) * 18, width: w ?? th.stage.w, opacity: o,
      fontFamily: font ?? (mono ? th.mono : serif ? th.serif : th.font), fontSize: size ?? th.size.body, fontWeight: weight,
      color: color ?? th.foreground, textAlign: align, fontStyle: italic ? 'italic' : undefined, lineHeight: 1.25 }}>
      {children}
    </div>
  );
};

/** A pill-shaped tag. */
export const Chip: React.FC<{ x: number; y: number; from: number; to: number; color?: string; size?: number; children: React.ReactNode }> = ({
  x, y, from, to, color, size, children }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, from, to, 10);
  if (o <= 0) return null;
  const c = color ?? th.dim;
  return (
    <div style={{ position: 'absolute', left: x, top: y, opacity: o, padding: '8px 20px', borderRadius: 999, border: `2px solid ${c}`,
      color: c, fontFamily: th.font, fontSize: size ?? th.size.tick + 2, fontWeight: 600, background: th.panel, whiteSpace: 'nowrap' }}>
      {children}
    </div>
  );
};

/** A boxed word that drops onto the frame at `at`, centred on (x, y). */
export const Stamp: React.FC<{ text: string; x: number; y: number; at: number; to: number; color?: string; size?: number; rot?: number }> = ({
  text, x, y, at, to, color, size = 64, rot = -8 }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, at, to, 6);
  if (o <= 0) return null;
  const c = color ?? th.accent;
  return (
    <div style={{ position: 'absolute', left: x, top: y, opacity: o * 0.92,
      transform: `translate(-50%,-50%) rotate(${rot}deg) scale(${mix(1.8, 1, prog(f, at, 8))})`, border: `5px solid ${c}`,
      color: c, padding: '4px 24px', fontFamily: th.font, fontWeight: 800, fontSize: size, letterSpacing: 6, borderRadius: 8,
      whiteSpace: 'nowrap' }}>
      {text}
    </div>
  );
};

/** The narrated words heard between `from` and `to`, each appearing as it is said. `hi` gives chosen words their
 *  own colour, ignoring case and accents: {gravity: '#4a90d9'}. `font` sets any typeface, as in Say. */
export const Spoken: React.FC<{
  id: number; from: number; to: number; x: number; y: number; w: number; size?: number; color?: string;
  hi?: Record<string, string>; serif?: boolean; font?: string; until?: number; fade?: number;
}> = ({ id, from, to, x, y, w, size = 52, color, hi = {}, serif, font, until, fade = 14 }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, from - 6, until ?? to + 60, fade);
  if (o <= 0) return null;
  const marks = Object.fromEntries(Object.entries(hi).map(([k, v]) => [norm(k).join(''), v]));
  const words = sceneT(id).words.filter((wd) => wd.f >= from && wd.f <= to);
  const base = color ?? th.foreground;
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: w, opacity: o, fontFamily: font ?? (serif ? th.serif : th.font),
      fontSize: size, lineHeight: 1.35, color: base }}>
      {words.map((wd, i) => {
        const mark = marks[norm(wd.w).join('')];
        return (
          <span key={i} style={{ opacity: prog(f, wd.f - 2, 5), color: mark ?? base, fontWeight: mark ? 700 : undefined }}>
            {wd.w}{' '}
          </span>
        );
      })}
    </div>
  );
};

/** A framed picture that zooms in gently for as long as it is shown. */
export const Photo: React.FC<{
  src: string; x: number; y: number; w: number; h: number; from: number; to: number; zoom?: [number, number];
  focus?: [number, number]; caption?: string; fade?: number; fit?: 'cover' | 'contain'; paper?: boolean;
}> = ({ src, x, y, w, h, from, to, zoom = [1.02, 1.12], focus = [50, 40], caption, fade = 14, fit = 'cover', paper }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, from, to, fade);
  if (o <= 0) return null;
  const z = mix(zoom[0], zoom[1], lin(f, from, Math.max(1, to - from)));
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: w, height: h, opacity: o }}>
      <div style={{ position: 'absolute', inset: 0, overflow: 'hidden', borderRadius: 6, background: paper ? '#f4efe4' : '#000',
        boxShadow: '0 18px 60px rgba(0,0,0,0.55)', outline: `1px solid ${th.dim}` }}>
        <Img src={img(src)} style={{ width: '100%', height: '100%', objectFit: fit, transform: `scale(${z})`,
          transformOrigin: `${focus[0]}% ${focus[1]}%` }} />
      </div>
      {caption ? (
        <div style={{ position: 'absolute', top: h + 12, left: 0, width: w, fontFamily: th.font, fontSize: th.size.tick,
          color: th.dim, textAlign: 'center' }}>{caption}</div>
      ) : null}
    </div>
  );
};

/** A picture filling the frame, moved like a camera from `from` to `to`: zoom, the point it zooms on (percent),
 *  sideways pan (pixels), a darkening layer and blur. Children use the picture's 1920×1080 coordinates and move with it. */
export const Shot: React.FC<{
  src: string; from: number; to: number; zoom?: [number, number]; focus?: [number, number]; pan?: [number, number];
  dim?: number; blur?: number; children?: React.ReactNode;
}> = ({ src, from, to, zoom = [1, 1.1], focus = [50, 50], pan = [0, 0], dim = 0, blur = 0, children }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  if (f < from - 1 || f > to + 1) return null;
  const t = Math.min(1, Math.max(0, (f - from) / Math.max(1, to - from)));
  return (
    <div style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
      <div style={{ position: 'absolute', inset: 0, transform: `translateX(${mix(pan[0], pan[1], t)}px) scale(${mix(zoom[0], zoom[1], t)})`,
        transformOrigin: `${focus[0]}% ${focus[1]}%` }}>
        <Img src={img(src)} style={{ width: W, height: H, objectFit: 'cover', filter: blur ? `blur(${blur}px)` : undefined }} />
        {children}
      </div>
      {dim ? <div style={{ position: 'absolute', inset: 0, background: th.background, opacity: dim }} /> : null}
    </div>
  );
};

/** A card with a large centred heading and, optionally, a small spaced-out line over it. */
export const Title: React.FC<{ from: number; to: number; kicker?: string; color?: string; children: React.ReactNode }> = ({
  from, to, kicker, color, children }) => {
  const f = useCurrentFrame();
  const th = useTheme();
  const o = span(f, from, to, 14);
  if (o <= 0) return null;
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'center', opacity: o, textAlign: 'center' }}>
      {kicker ? <div style={{ fontFamily: th.font, fontSize: th.size.tick + 6, letterSpacing: 8, color: th.dim,
        textTransform: 'uppercase', marginBottom: 18 }}>{kicker}</div> : null}
      <div style={{ fontFamily: th.font, fontSize: th.size.title, fontWeight: 700, color: color ?? th.foreground,
        maxWidth: th.stage.w, transform: `scale(${mix(0.96, 1, prog(f, from, 30))})` }}>{children}</div>
    </AbsoluteFill>
  );
};

/** A blurred circle of colour around (x, y). */
export const Glow: React.FC<{ x: number; y: number; r: number; opacity: number; color?: string }> = ({ x, y, r, opacity, color }) => {
  const th = useTheme();
  const c = color ?? th.accent;
  return opacity <= 0.01 ? null : (
    <div style={{ position: 'absolute', left: x - r, top: y - r, width: 2 * r, height: 2 * r, borderRadius: '50%', opacity,
      background: `radial-gradient(circle, ${c}cc 0%, ${c}44 35%, transparent 70%)` }} />
  );
};

/** An image with a transparent background (a 3D render, a cut-out) that lifts into position. */
export const Cut: React.FC<{ src: string; x: number; y: number; w: number; from: number; to: number; flip?: boolean; rot?: number; glow?: string }> = ({
  src, x, y, w, from, to, flip, rot = 0, glow }) => {
  const f = useCurrentFrame();
  const o = span(f, from, to, 12);
  if (o <= 0) return null;
  return (
    <Img src={img(src)} style={{ position: 'absolute', left: x, top: y + (1 - prog(f, from, 18)) * 30, width: w, opacity: o,
      transform: `${flip ? 'scaleX(-1) ' : ''}rotate(${rot}deg)`,
      filter: `drop-shadow(0 20px 30px rgba(0,0,0,0.6))${glow ? ` drop-shadow(0 0 24px ${glow})` : ''}` }} />
  );
};

/** A thumbnail (one frame, 1920×1080): a picture behind, a short title in front. */
export const Thumb: React.FC<{ title: string; kicker?: string; image?: string; dim?: number; children?: React.ReactNode }> = ({
  title, kicker, image, dim = 0.35, children }) => {
  const th = useTheme();
  return (
    <AbsoluteFill style={{ background: th.background }}>
      {image ? <Img src={img(image)} style={{ width: W, height: H, objectFit: 'cover' }} /> : null}
      {image && dim ? <AbsoluteFill style={{ background: th.background, opacity: dim }} /> : null}
      {children}
      <AbsoluteFill style={{ justifyContent: 'flex-end', padding: `${th.stage.y}px ${th.stage.x}px` }}>
        {kicker ? <div style={{ fontFamily: th.font, fontSize: th.size.head, fontWeight: 600, color: th.accent }}>{kicker}</div> : null}
        <div style={{ fontFamily: th.font, fontSize: 150, lineHeight: 1.02, fontWeight: 800, color: th.foreground,
          textShadow: '0 6px 30px rgba(0,0,0,0.6)' }}>{title}</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
