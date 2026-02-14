import React from 'react';
import {
  TimelineTrack as TimelineTrackType,
  TimelineElement as TimelineElementType,
  ElementDragState,
  TIMELINE_CONSTANTS,
  TRACK_HEIGHTS,
} from './types';
import TimelineElement from './TimelineElement';

const { PIXELS_PER_SECOND } = TIMELINE_CONSTANTS;

interface TimelineTrackProps {
  track: TimelineTrackType;
  zoomLevel: number;
  totalDuration: number;
  dragState: ElementDragState;
  selectedElementId: string | null;
  onElementMouseDown: (e: React.MouseEvent, element: TimelineElementType, track: TimelineTrackType) => void;
  onElementClick: (e: React.MouseEvent, element: TimelineElementType, track: TimelineTrackType) => void;
  onResizeStart?: (params: { e: React.MouseEvent; elementId: string; side: 'left' | 'right' }) => void;
  onTrackClick?: (e: React.MouseEvent, track: TimelineTrackType) => void;
}

export function TimelineTrack({
  track,
  zoomLevel,
  totalDuration,
  dragState,
  selectedElementId,
  onElementMouseDown,
  onElementClick,
  onResizeStart,
  onTrackClick,
}: TimelineTrackProps) {
  const trackHeight = TRACK_HEIGHTS[track.type];
  const trackWidth = totalDuration * PIXELS_PER_SECOND * zoomLevel;

  return (
    <div
      className={`relative w-full transition-colors
        ${track.hidden ? 'opacity-40' : ''}
        ${track.muted ? 'grayscale' : ''}
      `}
      style={{ height: `${trackHeight}px`, minWidth: `${trackWidth}px` }}
      onClick={(e) => {
        // Only trigger if clicking on the track background, not an element
        if (e.target === e.currentTarget) {
          onTrackClick?.(e, track);
        }
      }}
    >
      {/* Track background with subtle gradient */}
      <div 
        className="absolute inset-0 bg-gradient-to-r from-[#1a1a1a] to-[#242424] border-b border-gray-800"
      />

      {/* Elements */}
      {track.elements.map((element) => (
        <TimelineElement
          key={element.id}
          element={element}
          track={track}
          zoomLevel={zoomLevel}
          isSelected={selectedElementId === element.id}
          dragState={dragState}
          onElementMouseDown={onElementMouseDown}
          onElementClick={onElementClick}
          onResizeStart={onResizeStart}
        />
      ))}
    </div>
  );
}

export default TimelineTrack;
