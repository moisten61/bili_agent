import React, { useMemo } from 'react';
import {
  TimelineElement as TimelineElementType,
  TimelineTrack,
  ElementDragState,
  TIMELINE_CONSTANTS,
  TRACK_HEIGHTS,
  TRACK_COLORS,
} from './types';

const { PIXELS_PER_SECOND } = TIMELINE_CONSTANTS;

interface TimelineElementProps {
  element: TimelineElementType;
  track: TimelineTrack;
  zoomLevel: number;
  isSelected: boolean;
  dragState: ElementDragState;
  onElementMouseDown: (e: React.MouseEvent, element: TimelineElementType, track: TimelineTrack) => void;
  onElementClick: (e: React.MouseEvent, element: TimelineElementType, track: TimelineTrack) => void;
  onResizeStart?: (params: { e: React.MouseEvent; elementId: string; side: 'left' | 'right' }) => void;
}

// Element content based on type
function ElementContent({
  element,
  track,
}: {
  element: TimelineElementType;
  track: TimelineTrack;
}) {
  const colors = TRACK_COLORS[track.type];

  // Video with thumbnails
  if (element.type === 'video' && element.thumbnails && element.thumbnails.length > 0) {
    const thumbCount = element.thumbnails.length;
    
    return (
      <div className="relative h-full w-full overflow-hidden bg-gray-900">
        <div className="absolute inset-0 flex">
          {element.thumbnails.slice(0, 20).map((thumb, index) => (
            <div
              key={thumb.ts}
              className="h-full flex-shrink-0"
              style={{ 
                width: `${100 / Math.min(thumbCount, 20)}%`,
                minWidth: '30px'
              }}
            >
              <img
                src={thumb.img}
                alt={`Thumb ${index}`}
                className="w-full h-full object-cover"
                draggable={false}
              />
            </div>
          ))}
        </div>
        <div className="absolute inset-0 bg-gradient-to-r from-black/40 via-transparent to-black/40 pointer-events-none" />
        <div className="absolute left-2 top-1/2 -translate-y-1/2 pointer-events-none">
          <span className="text-white text-xs font-bold drop-shadow-lg bg-black/30 px-1.5 py-0.5 rounded">
            {element.name}
          </span>
        </div>
      </div>
    );
  }

  // Audio with waveform - spectrum style display
  if (element.type === 'audio') {
    // Use waveform data if available, otherwise generate placeholder
    let normalizedPeaks: number[];
    if (element.waveform && element.waveform.peaks.length > 0) {
      const maxPeak = Math.max(...element.waveform.peaks, 0.01);
      normalizedPeaks = element.waveform.peaks.map((peak) => peak / maxPeak);
    } else {
      // Generate placeholder waveform
      normalizedPeaks = Array.from({ length: 100 }, () => Math.random() * 0.6 + 0.2);
    }
    
    // Calculate bar count based on available space (approximately 3px per bar)
    const barCount = Math.min(normalizedPeaks.length, 150);
    const step = Math.max(1, Math.floor(normalizedPeaks.length / barCount));
    const sampledPeaks = normalizedPeaks.filter((_, i) => i % step === 0);

    return (
      <div className={`relative h-full w-full overflow-hidden bg-gradient-to-r ${colors.gradient}`}>
        {/* Waveform visualization */}
        <svg 
          width="100%" 
          height="100%" 
          preserveAspectRatio="none" 
          className="absolute inset-0"
        >
          <defs>
            <linearGradient id={`waveGradient-${element.id}`} x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="rgba(255,255,255,0.95)" />
              <stop offset="45%" stopColor="rgba(255,255,255,0.4)" />
              <stop offset="55%" stopColor="rgba(255,255,255,0.4)" />
              <stop offset="100%" stopColor="rgba(255,255,255,0.95)" />
            </linearGradient>
          </defs>
          {sampledPeaks.map((peak, index) => {
            const x = (index / sampledPeaks.length) * 100;
            const barWidth = Math.max(0.3, (100 / sampledPeaks.length) * 0.7);
            const height = Math.max(8, peak * 85);
            return (
              <rect
                key={index}
                x={`${x}%`}
                y={`${50 - height / 2}%`}
                width={`${barWidth}%`}
                height={`${height}%`}
                fill={`url(#waveGradient-${element.id})`}
                rx="0.5"
              />
            );
          })}
        </svg>
        {/* Center line */}
        <div className="absolute left-0 right-0 top-1/2 h-px bg-white/20 pointer-events-none" />
        {/* Name label */}
        <div className="absolute left-2 top-1/2 -translate-y-1/2 pointer-events-none z-10">
          <span className="text-white text-xs font-bold drop-shadow-lg bg-black/40 px-1.5 py-0.5 rounded">
            🎵 {element.name}
          </span>
        </div>
      </div>
    );
  }

  // Default: gradient background with name
  return (
    <div
      className={`h-full w-full flex items-center justify-center bg-gradient-to-r ${colors.gradient}`}
    >
      <span className="text-white text-sm font-bold drop-shadow-lg">{element.name}</span>
    </div>
  );
}

