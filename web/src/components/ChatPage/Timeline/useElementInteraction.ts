import { useCallback, useEffect, useRef, useState } from 'react';
import {
  TimelineTrack,
  TimelineElement,
  ElementDragState,
  DropTarget,
  TIMELINE_CONSTANTS,
  TRACK_HEIGHTS,
  TrackType,
} from './types';

const { PIXELS_PER_SECOND, DRAG_THRESHOLD_PX, TRACK_GAP } = TIMELINE_CONSTANTS;

const initialDragState: ElementDragState = {
  isDragging: false,
  elementId: null,
  trackId: null,
  startMouseX: 0,
  startMouseY: 0,
  startElementTime: 0,
  clickOffsetTime: 0,
  currentTime: 0,
  currentMouseY: 0,
};

interface PendingDragState {
  elementId: string;
  trackId: string;
  startMouseX: number;
  startMouseY: number;
  startElementTime: number;
  clickOffsetTime: number;
}

function getMouseTimeFromClientX({
  clientX,
  containerRect,
  zoomLevel,
  scrollLeft,
}: {
  clientX: number;
  containerRect: DOMRect;
  zoomLevel: number;
  scrollLeft: number;
}): number {
  const mouseX = clientX - containerRect.left + scrollLeft;
  return Math.max(0, mouseX / (PIXELS_PER_SECOND * zoomLevel));
}

function getClickOffsetTime({
  clientX,
  elementRect,
  zoomLevel,
}: {
  clientX: number;
  elementRect: DOMRect;
  zoomLevel: number;
}): number {
  const clickOffsetX = clientX - elementRect.left;
  return clickOffsetX / (PIXELS_PER_SECOND * zoomLevel);
}

function getVerticalDragDirection({
  startMouseY,
  currentMouseY,
}: {
  startMouseY: number;
  currentMouseY: number;
}): 'up' | 'down' | null {
  if (currentMouseY < startMouseY) return 'up';
  if (currentMouseY > startMouseY) return 'down';
  return null;
}

// Get track at Y position
function getTrackAtY({
  mouseY,
  tracks,
  verticalDragDirection,
}: {
  mouseY: number;
  tracks: TimelineTrack[];
  verticalDragDirection?: 'up' | 'down' | null;
}): { trackIndex: number; relativeY: number } | null {
  let cumulativeHeight = 0;

  for (let i = 0; i < tracks.length; i++) {
    const trackHeight = TRACK_HEIGHTS[tracks[i].type];
    const trackTop = cumulativeHeight;
    const trackBottom = trackTop + trackHeight;

    if (mouseY >= trackTop && mouseY < trackBottom) {
      return {
        trackIndex: i,
        relativeY: mouseY - trackTop,
      };
    }

    // Handle gap between tracks
    if (i < tracks.length - 1 && verticalDragDirection) {
      const gapTop = trackBottom;
      const gapBottom = gapTop + TRACK_GAP;
      if (mouseY >= gapTop && mouseY < gapBottom) {
        const isDraggingUp = verticalDragDirection === 'up';
        return {
          trackIndex: isDraggingUp ? i : i + 1,
          relativeY: mouseY - trackTop,
        };
      }
    }

    cumulativeHeight = trackBottom + TRACK_GAP;
  }

  return null;
}

// Check if element types are compatible
function isCompatible({
  elementType,
  trackType,
}: {
  elementType: TrackType;
  trackType: TrackType;
}): boolean {
  // Same type is always compatible
  if (elementType === trackType) return true;
  // Video and image can share tracks (visual elements)
  if ((elementType === 'video' || elementType === 'image') && 
      (trackType === 'video' || trackType === 'image')) {
    return true;
  }
  return false;
}

// Check if element would overlap with existing elements
function wouldElementOverlap({
  elements,
  startTime,
  endTime,
  excludeElementId,
}: {
  elements: TimelineElement[];
  startTime: number;
  endTime: number;
  excludeElementId?: string;
}): boolean {
  return elements.some((element) => {
    if (element.id === excludeElementId) return false;
    const elStart = element.startTime;
    const elEnd = element.startTime + element.duration;
    return startTime < elEnd && endTime > elStart;
  });
}

