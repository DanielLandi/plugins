import React from 'react';
import { useCurrentFrame } from 'remotion';
import { Arrow, Chip, Glow, Scene, Shot, Svg, cue, prog, sceneDur, span } from '@ev/kit';
import { LIGHT } from '../parts';

const ID = 1;
const GAZER = 'generated/sky-gazer.take-1.png';
const HEAD = { x: 960, y: 700 }; // numbers-ok (where the person's head is in the picture, in frame pixels)

/** Light arriving at the viewer from every part of the sky, one arrow after another from `from`. */
const FromEverywhere: React.FC<{ from: number; to: number }> = ({ from, to }) => {
  const f = useCurrentFrame();
  const o = span(f, from, to, 12);
  if (o <= 0) return null;
  const n = 14;
  return (
    <Svg>
      {Array.from({ length: n }, (_, i) => {
        const a = Math.PI * (0.14 + (0.72 * i) / (n - 1)); // numbers-ok (spread over the sky's half circle)
        const r0 = 900, r1 = 150; // numbers-ok
        const t = prog(f, from + i * 3, 24);
        const x1 = HEAD.x - Math.cos(a) * r0, y1 = HEAD.y - Math.sin(a) * r0 * 0.75;
        const x2 = HEAD.x - Math.cos(a) * (r0 - (r0 - r1) * t), y2 = HEAD.y - Math.sin(a) * (r0 - (r0 - r1) * t) * 0.75;
        return <Arrow key={i} x1={x1} y1={y1} x2={x2} y2={y2} color={LIGHT.sky} width={5} opacity={o * 0.9} />;
      })}
    </Svg>
  );
};

export const S01: React.FC = () => {
  const f = useCurrentFrame();
  const space = cue(ID, 'space above the air');
  const sky = cue(ID, 'yet a clear sky');
  const that = cue(ID, 'That blue is not');
  const sun = cue(ID, "the Sun's direction");
  const every = cue(ID, 'from every direction');
  const end = sceneDur(ID);
  return (
    <Scene id={ID} fadeIn={0}>
      <Shot src={GAZER} from={0} to={space + 4} zoom={[1.0, 1.06]} focus={[50, 60]} />
      <Shot src="images/ISS-51_Moon_Earth_s_limb_and_the_thin_blue_atmosphere.jpg" from={space} to={sky + 4}
        zoom={[1.05, 1.12]} focus={[50, 35]} />
      <Chip x={1380} y={150} from={space + 10} to={sky} color="#f2f4f7">space: black</Chip>
      <Chip x={1380} y={560} from={space + 22} to={sky} color={LIGHT.sky}>the air</Chip>
      <Shot src="images/Clear_blue_sky_in_October.jpg" from={sky} to={that + 4} zoom={[1.0, 1.1]} focus={[50, 20]} />
      <Shot src={GAZER} from={that} to={end} zoom={[1.06, 1.12]} focus={[50, 60]} dim={0.25}>
        <Glow x={1760} y={110} r={220} opacity={span(f, sun - 10, every, 12)} color="#fff4d6" />
        <FromEverywhere from={every} to={end} />
      </Shot>
      <Svg>
        <Arrow x1={1700} y1={160} x2={1080} y2={620} color="#fff4d6" width={6} dash="18 14"
          opacity={span(f, sun, every, 12)} />
      </Svg>
      <Chip x={1380} y={330} from={sun + 6} to={every} color="#fff4d6">sunlight</Chip>
      <Chip x={820} y={110} from={every + 30} to={end} color={LIGHT.sky}>blue, from all over the sky</Chip>
    </Scene>
  );
};
