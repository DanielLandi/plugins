import { defineTheme } from '@ev/kit';

// The film's look: a night-blue ground, sunlight white, one warm accent for the Sun. The light's colours are in
// parts.tsx (LIGHT), shared with the Blender shot's materials.
export const theme = defineTheme({
  background: '#0d1520',
  foreground: '#f2f4f7',
  accent: '#f2a900',
  dim: '#8d99a6',
  panel: '#16212e',
});