// Compute drop target
export function computeDropTarget({
  elementType,
  mouseX,
  mouseY,
  tracks,
  playheadTime,
  isExternalDrop,
  elementDuration,
  pixelsPerSecond,
  zoomLevel,
  verticalDragDirection,
  startTimeOverride,
  excludeElementId,
}: {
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
}): DropTarget | null {
  const xPosition =
    typeof startTimeOverride === 'number'
      ? startTimeOverride
      : isExternalDrop
        ? playheadTime
        : Math.max(0, mouseX / (pixelsPerSecond * zoomLevel));

  if (tracks.length === 0) {
    return { trackIndex: 0, isNewTrack: true, insertPosition: null, xPosition };
  }

  const trackAtMouse = getTrackAtY({ mouseY, tracks, verticalDragDirection });

  if (!trackAtMouse) {
    // Mouse is below all tracks, create new track
    const isAboveAllTracks = mouseY < 0;
    return {
      trackIndex: isAboveAllTracks ? 0 : tracks.length,
      isNewTrack: true,
      insertPosition: isAboveAllTracks ? 'above' : 'below',
      xPosition,
    };
  }

  const { trackIndex, relativeY } = trackAtMouse;
  const track = tracks[trackIndex];
  const trackHeight = TRACK_HEIGHTS[track.type];
  const isInUpperHalf = relativeY < trackHeight / 2;

  const isTrackCompatible = isCompatible({
    elementType,
    trackType: track.type,
  });

  const endTime = xPosition + elementDuration;
  const hasOverlap = wouldElementOverlap({
    elements: track.elements,
    startTime: xPosition,
    endTime,
    excludeElementId,
  });

  // If compatible and no overlap, drop in this track
  if (isTrackCompatible && !hasOverlap) {
    return {
      trackIndex,
      isNewTrack: false,
      insertPosition: null,
      xPosition,
    };
  }

  // Otherwise, create a new track
  const insertAbove = isInUpperHalf || verticalDragDirection === 'up';
  return {
    trackIndex: insertAbove ? trackIndex : trackIndex + 1,
    isNewTrack: true,
    insertPosition: insertAbove ? 'above' : 'below',
    xPosition,
  };
}

// Get Y position for drop line indicator
export function getDropLineY({
  dropTarget,
  tracks,
}: {
  dropTarget: DropTarget | null;
  tracks: TimelineTrack[];
}): number {
  if (!dropTarget) return 0;

  let cumulativeHeight = 0;
  for (let i = 0; i < dropTarget.trackIndex && i < tracks.length; i++) {
    cumulativeHeight += TRACK_HEIGHTS[tracks[i].type] + TRACK_GAP;
  }

  if (dropTarget.insertPosition === 'above') {
    return cumulativeHeight;
  } else if (dropTarget.insertPosition === 'below') {
    if (dropTarget.trackIndex < tracks.length) {
      return cumulativeHeight + TRACK_HEIGHTS[tracks[dropTarget.trackIndex].type];
    }
    return cumulativeHeight;
  }

  return cumulativeHeight + TRACK_HEIGHTS[tracks[dropTarget.trackIndex]?.type || 'video'] / 2;
}

// Get cumulative height before track
export function getCumulativeHeightBefore({
  tracks,
  trackIndex,
}: {
  tracks: TimelineTrack[];
  trackIndex: number;
}): number {
  let height = 0;
  for (let i = 0; i < trackIndex && i < tracks.length; i++) {
    height += TRACK_HEIGHTS[tracks[i].type] + TRACK_GAP;
  }
  return height;
}

// Get total tracks height
export function getTotalTracksHeight({
  tracks,
}: {
  tracks: TimelineTrack[];
}): number {
  return tracks.reduce(
    (acc, track, index) =>
      acc + TRACK_HEIGHTS[track.type] + (index < tracks.length - 1 ? TRACK_GAP : 0),
    0
  );
}

// Main hook for element interaction
export interface UseElementInteractionProps {
  zoomLevel: number;
  tracks: TimelineTrack[];
  tracksContainerRef: React.RefObject<HTMLDivElement | null>;
  tracksScrollRef: React.RefObject<HTMLDivElement | null>;
  onMoveElement: (params: {
    sourceTrackId: string;
    targetTrackId: string;
    elementId: string;
    newStartTime: number;
    createTrack?: { type: TrackType; index: number };
  }) => void;
  onSelectElement?: (elementId: string | null, trackId: string | null) => void;
}