// Resize handle component
function ResizeHandle({
  side,
  elementId,
  onResizeStart,
}: {
  side: 'left' | 'right';
  elementId: string;
  onResizeStart?: (params: { e: React.MouseEvent; elementId: string; side: 'left' | 'right' }) => void;
}) {
  return (
    <div
      className={`absolute top-0 bottom-0 w-2 cursor-ew-resize z-10 group
        ${side === 'left' ? 'left-0' : 'right-0'}
        hover:bg-white hover:bg-opacity-30`}
      onMouseDown={(e) => {
        e.stopPropagation();
        onResizeStart?.({ e, elementId, side });
      }}
    >
      <div
        className={`absolute top-1/2 -translate-y-1/2 w-1 h-8 bg-white bg-opacity-50 rounded-full
          group-hover:bg-opacity-100 transition-opacity
          ${side === 'left' ? 'left-0.5' : 'right-0.5'}`}
      />
    </div>
  );
}

export function TimelineElement({
  element,
  track,
  zoomLevel,
  isSelected,
  dragState,
  onElementMouseDown,
  onElementClick,
  onResizeStart,
}: TimelineElementProps) {
  const colors = TRACK_COLORS[track.type];
  const trackHeight = TRACK_HEIGHTS[track.type];

  // Calculate if this element is being dragged
  const isBeingDragged = dragState.isDragging && dragState.elementId === element.id;
  
  // Calculate visual offset during drag
  const dragOffsetY = isBeingDragged
    ? dragState.currentMouseY - dragState.startMouseY
    : 0;

  // Calculate element position and size
  const elementStartTime = isBeingDragged ? dragState.currentTime : element.startTime;
  const elementWidth = element.duration * PIXELS_PER_SECOND * zoomLevel;
  const elementLeft = elementStartTime * PIXELS_PER_SECOND * zoomLevel;

  const style = useMemo(() => ({
    left: `${elementLeft}px`,
    width: `${elementWidth}px`,
    height: `${trackHeight - 8}px`, // Some padding
    transform: isBeingDragged ? `translate3d(0, ${dragOffsetY}px, 0)` : undefined,
  }), [elementLeft, elementWidth, trackHeight, isBeingDragged, dragOffsetY]);

  return (
    <div
      className={`absolute top-1 select-none cursor-pointer rounded-lg overflow-hidden shadow-lg transition-shadow
        ${isBeingDragged ? 'z-50 shadow-2xl opacity-80' : 'z-10'}
        ${isSelected ? `ring-2 ring-white ring-offset-1 ring-offset-transparent ${colors.border}` : ''}
      `}
      style={style}
      onMouseDown={(e) => onElementMouseDown(e, element, track)}
      onClick={(e) => onElementClick(e, element, track)}
    >
      {/* Element content */}
      <ElementContent element={element} track={track} />

      {/* Resize handles */}
      {isSelected && (
        <>
          <ResizeHandle side="left" elementId={element.id} onResizeStart={onResizeStart} />
          <ResizeHandle side="right" elementId={element.id} onResizeStart={onResizeStart} />
        </>
      )}
    </div>
  );
}

export default TimelineElement;
