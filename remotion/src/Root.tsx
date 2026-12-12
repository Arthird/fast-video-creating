import type {FC} from 'react';
import type {CalculateMetadataFunction} from 'remotion';
import {Composition} from 'remotion';
import {defaultProps} from './defaults';
import {Main} from './Main';
import type {MainProps} from './types';

const calculateMetadata: CalculateMetadataFunction<MainProps> = ({props}) => {
  return {
    durationInFrames: Math.max(1, props.duration_in_frames),
    fps: props.fps,
    width: props.width,
    height: props.height,
  };
};

export const RemotionRoot: FC = () => {
  return (
    <Composition
      id="Main"
      component={Main}
      durationInFrames={defaultProps.duration_in_frames}
      fps={defaultProps.fps}
      width={defaultProps.width}
      height={defaultProps.height}
      defaultProps={defaultProps}
      calculateMetadata={calculateMetadata}
    />
  );
};
