import React, { useRef, useState, useCallback, useMemo } from 'react';
import {
  TimelineTrack as TimelineTrackType,
  TimelineElement,
  DropTarget,
  TrackType,
  TIMELINE_CONSTANTS,
  TRACK_HEIGHTS,
  TRACK_COLORS,
  TRACK_ICONS,
} from './types';
import TimelineTrack from './TimelineTrack';
import {
  useElementInteraction,
  getCumulativeHeightBefore,
  getTotalTracksHeight,
  getDropLineY,
} from './useElementInteraction';

const { PIXELS_PER_SECOND } = TIMELINE_CONSTANTS;

// Format time to mm:ss.ms
function formatTime(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  const ms = Math.floor((seconds % 1) * 100);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}.${ms.toString().padStart(2, '0')}`;
}

export interface TimelineProps {
  tracks: TimelineTrackType[];
  currentTime: number;
  totalDuration: number;
  isPlaying: boolean;
  onTimeChange: (time: number) => void;
  onPlayPause: () => void;
  onTracksChange: (tracks: TimelineTrackType[]) => void;
  onElementSelect?: (elementId: string | null, trackId: string | null) => void;
  onElementDelete?: (elementId: string, trackId: string) => void;
  onElementSplit?: (elementId: string, trackId: string, time: number) => void;
}

// Drop line indicator component
function DropLine({
  dropTarget,
  tracks,
  isVisible,
}: {
  dropTarget: DropTarget | null;
  tracks: TimelineTrackType[];
  isVisible: boolean;
}) {
  if (!isVisible || !dropTarget) return null;

  const y = getDropLineY({ dropTarget, tracks });

  return (
    <div
      className="absolute left-0 right-0 h-0.5 bg-cyan-400 pointer-events-none z-50"
      style={{ top: `${y}px` }}
    />
  );
}

// Playhead component
function Playhead({
  currentTime,
  zoomLevel,
}: {
  currentTime: number;
  zoomLevel: number;
}) {
  const left = currentTime * PIXELS_PER_SECOND * zoomLevel;

  return (
    <div
      className="absolute top-0 bottom-0 w-0.5 bg-red-500 pointer-events-none z-40"
      style={{ left: `${left}px` }}
    >
      {/* Playhead head */}
      <div className="absolute -top-1 left-1/2 -translate-x-1/2 w-3 h-3 bg-red-500 rounded-sm rotate-45" />
    </div>
  );
}

// Time ruler component
function TimeRuler({
  zoomLevel,
  totalDuration,
  onTimeClick,
}: {
  zoomLevel: number;
  totalDuration: number;
  onTimeClick: (time: number) => void;
}) {
  const width = totalDuration * PIXELS_PER_SECOND * zoomLevel;
  const tickInterval = zoomLevel > 5 ? 1 : zoomLevel > 2 ? 5 : 10;
  const ticks: number[] = [];
  
  for (let t = 0; t <= totalDuration; t += tickInterval) {
    ticks.push(t);
  }

  return (
    <div
      className="relative h-6 bg-[#1a1a1a] border-b border-gray-800 cursor-pointer"
      style={{ width: `${width}px` }}
      onClick={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const time = x / (PIXELS_PER_SECOND * zoomLevel);
        onTimeClick(Math.max(0, time));
      }}
    >
      {ticks.map((tick) => {
        const x = tick * PIXELS_PER_SECOND * zoomLevel;
        const isMajor = tick % (tickInterval * 5) === 0;
        
        return (
          <div
            key={tick}
            className="absolute top-0"
            style={{ left: `${x}px` }}
          >
            <div
              className={`w-px bg-gray-600 ${isMajor ? 'h-4' : 'h-2'}`}
            />
            {isMajor && (
              <span className="absolute top-4 left-1 text-[10px] text-gray-500 whitespace-nowrap">
                {formatTime(tick)}
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}

export function Timeline({
  tracks,
  currentTime,
  totalDuration,
  isPlaying,
  onTimeChange,
  onPlayPause,
  onTracksChange,
  onElementSelect,
  onElementDelete,
  onElementSplit,
}: TimelineProps) {
  const [zoomLevel, setZoomLevel] = useState(1);
  const [selectedElementId, setSelectedElementId] = useState<string | null>(null);
  const [selectedTrackId, setSelectedTrackId] = useState<string | null>(null);

  const tracksContainerRef = useRef<HTMLDivElement>(null);
  const tracksScrollRef = useRef<HTMLDivElement>(null);
  const trackLabelsRef = useRef<HTMLDivElement>(null);

  // Handle element selection
  const handleElementSelect = useCallback(
    (elementId: string | null, trackId: string | null) => {
      setSelectedElementId(elementId);
      setSelectedTrackId(trackId);
      onElementSelect?.(elementId, trackId);
    },
    [onElementSelect]
  );

  // Handle element movement (including cross-track)
  const handleMoveElement = useCallback(
    (params: {
      sourceTrackId: string;
      targetTrackId: string;
      elementId: string;
      newStartTime: number;
      createTrack?: { type: TrackType; index: number };
    }) => {
      const { sourceTrackId, targetTrackId, elementId, newStartTime, createTrack } = params;

      // Find source track and element
      const sourceTrack = tracks.find((t) => t.id === sourceTrackId);
      const element = sourceTrack?.elements.find((el) => el.id === elementId);
      if (!sourceTrack || !element) return;

      // Update element with new start time
      const movedElement: TimelineElement = {
        ...element,
        startTime: Math.max(0, newStartTime),
      };

      let newTracks = [...tracks];

      // If creating a new track
      if (createTrack) {
        const newTrack: TimelineTrackType = {
          id: targetTrackId,
          type: createTrack.type,
          elements: [movedElement],
        };

        // Remove element from source track
        newTracks = newTracks.map((track) => {
          if (track.id === sourceTrackId) {
            return {
              ...track,
              elements: track.elements.filter((el) => el.id !== elementId),
            };
          }
          return track;
        });

        // Insert new track at specified index
        newTracks.splice(createTrack.index, 0, newTrack);

        // Remove empty tracks (except if it's the only one of its type)
        newTracks = newTracks.filter((track) => {
          if (track.elements.length === 0) {
            const otherTracksOfSameType = newTracks.filter(
              (t) => t.type === track.type && t.id !== track.id
            );
            return otherTracksOfSameType.length === 0;
          }
          return true;
        });
      } else {
        // Moving within same track or to existing track
        const isSameTrack = sourceTrackId === targetTrackId;

        if (isSameTrack) {
          // Just update the element position
          newTracks = newTracks.map((track) => {
            if (track.id === sourceTrackId) {
              return {
                ...track,
                elements: track.elements.map((el) =>
                  el.id === elementId ? movedElement : el
                ),
              };
            }
            return track;
          });
        } else {
          // Move to different existing track
          newTracks = newTracks.map((track) => {
            if (track.id === sourceTrackId) {
              return {
                ...track,
                elements: track.elements.filter((el) => el.id !== elementId),
              };
            }
            if (track.id === targetTrackId) {
              return {
                ...track,
                elements: [...track.elements, movedElement],
              };
            }
            return track;
          });

          // Remove empty source track if not needed
          newTracks = newTracks.filter((track) => {
            if (track.elements.length === 0 && track.id === sourceTrackId) {
              const otherTracksOfSameType = newTracks.filter(
                (t) => t.type === track.type && t.id !== track.id
              );
              return otherTracksOfSameType.length === 0;
            }
            return true;
          });
        }
      }

      onTracksChange(newTracks);
    },
    [tracks, onTracksChange]
  );

  // Element interaction hook
  const {
    dragState,
    dropTarget,
    handleElementMouseDown,
    handleElementClick,
  } = useElementInteraction({
    zoomLevel,
    tracks,
    tracksContainerRef,
    tracksScrollRef,
    onMoveElement: handleMoveElement,
    onSelectElement: handleElementSelect,
  });

  // Calculate total tracks height
  const totalTracksHeight = useMemo(() => getTotalTracksHeight({ tracks }), [tracks]);

  // Calculate content width
  const contentWidth = totalDuration * PIXELS_PER_SECOND * zoomLevel;

  // Sync scroll between labels and tracks
  const handleTracksScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    const scrollTop = e.currentTarget.scrollTop;
    if (trackLabelsRef.current) {
      trackLabelsRef.current.scrollTop = scrollTop;
    }
  }, []);

  const handleLabelsScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    const scrollTop = e.currentTarget.scrollTop;
    if (tracksScrollRef.current) {
      tracksScrollRef.current.scrollTop = scrollTop;
    }
  }, []);

  // Handle delete action
  const handleDelete = useCallback(() => {
    if (selectedElementId && selectedTrackId) {
      onElementDelete?.(selectedElementId, selectedTrackId);
      setSelectedElementId(null);
      setSelectedTrackId(null);
    }
  }, [selectedElementId, selectedTrackId, onElementDelete]);

  // Handle split action
  const handleSplit = useCallback(() => {
    if (selectedElementId && selectedTrackId) {
      onElementSplit?.(selectedElementId, selectedTrackId, currentTime);
    }
  }, [selectedElementId, selectedTrackId, currentTime, onElementSplit]);

  return (
    <div className="flex flex-col h-full bg-[#0a0a0a]">
      {/* Control Bar */}
      <div className="flex px-4 py-3 items-center justify-between border-b border-gray-800 bg-[#1a1a1a]">
        {/* Left: Edit buttons */}
        <div className="flex items-center gap-2">
          <button
            disabled={!selectedElementId}
            className="px-3 py-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm transition-colors"
            onClick={handleSplit}
          >
            ✂️ 分割
          </button>
          <button
            disabled={!selectedElementId}
            className="px-3 py-1.5 rounded-lg bg-red-900/50 hover:bg-red-900 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm transition-colors"
            onClick={handleDelete}
          >
            🗑️ 删除
          </button>
        </div>

        {/* Center: Playback controls */}
        <div className="flex items-center gap-4">
          <button
            className={`w-10 h-10 rounded-full flex items-center justify-center text-2xl transition-all ${
              isPlaying
                ? 'bg-orange-500 hover:bg-orange-600'
                : 'bg-green-500 hover:bg-green-600'
            }`}
            onClick={onPlayPause}
          >
            {isPlaying ? '⏸' : '▶'}
          </button>
          <div className="text-sm font-mono">
            <span className="text-cyan-400 font-bold">{formatTime(currentTime)}</span>
            <span className="text-gray-500"> / </span>
            <span className="text-gray-400">{formatTime(totalDuration)}</span>
          </div>
        </div>

        {/* Right: Zoom controls */}
        <div className="flex items-center gap-2">
          <button
            className="w-8 h-8 rounded-lg bg-gray-800 hover:bg-gray-700 text-white flex items-center justify-center transition-colors"
            onClick={() => setZoomLevel((z) => Math.max(0.1, z - 0.2))}
          >
            -
          </button>
          <div className="w-20 text-center text-sm text-gray-400">{Math.round(zoomLevel * 100)}%</div>
          <button
            className="w-8 h-8 rounded-lg bg-gray-800 hover:bg-gray-700 text-white flex items-center justify-center transition-colors"
            onClick={() => setZoomLevel((z) => Math.min(5, z + 0.2))}
          >
            +
          </button>
        </div>
      </div>

      {/* Timeline Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Track Labels */}
        <div
          ref={trackLabelsRef}
          className="w-48 bg-[#1a1a1a] border-r border-gray-800 overflow-y-auto overflow-x-hidden"
          onScroll={handleLabelsScroll}
        >
          {/* Ruler spacer */}
          <div className="h-6 border-b border-gray-800" />

          {/* Track labels */}
          <div className="relative">
            {tracks.map((track, index) => {
              const trackHeight = TRACK_HEIGHTS[track.type];
              const colors = TRACK_COLORS[track.type];
              const icon = TRACK_ICONS[track.type];
              const top = getCumulativeHeightBefore({ tracks, trackIndex: index });

              return (
                <div
                  key={track.id}
                  className="absolute left-0 right-0 flex items-center px-4 border-b border-gray-800 hover:bg-[#252525] transition-colors"
                  style={{ top: `${top}px`, height: `${trackHeight}px` }}
                >
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-10 h-10 rounded-lg bg-gradient-to-br ${colors.gradient} flex items-center justify-center text-xl shadow-lg`}
                    >
                      {icon}
                    </div>
                    <div className="flex flex-col">
                      <span className="text-sm font-semibold text-white capitalize">{track.type}</span>
                      <span className="text-xs text-gray-500">{track.elements.length} 个素材</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Tracks Area */}
        <div
          ref={tracksScrollRef}
          className="flex-1 overflow-auto"
          onScroll={handleTracksScroll}
        >
          {/* Time Ruler */}
          <TimeRuler
            zoomLevel={zoomLevel}
            totalDuration={totalDuration}
            onTimeClick={onTimeChange}
          />

          {/* Tracks Container */}
          <div
            ref={tracksContainerRef}
            className="relative"
            style={{ 
              minWidth: `${contentWidth}px`,
              height: `${totalTracksHeight}px`,
            }}
          >
            {/* Playhead */}
            <Playhead currentTime={currentTime} zoomLevel={zoomLevel} />

            {/* Drop line indicator */}
            <DropLine
              dropTarget={dropTarget}
              tracks={tracks}
              isVisible={dragState.isDragging}
            />

            {/* Tracks - render from bottom to top (index 0 renders last, on top) */}
            {tracks.map((track, index) => {
              const top = getCumulativeHeightBefore({ tracks, trackIndex: index });
              
              return (
                <div
                  key={track.id}
                  className="absolute left-0 right-0"
                  style={{ top: `${top}px` }}
                >
                  <TimelineTrack
                    track={track}
                    zoomLevel={zoomLevel}
                    totalDuration={totalDuration}
                    dragState={dragState}
                    selectedElementId={selectedElementId}
                    onElementMouseDown={handleElementMouseDown}
                    onElementClick={handleElementClick}
                    onTrackClick={() => {
                      setSelectedElementId(null);
                      setSelectedTrackId(null);
                    }}
                  />
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}

export default Timeline;
