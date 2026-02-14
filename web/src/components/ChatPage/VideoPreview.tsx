import React, { useEffect, useRef, useState } from 'react';
import { AVCanvas } from '@webav/av-canvas';

interface VideoPreviewProps {
  currentTime: number;
  isPlaying: boolean;
  onPlayPause: () => void;
  onSeek: (time: number) => void;
  duration: number;
  width?: number;
  height?: number;
  onCanvasReady?: (canvas: AVCanvas) => void;
}

const VideoPreview: React.FC<VideoPreviewProps> = ({
  duration,
  width = 1920,
  height = 1080,
  onCanvasReady,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const wrapperRef = useRef<HTMLDivElement>(null);
  const avCanvasRef = useRef<AVCanvas | null>(null);
  const [canvasInitialized, setCanvasInitialized] = useState(false);
  const [scale, setScale] = useState(1);

  // Calculate scale to fit canvas in viewport
  useEffect(() => {
    const calculateScale = () => {
      if (!wrapperRef.current) return;

      const wrapper = wrapperRef.current;
      // Account for padding (p-8 = 32px on each side = 64px total)
      const padding = 64;
      const availableWidth = wrapper.clientWidth - padding;
      const availableHeight = wrapper.clientHeight - padding;

      // Calculate scale to fit while maintaining aspect ratio
      const scaleX = availableWidth / width;
      const scaleY = availableHeight / height;
      const newScale = Math.min(scaleX, scaleY, 1); // Don't scale up, max 1

      setScale(newScale);
    };

    calculateScale();

    // Recalculate on window resize
    window.addEventListener('resize', calculateScale);
    return () => window.removeEventListener('resize', calculateScale);
  }, [width, height]);

  // Initialize AVCanvas
  useEffect(() => {
    if (!containerRef.current || avCanvasRef.current) return;

    const canvas = new AVCanvas(containerRef.current, {
      bgColor: '#000000',
      width,
      height,
    });

    avCanvasRef.current = canvas;
    setCanvasInitialized(true);

    if (onCanvasReady) {
      onCanvasReady(canvas);
    }

    return () => {
      if (avCanvasRef.current) {
        avCanvasRef.current.destroy();
        avCanvasRef.current = null;
      }
    };
  }, [width, height, onCanvasReady]);

  return (
    <div className="flex flex-col h-full bg-[#0a0a0a]">
      {/* Header */}
      <div className="py-4 px-6 border-b border-gray-800 bg-[#1a1a1a]">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-bold text-white">预览</h3>
          <div className="flex items-center gap-4">
            <div className="text-sm text-gray-400">
              <span className="font-semibold">画布:</span> {width} × {height}
            </div>
            <div className="text-sm text-gray-400">
              <span className="font-semibold">缩放:</span> {Math.round(scale * 100)}%
            </div>
            <div className="text-sm text-gray-400">
              <span className="font-semibold">时长:</span> {formatTimeShort(duration)}
            </div>
          </div>
        </div>
      </div>

      {/* Canvas Area */}
      <div
        ref={wrapperRef}
        className="flex-1 flex items-center justify-center p-8 bg-gradient-radial from-[#1a1a1a] to-[#0a0a0a] overflow-hidden"
      >
        <div
          className="relative rounded-2xl border-2 border-gray-800 overflow-hidden shadow-[0_20px_60px_rgba(0,0,0,0.9)]"
          style={{
            width: `${width * scale}px`,
            height: `${height * scale}px`,
          }}
        >
          {/* Corner decorations */}
          {['top-left', 'top-right', 'bottom-left', 'bottom-right'].map((corner) => (
            <div
              key={corner}
              className={`absolute w-6 h-6 border-2 border-cyan-500 opacity-30 z-10 ${
                corner === 'top-left'
                  ? 'top-2 left-2 border-r-0 border-b-0'
                  : corner === 'top-right'
                  ? 'top-2 right-2 border-l-0 border-b-0'
                  : corner === 'bottom-left'
                  ? 'bottom-2 left-2 border-r-0 border-t-0'
                  : 'bottom-2 right-2 border-l-0 border-t-0'
              }`}
            />
          ))}

          {/* Canvas Container - AVCanvas will mount here */}
          <div
            ref={containerRef}
            style={{
              width: `${width}px`,
              height: `${height}px`,
              transform: `scale(${scale})`,
              transformOrigin: 'top left',
              filter: 'drop-shadow(0 0 30px rgba(6, 182, 212, 0.3))',
            }}
          />

          {/* Overlay when no content */}
          {!canvasInitialized && (
            <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/50 backdrop-blur-sm">
              <div className="w-20 h-20 rounded-full bg-gradient-to-br from-blue-500 to-cyan-500 opacity-20 flex items-center justify-center mb-4">
                <span className="text-4xl">🎬</span>
              </div>
              <div className="text-center">
                <div className="text-white text-sm mb-2">正在初始化画布...</div>
                <div className="text-gray-400 text-xs">
                  添加媒体到时间轴以预览
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

function formatTimeShort(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

export default VideoPreview;
