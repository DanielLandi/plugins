import React from 'react';
import { Thumb } from '@ev/kit';

// Each element is a thumbnail composition, Thumb-<key>: `youtube thumbs` renders them.
export const THUMBS = [
  <Thumb key="main" title={"Why the sky is blue"} kicker={"and not violet"} image="generated/sky-gazer.take-1.png" dim={0.15} />,
  <Thumb key="limb" title={"Why the sky is blue"} kicker={"space is black"}
    image="images/ISS-51_Moon_Earth_s_limb_and_the_thin_blue_atmosphere.jpg" dim={0.2} />,
];
