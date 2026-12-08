import React from 'react';
import { Scene, Title, sceneDur } from '@ev/kit';

const ID = 1;

// Scene 1. Time each picture to the narration: cue(ID, 'a phrase it says') is the frame at which the phrase starts,
// cueEnd(ID, ...) the frame at which it has just been said. `cues check` and `stills --cues` read these calls.
export const S01: React.FC = () => (
  <Scene id={ID}>
    <Title from={0} to={sceneDur(ID)}>{"__TITLE__"}</Title>
  </Scene>
);
