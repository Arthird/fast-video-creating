export type SceneClip = {
  id: string;
  src: string;
  start_frame: number;
  duration_in_frames: number;
  transition: 'cut' | 'fade' | string;
  transition_frames: number;
};

export type OverlayClip = {
  id: string;
  kind: 'image' | 'text' | string;
  src?: string | null;
  text?: string | null;
  font_family?: string | null;
  x: number;
  y: number;
  scale: number;
  opacity: number;
  max_width: number;
  font_size: number;
  color: string;
  animation: 'none' | 'fade' | 'pop' | string;
  start_frame: number;
  duration_in_frames: number;
};

export type VideoInsertClip = {
  id: string;
  src: string;
  start_frame: number;
  duration_in_frames: number;
  fit: 'cover' | 'contain' | string;
  volume: number;
  loop: boolean;
};

export type EffectClip = {
  id: string;
  effect: 'vignette' | 'flash' | 'blur' | string;
  intensity: number;
  start_frame: number;
  duration_in_frames: number;
};

export type AudioClip = {
  id: string;
  src: string;
  start_frame: number;
  duration_in_frames: number;
  volume: number;
  fade_in_frames: number;
  fade_out_frames: number;
  loop: boolean;
};

export type FontAsset = {
  family: string;
  src: string;
};

export type MainProps = {
  width: number;
  height: number;
  fps: number;
  duration_in_frames: number;
  background: string;
  scenes: SceneClip[];
  overlays: OverlayClip[];
  videos: VideoInsertClip[];
  effects: EffectClip[];
  audio: AudioClip[];
  fonts: FontAsset[];
};
