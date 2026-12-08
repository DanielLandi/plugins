import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { Arrow, Chip, Clip, Formula, Say, Scene, Svg, Txt, cue, keys, para, prog, sceneDur, span, useTheme } from '@ev/kit';
import { LIGHT, Panel, wavePath } from '../parts';

const ID = 2;
const LAW = '\\text{scattering} \\propto 1/\\lambda^4'; // numbers-ok (the law, as in the on-screen table: 1/λ⁴)
const RED_Y = 360, BLUE_Y = 560, WX = 200, WW = 820, AMP = 56; // numbers-ok (layout)
const RED_CYCLES = 2; // numbers-ok (two red wavelengths across the panel)
const BLUE_CYCLES = (RED_CYCLES * 750) / 400; // numbers-ok (the same width holds 750/400 as many blue-violet waves)

/** The beam through the slab, drawn, while the Blender clip does not exist. */
const BeamFallback: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Svg>
      <rect x={560} y={300} width={800} height={480} fill={LIGHT.blue} opacity={0.12} stroke={LIGHT.blue} strokeWidth={3} />
      <line x1={0} y1={540} x2={Math.min(1920, 1920 * prog(f, 0, 75))} y2={540} stroke="#ffffff" strokeWidth={14} />
    </Svg>
  );
};

/** Short blue arrows leaving the blue wave in every direction, one after another from `from`. */
const Scatter: React.FC<{ from: number; to: number }> = ({ from, to }) => {
  const f = useCurrentFrame();
  const o = span(f, from, to, 12);
  if (o <= 0) return null;
  return (
    <Svg>
      {Array.from({ length: 8 }, (_, i) => {
        const x = WX + 60 + (i * (WW - 120)) / 7;
        const a = (i % 2 ? 1 : -1) * Math.PI * (0.3 + 0.4 * ((i * 0.37) % 1)); // numbers-ok (up or down, at a slant)
        const t = prog(f, from + i * 3, 20);
        return <Arrow key={i} x1={x} y1={BLUE_Y} x2={x + Math.cos(a) * 120 * t} y2={BLUE_Y + Math.sin(a) * 120 * t}
          color={LIGHT.blue} width={4} head={14} opacity={o * t} />;
      })}
    </Svg>
  );
};

export const S02: React.FC = () => {
  const f = useCurrentFrame();
  const th = useTheme();
  const end = sceneDur(ID);
  const p2 = para(ID, 2).start;
  const halve = cue(ID, 'Cut the wavelength in half');
  const grows = cue(ID, 'grows sixteen times');
  const blue = cue(ID, 'so blue is thrown');
  const red = cue(ID, 'the red goes straight on');
  const small = keys(f, [[grows, 1], [grows + 30, 16]]); // numbers-ok (the bar grows from 1 to 16 units)
  const unit = 26; // numbers-ok (pixels per unit of scattering)
  return (
    <Scene id={ID}>
      <Clip name="slab" from={0} rateToLast={para(ID, 1).end} hold fallback={<BeamFallback />} />
      <Chip x={640} y={200} from={cue(ID, 'nitrogen')} to={cue(ID, 'knock a little')} color={LIGHT.sky}>nitrogen</Chip>
      <Chip x={1040} y={200} from={cue(ID, 'oxygen')} to={cue(ID, 'knock a little')} color={LIGHT.sky}>oxygen</Chip>
      <Say x={90} y={900} w={1740} align="center" from={cue(ID, 'knock a little')} to={p2} color={LIGHT.sky}>
        a little of the light is knocked off course
      </Say>

      <AbsoluteFill style={{ background: th.background, opacity: prog(f, p2 - 10, 12) }} />
      <Panel x={110} y={110} w={1700} h={860} from={p2 - 8} to={end} />
      <Svg>
        <path d={wavePath(WX, RED_Y, WW, AMP, RED_CYCLES, prog(f, p2, 30))} stroke={LIGHT.red} strokeWidth={7} fill="none" />
        <path d={wavePath(WX, BLUE_Y, WW, AMP, BLUE_CYCLES, prog(f, p2 + 12, 30))} stroke={LIGHT.violet} strokeWidth={7} fill="none" />
        <Txt x={WX} y={RED_Y - 90} color={LIGHT.red} opacity={prog(f, p2 + 20, 14)}>red, 750 nm</Txt>
        <Txt x={WX} y={BLUE_Y - 90} color={LIGHT.violet} opacity={prog(f, p2 + 32, 14)}>blue-violet, 400 nm</Txt>
        <g opacity={prog(f, grows - 6, 12)}>
          <rect x={1250} y={860 - unit} width={130} height={unit} fill={LIGHT.red} rx={6} />
          <rect x={1500} y={860 - unit * small} width={130} height={unit * small} fill={LIGHT.violet} rx={6} />
          <line x1={1200} y1={862} x2={1690} y2={862} stroke="#8d99a6" strokeWidth={3} />
          <Txt x={1315} y={910} size={28} anchor="middle" color="#8d99a6">wavelength λ</Txt>
          <Txt x={1565} y={910} size={28} anchor="middle" color="#8d99a6">half of it</Txt>
          <Txt x={1565} y={840 - unit * small} size={48} weight={700} anchor="middle" opacity={prog(f, grows + 24, 10)}>×16</Txt>
        </g>
        <Arrow x1={WX + WW + 20} y1={RED_Y} x2={WX + WW + 20 + 260 * prog(f, red, 20)} y2={RED_Y} color={LIGHT.red} width={7}
          opacity={span(f, red, end, 10)} />
      </Svg>
      <Formula tex={LAW} x={1440} y={250} from={halve} size={52} />
      <Say x={1190} y={320} w={500} align="center" from={halve + 20} to={end} size={30} color="#8d99a6">Lord Rayleigh, 1871</Say>
      <Scatter from={blue} to={end} />
    </Scene>
  );
};
