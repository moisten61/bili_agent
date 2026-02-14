// Timeline types - inspired by OpenCut project
export type TrackType = 'video' | 'audio' | 'image' | 'text';

export interface TimelineElement {
  id: string;
  type: TrackType;
  name: string;
  startTime: number;
  duration: number;
  // Media-specific properties
  mediaId?: string;
  thumbnails?: { ts: number; img: string }[];
  waveform?: { peaks: number[] };
}

export interface TimelineTrack {
  id: string;
  type: TrackType;
  elements: TimelineElement[];
  muted?: boolean;
  hidden?: boolean;
}

export interface ElementDragState {
  isDragging: boolean;
  elementId: string | null;
  trackId: string | null;
  startMouseX: number;
  startMouseY: number;
  startElementTime: number;
  clickOffsetTime: number;
  currentTime: number;
  currentMouseY: number;
}

export interface DropTarget {
  trackIndex: number;
  isNewTrack: boolean;
  insertPosition: 'above' | 'below' | null;
  xPosition: number;
}

export interface ComputeDropTargetParams {
  elementType: TrackType;
  mouseX: number;
  mouseY: number;
  tracks: TimelineTrack[];
  playheadTime: number;
  isExternalDrop: boolean;
  elementDuration: number;
  pixelsPerSecond: number;
  zoomLevel: number;
  verticalDragDirection?: 'up' | 'down' | null;
  startTimeOverride?: number;
  excludeElementId?: string;
}

// Constants
export const TIMELINE_CONSTANTS = {
  PIXELS_PER_SECOND: 50,
  DEFAULT_ELEMENT_DURATION: 5,
  PADDING_TOP_PX: 8,
  TRACK_GAP: 4,
  DRAG_THRESHOLD_PX: 5,
};

export const TRACK_GAP = 4;

export const TRACK_HEIGHTS: Record<TrackType, number> = {
  video: 50,
  audio: 50,
  image: 50,
  text: 50,
};

export const TRACK_COLORS: Record<TrackType, { gradient: string; border: string }> = {
  video: { gradient: 'from-blue-500 to-cyan-500', border: 'border-blue-400' },
  audio: { gradient: 'from-purple-500 to-pink-500', border: 'border-purple-400' },
  image: { gradient: 'from-green-500 to-teal-500', border: 'border-green-400' },
  text: { gradient: 'from-orange-500 to-yellow-500', border: 'border-orange-400' },
};

export const TRACK_ICONS: Record<TrackType, string> = {
  video: '🎥',
  audio: '🎵',
  image: '🖼️',
  text: '📝',
};
