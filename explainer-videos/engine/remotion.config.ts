import { Config } from '@remotion/cli/config';
import { webpackOverride } from './webpack-override';

Config.setVideoImageFormat('jpeg');
Config.setCodec('h264');
// BT.709 everywhere: converted with the BT.709 matrix and tagged so, or players guess the colours.
Config.setColorSpace('bt709');
Config.setOverwriteOutput(true);
Config.setChromiumOpenGlRenderer('angle');
Config.overrideWebpackConfig(webpackOverride);
