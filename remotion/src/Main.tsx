import {useEffect, useState} from 'react';
import type {CSSProperties, FC} from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  Video,
  continueRender,
  delayRender,
  interpolate,
  staticFile,
  useCurrentFrame,
} from 'remotion';
import type {
  AudioClip,
  EffectClip,
  FontAsset,
  MainProps,
  OverlayClip,
  SceneClip,
  VideoInsertClip,
} from './types';

const FontLoader: FC<{fonts: FontAsset[]}> = ({fonts}) => {
  const [handle] = useState(() => delayRender('Loading overlay fonts'));
  useEffect(() => {
    if (fonts.length === 0) {
      continueRender(handle);
      return;
    }
    const style = document.createElement('style');
    style.textContent = fonts
      .map(
        (font) =>
          `@font-face { font-family: '${font.family}'; src: url('${staticFile(
            font.src,
          )}'); font-display: block; }`,
      )
      .join('\n');
    document.head.appendChild(style);
    Promise.all(fonts.map((font) => document.fonts.load(`16px '${font.family}'`)))
      .then(() => continueRender(handle))
      .catch((error) => {
        console.error('font load failed', error);
        continueRender(handle);
      });
    return () => {
      style.remove();
    };
  }, [fonts, handle]);
  return null;
};

const SceneView: FC<{clip: SceneClip}> = ({clip}) => {
  const frame = useCurrentFrame();
  const fade = clip.transition === 'fade' ? clip.transition_frames : 0;
  const opacity =
    fade > 0
      ? interpolate(
          frame,
          [0, fade, Math.max(fade, clip.duration_in_frames - fade), clip.duration_in_frames],
          [0, 1, 1, 0],
          {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
        )
      : 1;
  return (
    <AbsoluteFill style={{opacity}}>
      <Video
        src={staticFile(clip.src)}
        muted
        style={{width: '100%', height: '100%', objectFit: 'cover'}}
      />
    </AbsoluteFill>
  );
};

const OverlayView: FC<{clip: OverlayClip}> = ({clip}) => {
  const frame = useCurrentFrame();
  const fadeFrames = Math.min(12, Math.max(1, clip.duration_in_frames));
  const opacity =
    clip.animation === 'none'
      ? clip.opacity
      : interpolate(frame, [0, fadeFrames], [0, clip.opacity], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
  const popScale =
    clip.animation === 'pop'
      ? interpolate(frame, [0, 10], [0.82, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })
      : 1;
  const baseStyle: CSSProperties = {
    position: 'absolute',
    left: `${clip.x * 100}%`,
    top: `${clip.y * 100}%`,
    transform: `translate(-50%, -50%) scale(${clip.scale * popScale})`,
    opacity,
    maxWidth: `${clip.max_width * 100}%`,
  };
  if (clip.kind === 'image') {
    return (
      <Img
        src={clip.src ? staticFile(clip.src) : ''}
        style={{...baseStyle, height: 'auto', objectFit: 'contain'}}
      />
    );
  }
  return (
    <div
      style={{
        ...baseStyle,
        color: clip.color,
        fontSize: clip.font_size,
        fontFamily: clip.font_family ? `'${clip.font_family}', sans-serif` : 'sans-serif',
        fontWeight: 700,
        lineHeight: 1.15,
        textAlign: 'center',
        whiteSpace: 'pre-wrap',
        textShadow: '0 2px 14px rgba(0,0,0,0.7)',
      }}
    >
      {clip.text}
    </div>
  );
};

const VideoInsertView: FC<{clip: VideoInsertClip}> = ({clip}) => {
  return (
    <AbsoluteFill>
      <Video
        src={staticFile(clip.src)}
        volume={Math.max(0, Math.min(1, clip.volume))}
        loop={clip.loop}
        style={{
          width: '100%',
          height: '100%',
          objectFit: clip.fit === 'contain' ? 'contain' : 'cover',
        }}
      />
    </AbsoluteFill>
  );
};

const EffectView: FC<{clip: EffectClip}> = ({clip}) => {
  const frame = useCurrentFrame();
  const intensity = Math.max(0, Math.min(1, clip.intensity));
  if (clip.effect === 'flash') {
    const opacity = interpolate(frame, [0, 6], [intensity, 0], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    return <AbsoluteFill style={{backgroundColor: 'white', opacity}} />;
  }
  if (clip.effect === 'blur') {
    return (
      <AbsoluteFill
        style={{
          backdropFilter: `blur(${Math.max(1, intensity * 18)}px)`,
          WebkitBackdropFilter: `blur(${Math.max(1, intensity * 18)}px)`,
        }}
      />
    );
  }
  return (
    <AbsoluteFill
      style={{
        boxShadow: `inset 0 0 ${120 + intensity * 220}px ${40 + intensity * 120}px rgba(0,0,0,${0.35 + intensity * 0.5})`,
      }}
    />
  );
};

const AudioClipView: FC<{clip: AudioClip}> = ({clip}) => {
  const frame = useCurrentFrame();
  let volume = Math.max(0, Math.min(1, clip.volume));
  if (clip.fade_in_frames > 0) {
    volume *= interpolate(frame, [0, clip.fade_in_frames], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  }
  if (clip.fade_out_frames > 0) {
    volume *= interpolate(
      frame,
      [Math.max(0, clip.duration_in_frames - clip.fade_out_frames), clip.duration_in_frames],
      [1, 0],
      {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'},
    );
  }
  return (
    <Audio
      src={staticFile(clip.src)}
      volume={Math.max(0, Math.min(1, volume))}
      loop={clip.loop}
    />
  );
};

export const Main: FC<MainProps> = (props) => {
  return (
    <AbsoluteFill style={{backgroundColor: props.background}}>
      <FontLoader fonts={props.fonts} />
      {props.scenes.map((clip) => (
        <Sequence
          key={`scene-${clip.id}`}
          from={clip.start_frame}
          durationInFrames={clip.duration_in_frames}
        >
          <SceneView clip={clip} />
        </Sequence>
      ))}
      {props.videos.map((clip) => (
        <Sequence
          key={`video-${clip.id}`}
          from={clip.start_frame}
          durationInFrames={clip.duration_in_frames}
        >
          <VideoInsertView clip={clip} />
        </Sequence>
      ))}
      {props.effects.map((clip) => (
        <Sequence
          key={`effect-${clip.id}`}
          from={clip.start_frame}
          durationInFrames={clip.duration_in_frames}
        >
          <EffectView clip={clip} />
        </Sequence>
      ))}
      {props.overlays.map((clip) => (
        <Sequence
          key={`overlay-${clip.id}`}
          from={clip.start_frame}
          durationInFrames={clip.duration_in_frames}
        >
          <OverlayView clip={clip} />
        </Sequence>
      ))}
      {props.audio.map((clip) => (
        <Sequence
          key={`audio-${clip.id}`}
          from={clip.start_frame}
          durationInFrames={clip.duration_in_frames}
        >
          <AudioClipView clip={clip} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
