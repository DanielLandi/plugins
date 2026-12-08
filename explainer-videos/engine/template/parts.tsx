// Parts shared by this video's scenes (labels, figures, callouts). The kit's own parts come from '@ev/kit'.
import React from 'react';
import { Title } from '@ev/kit';

export const SceneTitle: React.FC<{ text: string; from: number; to: number }> = ({ text, from, to }) => (
  <Title from={from} to={to}>{text}</Title>
);
