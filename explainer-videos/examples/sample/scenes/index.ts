import React from 'react';
import { S01 } from './S01';
import { S02 } from './S02';
import { S03 } from './S03';

// One component per scene, in the script's order: SCENES[i] draws the script's scene i + 1.
export const SCENES: React.FC[] = [S01, S02, S03];
