// The look every kit part draws with. A video's theme.ts calls defineTheme with what it changes; the rest is this
// neutral default. The engine hands the theme to every composition, and the parts read it with useTheme().
import React, { createContext, useContext } from 'react';

export const W = 1920;
export const H = 1080;

export type Box = { x: number; y: number; w: number; h: number };

export type Theme = {
  background: string; // the frame behind everything
  foreground: string; // text and lines
  accent: string; // the one colour that points at things
  dim: string; // secondary text, credits, axes
  panel: string; // boxes, labels, the lower third's background
  font: string;
  mono: string;
  serif: string;
  /** Font sizes in pixels for a 1080p frame. Text a viewer must read uses at least `size.body`; `size.tick` suits axis labels. */
  size: { title: number; head: number; big: number; body: number; tick: number };
  /** The margin a scene keeps clear at the frame's edges. */
  stage: Box;
};

export type ThemeInput = Partial<Omit<Theme, 'size' | 'stage'>> & { size?: Partial<Theme['size']>; stage?: Box };

export const DEFAULT_THEME: Theme = {
  background: '#101418',
  foreground: '#eef1f4',
  accent: '#f2b134',
  dim: '#8a939c',
  panel: '#1b2128',
  font: 'system-ui, "Helvetica Neue", Arial, sans-serif',
  mono: 'Menlo, Consolas, "Liberation Mono", monospace',
  serif: 'Georgia, Cambria, serif',
  size: { title: 96, head: 64, big: 48, body: 36, tick: 28 },
  stage: { x: 90, y: 70, w: 1740, h: 940 },
};

export const defineTheme = (t: ThemeInput = {}): Theme => ({
  ...DEFAULT_THEME,
  ...t,
  size: { ...DEFAULT_THEME.size, ...(t.size ?? {}) },
  stage: t.stage ?? DEFAULT_THEME.stage,
});

const ThemeContext = createContext<Theme>(DEFAULT_THEME);

export const ThemeProvider: React.FC<{ theme: Theme; children: React.ReactNode }> = ({ theme, children }) =>
  React.createElement(ThemeContext.Provider, { value: theme }, children);

export const useTheme = (): Theme => useContext(ThemeContext);