export function useElementInteraction({
  zoomLevel,
  tracks,
  tracksContainerRef,
  tracksScrollRef,
  onMoveElement,
  onSelectElement,
}: UseElementInteractionProps) {
  const [dragState, setDragState] = useState<ElementDragState>(initialDragState);
  const [dropTarget, setDropTarget] = useState<DropTarget | null>(null);
  const [isPendingDrag, setIsPendingDrag] = useState(false);
  const pendingDragRef = useRef<PendingDragState | null>(null);
  const lastMouseXRef = useRef(0);
  const mouseDownLocationRef = useRef<{ x: number; y: number } | null>(null);

  const startDrag = useCallback(
    (params: {
      elementId: string;
      trackId: string;
      startMouseX: number;
      startMouseY: number;
      startElementTime: number;
      clickOffsetTime: number;
      initialCurrentTime: number;
      initialCurrentMouseY: number;
    }) => {
      setDragState({
        isDragging: true,
        elementId: params.elementId,
        trackId: params.trackId,
        startMouseX: params.startMouseX,
        startMouseY: params.startMouseY,
        startElementTime: params.startElementTime,
        clickOffsetTime: params.clickOffsetTime,
        currentTime: params.initialCurrentTime,
        currentMouseY: params.initialCurrentMouseY,
      });
    },
    []
  );

  const endDrag = useCallback(() => {
    setDragState(initialDragState);
    setDropTarget(null);
  }, []);

  // Handle mouse move during drag
  useEffect(() => {
    if (!dragState.isDragging && !isPendingDrag) return;

    const handleMouseMove = (e: MouseEvent) => {
      const { clientX, clientY } = e;
      const scrollContainer = tracksScrollRef.current;
      if (!scrollContainer) return;
      lastMouseXRef.current = clientX;

      // Check if we should start dragging (for pending drag)
      if (isPendingDrag && pendingDragRef.current) {
        const deltaX = Math.abs(clientX - pendingDragRef.current.startMouseX);
        const deltaY = Math.abs(clientY - pendingDragRef.current.startMouseY);
        if (deltaX > DRAG_THRESHOLD_PX || deltaY > DRAG_THRESHOLD_PX) {
          const scrollLeft = scrollContainer.scrollLeft;
          const mouseTime = getMouseTimeFromClientX({
            clientX,
            containerRect: scrollContainer.getBoundingClientRect(),
            zoomLevel,
            scrollLeft,
          });
          const adjustedTime = Math.max(0, mouseTime - pendingDragRef.current.clickOffsetTime);

          startDrag({
            ...pendingDragRef.current,
            initialCurrentTime: adjustedTime,
            initialCurrentMouseY: clientY,
          });
          pendingDragRef.current = null;
          setIsPendingDrag(false);
          return;
        }
        return;
      }

      // Update drag state
      if (!dragState.isDragging) return;

      const scrollLeft = scrollContainer.scrollLeft;
      const mouseTime = getMouseTimeFromClientX({
        clientX,
        containerRect: scrollContainer.getBoundingClientRect(),
        zoomLevel,
        scrollLeft,
      });
      const adjustedTime = Math.max(0, mouseTime - dragState.clickOffsetTime);

      setDragState((prev) => ({
        ...prev,
        currentTime: adjustedTime,
        currentMouseY: clientY,
      }));

      // Calculate drop target
      if (dragState.elementId && dragState.trackId) {
        const containerRect = tracksContainerRef.current?.getBoundingClientRect();
        if (!containerRect) return;

        const scrollTop = scrollContainer.scrollTop;
        const mouseX = clientX - containerRect.left + scrollLeft;
        const mouseY = clientY - containerRect.top + scrollTop;

        const sourceTrack = tracks.find((t) => t.id === dragState.trackId);
        const movingElement = sourceTrack?.elements.find((el) => el.id === dragState.elementId);
        if (!movingElement) return;

        const verticalDirection = getVerticalDragDirection({
          startMouseY: dragState.startMouseY,
          currentMouseY: clientY,
        });

        const target = computeDropTarget({
          elementType: movingElement.type,
          mouseX,
          mouseY,
          tracks,
          playheadTime: adjustedTime,
          isExternalDrop: false,
          elementDuration: movingElement.duration,
          pixelsPerSecond: PIXELS_PER_SECOND,
          zoomLevel,
          startTimeOverride: adjustedTime,
          excludeElementId: movingElement.id,
          verticalDragDirection: verticalDirection,
        });

        setDropTarget(target);
      }
    };

    document.addEventListener('mousemove', handleMouseMove);
    return () => document.removeEventListener('mousemove', handleMouseMove);
  }, [
    dragState.isDragging,
    dragState.clickOffsetTime,
    dragState.elementId,
    dragState.trackId,
    dragState.startMouseY,
    zoomLevel,
    tracks,
    tracksContainerRef,
    tracksScrollRef,
    isPendingDrag,
    startDrag,
  ]);

  // Handle mouse up (end drag)
  useEffect(() => {
    if (!dragState.isDragging) return;

    const handleMouseUp = (e: MouseEvent) => {
      const { clientX, clientY } = e;
      
      if (!dragState.elementId || !dragState.trackId) {
        endDrag();
        return;
      }

      // Check if it was just a click (not a drag)
      if (mouseDownLocationRef.current) {
        const deltaX = Math.abs(clientX - mouseDownLocationRef.current.x);
        const deltaY = Math.abs(clientY - mouseDownLocationRef.current.y);
        if (deltaX <= DRAG_THRESHOLD_PX && deltaY <= DRAG_THRESHOLD_PX) {
          mouseDownLocationRef.current = null;
          endDrag();
          return;
        }
      }

      // Get final drop target
      const scrollContainer = tracksScrollRef.current;
      const containerRect = tracksContainerRef.current?.getBoundingClientRect();
      if (!scrollContainer || !containerRect) {
        endDrag();
        return;
      }

      const sourceTrack = tracks.find((t) => t.id === dragState.trackId);
      const movingElement = sourceTrack?.elements.find((el) => el.id === dragState.elementId);
      if (!sourceTrack || !movingElement) {
        endDrag();
        return;
      }

      const scrollLeft = scrollContainer.scrollLeft;
      const scrollTop = scrollContainer.scrollTop;
      const mouseX = clientX - containerRect.left + scrollLeft;
      const mouseY = clientY - containerRect.top + scrollTop;

      const verticalDirection = getVerticalDragDirection({
        startMouseY: dragState.startMouseY,
        currentMouseY: clientY,
      });

      const finalTarget = computeDropTarget({
        elementType: movingElement.type,
        mouseX,
        mouseY,
        tracks,
        playheadTime: dragState.currentTime,
        isExternalDrop: false,
        elementDuration: movingElement.duration,
        pixelsPerSecond: PIXELS_PER_SECOND,
        zoomLevel,
        startTimeOverride: dragState.currentTime,
        excludeElementId: movingElement.id,
        verticalDragDirection: verticalDirection,
      });

      if (finalTarget) {
        if (finalTarget.isNewTrack) {
          // Create new track and move element
          const newTrackId = `track-${Date.now()}`;
          onMoveElement({
            sourceTrackId: dragState.trackId,
            targetTrackId: newTrackId,
            elementId: dragState.elementId,
            newStartTime: dragState.currentTime,
            createTrack: { type: sourceTrack.type, index: finalTarget.trackIndex },
          });
        } else {
          // Move to existing track
          const targetTrack = tracks[finalTarget.trackIndex];
          if (targetTrack) {
            onMoveElement({
              sourceTrackId: dragState.trackId,
              targetTrackId: targetTrack.id,
              elementId: dragState.elementId,
              newStartTime: dragState.currentTime,
            });
          }
        }
      }

      endDrag();
    };

    document.addEventListener('mouseup', handleMouseUp);
    return () => document.removeEventListener('mouseup', handleMouseUp);
  }, [
    dragState.isDragging,
    dragState.elementId,
    dragState.trackId,
    dragState.currentTime,
    dragState.startMouseY,
    zoomLevel,
    tracks,
    tracksContainerRef,
    tracksScrollRef,
    onMoveElement,
    endDrag,
  ]);

  // Handle pending drag mouse up
  useEffect(() => {
    if (!isPendingDrag) return;

    const handleMouseUp = () => {
      pendingDragRef.current = null;
      setIsPendingDrag(false);
    };

    document.addEventListener('mouseup', handleMouseUp);
    return () => document.removeEventListener('mouseup', handleMouseUp);
  }, [isPendingDrag]);

  // Handle element mouse down
  const handleElementMouseDown = useCallback(
    (
      e: React.MouseEvent,
      element: TimelineElement,
      track: TimelineTrack
    ) => {
      if (e.button !== 0) return; // Only left click
      e.stopPropagation();

      mouseDownLocationRef.current = { x: e.clientX, y: e.clientY };

      const elementRect = e.currentTarget.getBoundingClientRect();
      const clickOffsetTime = getClickOffsetTime({
        clientX: e.clientX,
        elementRect,
        zoomLevel,
      });

      pendingDragRef.current = {
        elementId: element.id,
        trackId: track.id,
        startMouseX: e.clientX,
        startMouseY: e.clientY,
        startElementTime: element.startTime,
        clickOffsetTime,
      };
      setIsPendingDrag(true);

      onSelectElement?.(element.id, track.id);
    },
    [zoomLevel, onSelectElement]
  );

  // Handle element click
  const handleElementClick = useCallback(
    (
      e: React.MouseEvent,
      element: TimelineElement,
      track: TimelineTrack
    ) => {
      e.stopPropagation();

      // Check if it was a drag or click
      if (mouseDownLocationRef.current) {
        const deltaX = Math.abs(e.clientX - mouseDownLocationRef.current.x);
        const deltaY = Math.abs(e.clientY - mouseDownLocationRef.current.y);
        if (deltaX > DRAG_THRESHOLD_PX || deltaY > DRAG_THRESHOLD_PX) {
          mouseDownLocationRef.current = null;
          return;
        }
      }

      onSelectElement?.(element.id, track.id);
    },
    [onSelectElement]
  );

  return {
    dragState,
    dropTarget,
    handleElementMouseDown,
    handleElementClick,
    lastMouseXRef,
  };
}
