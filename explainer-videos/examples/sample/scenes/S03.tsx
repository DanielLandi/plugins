import React from 'react';
import { useCurrentFrame } from 'remotion';
import { Chip, Scene, Shot, Svg, Txt, cue, keys, para, prog, sceneDur, span } from '@ev/kit';
import { LIGHT, Panel } from '../parts';

const ID = 3;

// Scattering by colour, from Rayleigh's 1/λ⁴ at a typical wavelength of each colour (nm), the violet's set to 1.
// The bars show only the ratios; no wavelength is written on screen.
const BANDS = [
  { name: 'violet', color: LIGHT.violet, nm: 410 }, // numbers-ok
  { name: 'blue', color: LIGHT.blue, nm: 470 }, // numbers-ok
  { name: 'green', color: LIGHT.green, nm: 530 }, // numbers-ok
  { name: 'yellow', color: LIGHT.yellow, nm: 580 }, // numbers-ok
  { name: 'red', color: LIGHT.red, nm: 680 }, // numbers-ok
].map((b) => ({ ...b, s: (410 / b.nm) ** 4 })); // numbers-ok

const BASE = 860, TALL = 560, BW = 190, X0 = 330, GAP = 270; // numbers-ok (layout)

export const S03: React.FC = () => {
  const f = useCurrentFrame();
  const end = sceneDur(ID);
  const p2 = para(ID, 2).start;
  const less = cue(ID, 'sunlight carries less');
  const eyes = cue(ID, 'our eyes are less sensitive');
  const reads = cue(ID, 'the sky reads as blue');
  const long = cue(ID, 'crosses so much air');
  const out = cue(ID, 'the blue is scattered out');
  // The violet bar is cut twice (less of it in sunlight, then the eye's weaker response): an illustration of the two
  // reasons, not a measurement, so the cuts are qualitative and no value is labelled.
  const violetShare = keys(f, [[less, 1], [less + 20, 0.78], [eyes, 0.78], [eyes + 20, 0.55]]); // numbers-ok
  const others = keys(f, [[less - 10, 1], [less + 10, 0.25]]); // numbers-ok (the colours not discussed step back)
  return (
    <Scene id={ID}>
      <Panel x={110} y={110} w={1700} h={860} from={0} to={p2 + 6} />
      <Svg style={{ opacity: span(f, 0, p2 + 6, 14) }}>
        <Txt x={160} y={200} size={40} weight={600}>The sky's light, by colour</Txt>
        {BANDS.map((b, i) => {
          const share = b.name === 'violet' ? violetShare : 1;
          const h = TALL * b.s * share * prog(f, 6 + i * 5, 24);
          const x = X0 + i * GAP;
          const lit = b.name === 'blue' ? 1 + 0.6 * prog(f, reads, 14) : 1;
          return (
            <g key={b.name} opacity={b.name === 'violet' || b.name === 'blue' ? 1 : others}>
              <rect x={x} y={BASE - h} width={BW} height={h} fill={b.color} rx={8}
                style={{ filter: lit > 1 ? `drop-shadow(0 0 ${18 * (lit - 1)}px ${b.color})` : undefined }} />
              <Txt x={x + BW / 2} y={BASE + 50} size={30} anchor="middle" color="#8d99a6">{b.name}</Txt>
            </g>
          );
        })}
        <line x1={260} y1={BASE + 2} x2={1660} y2={BASE + 2} stroke="#8d99a6" strokeWidth={3} />
      </Svg>
      <Chip x={250} y={250} from={less + 4} to={p2} color={LIGHT.violet}>less violet in sunlight</Chip>
      <Chip x={250} y={320} from={eyes + 4} to={p2} color={LIGHT.violet}>eyes less sensitive to violet</Chip>
      <Chip x={800} y={250} from={reads} to={p2} color={LIGHT.blue}>the sky reads as blue</Chip>

      <Shot src="images/Juan_Griego_Sunset.jpg" from={p2} to={end} zoom={[1.0, 1.08]} focus={[45, 45]} />
      <Panel x={90} y={70} w={760} h={440} from={long - 6} to={end} />
      <Svg style={{ opacity: span(f, long - 6, end, 14) }}>
        <defs>
          <clipPath id="inset"><rect x={90} y={70} width={760} height={440} rx={18} /></clipPath>
        </defs>
        <g clipPath="url(#inset)">
          <circle cx={620} cy={1320} r={1010} fill={LIGHT.sky} opacity={0.22} />
          <circle cx={620} cy={1320} r={920} fill="#24486b" />
          <line x1={620} y1={130} x2={620} y2={400 * prog(f, long, 16) + 130 * (1 - prog(f, long, 16))} stroke="#fff4d6"
            strokeWidth={6} />
          <line x1={90} y1={396} x2={90 + 530 * prog(f, long + 14, 24)} y2={400} stroke={LIGHT.warm} strokeWidth={7} />
          <circle cx={620} cy={400} r={10} fill="#f2f4f7" />
          {Array.from({ length: 9 }, (_, i) => {
            const t = prog(f, out + i * 3, 22);
            const x = 140 + i * 52;
            return <circle key={i} cx={x} cy={396 - 110 * t} r={7} fill={LIGHT.blue} opacity={span(f, out + i * 3, end, 8)} />;
          })}
        </g>
        <Txt x={600} y={160} size={28} anchor="end" color="#fff4d6">noon: a short path</Txt>
        <Txt x={120} y={460} size={28} color={LIGHT.warm} opacity={prog(f, long + 20, 12)}>sunset: a long path through the air</Txt>
      </Svg>
      <Chip x={700} y={930} from={cue(ID, 'setting Sun orange')} to={end} color={LIGHT.warm} size={34}>
        what is left of the light: orange and red
      </Chip>
    </Scene>
  );
};
