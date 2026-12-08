import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import type { WebpackOverrideFn } from '@remotion/bundler';

// The engine folder (explainer-videos sets EV_ENGINE; the tools run with it as cwd). A video's folder lives outside
// it and is reached through a link in .entries/<slug>/video, so '@ev/kit' is an alias and packages resolve from the
// engine's node_modules first. '@ev/video-data' is the generated module of the video being built (EV_ENTRY_DIR,
// set by explainer-videos for every tool): its timelines, cue tables, clips and languages. Shared by
// remotion.config.ts (the CLI) and tools/stills.mts, which calls bundle() itself.
const engine = process.env.EV_ENGINE ?? process.cwd();
const entryDir = process.env.EV_ENTRY_DIR;
// The bundler's cache knows a scene file by its path through the link, which is the same for every video of that name;
// keyed by the folder the link points to, a video of the same name in another project is never drawn from it.
const realVideo = (() => {
  try {
    return entryDir ? fs.realpathSync(path.join(entryDir, 'video')) : '';
  } catch {
    return '';
  }
})();
const cacheKey = realVideo ? crypto.createHash('sha1').update(realVideo).digest('hex').slice(0, 12) : '';

export const webpackOverride: WebpackOverrideFn = (config) => ({
  ...config,
  // Remotion names its cache after a hash of this config, so a name of the video's own folder gives it its own cache.
  ...(cacheKey ? { name: `ev-${cacheKey}` } : {}),
  resolve: {
    ...config.resolve,
    alias: {
      ...((config.resolve?.alias as Record<string, string>) ?? {}),
      '@ev/kit': path.join(engine, 'src', 'kit'),
      '@ev/video-data': entryDir ? path.join(entryDir, 'data.ts') : path.join(engine, 'src', 'no-video.ts'),
    },
    modules: [path.join(engine, 'node_modules'), ...(config.resolve?.modules ?? ['node_modules'])],
  },
});
