// Motion over frames. Every helper takes the current frame first and returns a number.
import { Easing, interpolate } from 'remotion';

export type Ease = (t: number) => number;

export const ease: Ease = Easing.bezier(0.4, 0, 0.2, 1);
export const easeOut: Ease = Easing.out(Easing.cubic);
export const easeIn: Ease = Easing.in(Easing.cubic);

const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

/** 0 before `at`, 1 after `at + dur`, eased in between. */
export const prog = (f: number, at: number, dur = 20, e: Ease = ease): number =>
  interpolate(f, [at, at + Math.max(dur, 1)], [0, 1], { ...clamp, easing: e });

/** prog without easing. */
export const lin = (f: number, at: number, dur = 20): number => prog(f, at, dur, (t) => t);

/** Visibility between 0 and 1: rises over `fade` frames from `from`, falls over `fade` frames ending at `to`. */
export const span = (f: number, from: number, to: number, fade = 12): number =>
  Math.min(prog(f, from, fade), 1 - prog(f, to - fade, fade));

/** Interpolates eased between [frame, value] pairs, holding the first and last values outside them. */
export const keys = (f: number, pairs: [number, number][], e: Ease = ease): number =>
  interpolate(f, pairs.map((k) => k[0]), pairs.map((k) => k[1]), { ...clamp, easing: e });

/** a at t = 0, b at t = 1. */
export const mix = (a: number, b: number, t: number): number => a + (b - a) * t;

/** A smooth wave between 0 and 1 that repeats every `period` frames. */
export const pulse = (f: number, period = 30): number => 0.5 - 0.5 * Math.cos((2 * Math.PI * f) / period);
