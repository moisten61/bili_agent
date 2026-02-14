import React, { useState, useRef, useEffect, forwardRef, useImperativeHandle } from 'react';
import { videoClipsAPI, VideoClip, chatAPI } from '../../services/api';

// 数据接口定义
interface Caption {
  inPointMs: number;
  outPointMs: number;
  durationMs: number;
  content: string;
  fontSize: number;
  fontColor: string;
  outlineColor: string;
  outlineThick: number;
}

interface Media {
  trimInMs: number;
  trimOutMs: number;
  durationMs: number;
  description: string;
  displayName: string;
  url: string;
  clipId: string;
  inAnimation: { id: number; url: string };
  speedRate: number;
}

interface Audio {
  trimInMs: number;
  trimOutMs: number;
  durationMs: number;
  description: string;
  displayName: string;
  url: string;
  voiceId: string;
  voiceName: string;
  speedRate: number;
}

interface Shot {
  media: Media;
  audio: Audio;
  caption: Caption[];
}

interface VideoData {
  version: number;
  aspectRatio: number;
  totalSize: number;
  is_set_bgm: number;
  bgm_volume: number;
  shots: Shot[];
}

// API基础地址
const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : '';

// 将 VideoClip 转换为 Shot 格式
const convertClipsToShots = (clips: VideoClip[]): Shot[] => {
  return clips.map((clip, index) => {
    const metadata = clip.metadata || {};
    const audioMeta = metadata.audio_meta || [];
    
    // 构建字幕数组
    const captions: Caption[] = audioMeta.map((meta: { start_time: number; end_time: number; text: string }) => ({
      inPointMs: meta.start_time,
      outPointMs: meta.end_time,
      durationMs: meta.end_time - meta.start_time,
      content: meta.text,
      fontSize: 42,
      fontColor: "#FFFFFF",
      outlineColor: "#000000",
      outlineThick: 80
    }));

    return {
      media: {
        trimInMs: 0,
        trimOutMs: clip.duration_ms,
        durationMs: clip.duration_ms,
        description: clip.text,
        displayName: clip.clip_number,
        url: metadata.video_url || clip.thumbnail_url || '',
        clipId: `clip_${clip.clip_id || index}`,
        inAnimation: { id: 0, url: "" },
        speedRate: 1
      },
      audio: {
        trimInMs: 0,
        trimOutMs: clip.duration_ms,
        durationMs: clip.duration_ms,
        description: "",
        displayName: "",
        url: metadata.audio_url || '',
        voiceId: "male-qn-jingying",
        voiceName: "生动解说",
        speedRate: 1
      },
      caption: captions.length > 0 ? captions : [{
        inPointMs: 0,
        outPointMs: clip.duration_ms,
        durationMs: clip.duration_ms,
        content: clip.text,
        fontSize: 42,
        fontColor: "#FFFFFF",
        outlineColor: "#000000",
        outlineThick: 80
      }]
    };
  });
};

// 创建空的 VideoData
const createEmptyVideoData = (): VideoData => ({
  version: 1,
  aspectRatio: 2,
  totalSize: 0,
  is_set_bgm: 1,
  bgm_volume: 30,
  shots: []
});

// 格式化时间 (毫秒 -> HH:MM:SS)
const formatTime = (ms: number): string => {
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours > 0) {
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
  }
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
};

// 格式化短时间 (毫秒 -> M:SS)
const formatShortTime = (ms: number): string => {
  const totalSeconds = Math.floor(ms / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${seconds.toString().padStart(2, '0')}`;
};

// 代理URL转换（仅开发环境需要代理）
const getProxyUrl = (url: string): string => {
  if (!url) return '';
  // 只有开发环境才需要代理
  if (import.meta.env.DEV && (url.includes('boss.hdslb.com') || url.includes('hdslb.com'))) {
    return `${API_BASE}/proxy/media?url=${encodeURIComponent(url)}`;
  }
  return url;
};

export interface VideoEditorRef {
  addImageFromUrl: (url: string) => Promise<void>;
  addVideoFromUrl: (url: string) => Promise<void>;
  addMediaFromUrl: (url: string, type: 'image' | 'video' | 'audio') => Promise<void>;
}

interface VideoEditorProps {
  onClose?: () => void;
  showUploadArea?: boolean;
}

const VideoEditor = forwardRef<VideoEditorRef, VideoEditorProps>(({ onClose }, ref) => {
  const [data, setData] = useState<VideoData>(createEmptyVideoData());
  const [isLoading, setIsLoading] = useState(true);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0); // 当前分镜内的时间（毫秒）
  const [globalTime, setGlobalTime] = useState(0); // 全局时间（毫秒）
  const [generatingProgress] = useState(30);
  const [showTranscript, setShowTranscript] = useState(true); // 文稿字幕面板显示状态
  const videoRef = useRef<HTMLVideoElement>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const timelineRef = useRef<HTMLDivElement>(null);

  // 从 API 加载视频分镜数据
  useEffect(() => {
    const loadVideoClips = async () => {
      const sessionId = chatAPI.getCurrentSessionId();
      if (!sessionId) {
        console.log('📹 No session ID, showing empty editor');
        setIsLoading(false);
        return;
      }

      try {
        console.log('📹 Loading video clips for session:', sessionId);
        const clips = await videoClipsAPI.getClips(sessionId);
        console.log('📹 Loaded clips:', clips.length);

        if (clips.length > 0) {
          const shots = convertClipsToShots(clips);
          setData({
            version: 1,
            aspectRatio: 2,
            totalSize: 0,
            is_set_bgm: 1,
            bgm_volume: 30,
            shots
          });
        }
      } catch (error) {
        console.error('Failed to load video clips:', error);
      } finally {
        setIsLoading(false);
      }
    };

    loadVideoClips();
  }, []);

  // 计算总时长（所有分镜时长之和）
  const totalDuration = data.shots.reduce((sum, shot) => sum + shot.media.durationMs, 0);

  // 计算每个分镜的起始时间
  const shotStartTimes = data.shots.reduce<number[]>((acc, _shot, index) => {
    if (index === 0) {
      acc.push(0);
    } else {
      acc.push(acc[index - 1] + data.shots[index - 1].media.durationMs);
    }
    return acc;
  }, []);

  // 当前分镜
  const currentShot = data.shots[selectedIndex];

  // 当前字幕（根据播放时间）
  const getCurrentCaption = (): string => {
    if (!currentShot) return '';
    const caption = currentShot.caption.find(
      c => currentTime >= c.inPointMs && currentTime < c.outPointMs
    );
    return caption?.content || '';
  };

  // 播放/暂停
  const togglePlay = () => {
    if (videoRef.current) {
      if (isPlaying) {
        videoRef.current.pause();
        audioRef.current?.pause();
      } else {
        videoRef.current.play();
        audioRef.current?.play();
      }
      setIsPlaying(!isPlaying);
    }
  };

  // 切换分镜
  const selectShot = (index: number) => {
    setSelectedIndex(index);
    setCurrentTime(0);
    setGlobalTime(shotStartTimes[index]);
    setIsPlaying(false);
    if (videoRef.current) {
      videoRef.current.currentTime = 0;
      videoRef.current.pause();
    }
    if (audioRef.current) {
      audioRef.current.currentTime = 0;
      audioRef.current.pause();
    }
  };

  // 上一个/下一个
  const prevShot = () => {
    if (selectedIndex > 0) {
      selectShot(selectedIndex - 1);
    }
  };

  const nextShot = () => {
    if (selectedIndex < data.shots.length - 1) {
      selectShot(selectedIndex + 1);
    }
  };

  // 视频时间更新
  const handleTimeUpdate = () => {
    if (videoRef.current) {
      const timeMs = videoRef.current.currentTime * 1000;
      setCurrentTime(timeMs);
      setGlobalTime(shotStartTimes[selectedIndex] + timeMs);
    }
  };

  // 视频播放结束，自动播放下一个
  const handleVideoEnded = () => {
    if (selectedIndex < data.shots.length - 1) {
      // 自动播放下一个分镜
      const nextIndex = selectedIndex + 1;
      setSelectedIndex(nextIndex);
      setCurrentTime(0);
      setGlobalTime(shotStartTimes[nextIndex]);
      
      // 等待视频源更新后播放
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.currentTime = 0;
          videoRef.current.play();
        }
        if (audioRef.current) {
          audioRef.current.currentTime = 0;
          audioRef.current.play();
        }
      }, 100);
    } else {
      // 最后一个分镜播放完毕
      setIsPlaying(false);
    }
  };

  // 进度条点击跳转
  const handleProgressClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const percentage = clickX / rect.width;
    const targetTime = percentage * totalDuration;

    // 找到对应的分镜
    let targetIndex = 0;
    let accumulatedTime = 0;
    for (let i = 0; i < data.shots.length; i++) {
      if (targetTime < accumulatedTime + data.shots[i].media.durationMs) {
        targetIndex = i;
        break;
      }
      accumulatedTime += data.shots[i].media.durationMs;
    }

    const timeInShot = targetTime - accumulatedTime;
    
    setSelectedIndex(targetIndex);
    setCurrentTime(timeInShot);
    setGlobalTime(targetTime);

    if (videoRef.current) {
      videoRef.current.currentTime = timeInShot / 1000;
    }
    if (audioRef.current) {
      audioRef.current.currentTime = timeInShot / 1000;
    }
  };

  // 暴露方法给父组件
  useImperativeHandle(ref, () => ({
    addImageFromUrl: async () => { console.log('addImageFromUrl not implemented in simple mode'); },
    addVideoFromUrl: async () => { console.log('addVideoFromUrl not implemented in simple mode'); },
    addMediaFromUrl: async () => { console.log('addMediaFromUrl not implemented in simple mode'); },
  }));

  // 同步音视频播放
  useEffect(() => {
    if (audioRef.current && videoRef.current) {
      audioRef.current.currentTime = videoRef.current.currentTime;
    }
  }, [selectedIndex]);

  // 加载中状态
  if (isLoading) {
    return (
      <div className="flex flex-col h-full bg-[#1a1a1a] items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="w-12 h-12 border-4 border-purple-500 border-t-transparent rounded-full animate-spin"></div>
          <p className="text-gray-400 text-sm">加载视频数据中...</p>
        </div>
      </div>
    );
  }

  // 无数据状态
  if (data.shots.length === 0) {
    return (
      <div className="flex flex-col h-full bg-[#1a1a1a] items-center justify-center">
        <div className="flex flex-col items-center gap-4 text-center px-8">
          <svg className="w-16 h-16 text-gray-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <h3 className="text-white text-lg font-medium">暂无视频分镜</h3>
          <p className="text-gray-500 text-sm max-w-md">
            请先在聊天中确认创作规划书，AI 将自动生成视频分镜数据
          </p>
          {onClose && (
            <button
              onClick={onClose}
              className="mt-4 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg text-sm transition-colors"
            >
              返回聊天
            </button>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-[#1a1a1a]">
      {/* 主内容区域 */}
      <div className="flex flex-1 overflow-hidden">
        {/* 左侧 - 文稿字幕面板 */}
        {showTranscript && (
          <div className="w-[280px] border-r border-[#2a2a2a] flex flex-col">
            {/* 面板头部 */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-[#2a2a2a]">
              <div>
                <h2 className="text-white text-sm font-medium">文稿字幕</h2>
                <p className="text-gray-500 text-xs mt-0.5">
                  分镜总数 {data.shots.length} &nbsp;|&nbsp; 总时长 {formatTime(totalDuration)}
                </p>
              </div>
              <button onClick={() => setShowTranscript(false)} className="text-gray-400 hover:text-white p-1" title="收起面板">
                <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M15 18l-6-6 6-6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
            </div>

            {/* 分镜列表 */}
            <div className="flex-1 overflow-y-auto">
              {data.shots.map((shot, index) => (
                <div
                  key={index}
                  onClick={() => selectShot(index)}
                  className={`px-4 py-3 border-b border-[#2a2a2a] cursor-pointer transition-colors ${
                    selectedIndex === index
                      ? 'bg-[#2d2d3d] border-l-2 border-l-purple-500'
                      : 'hover:bg-[#222]'
                  }`}
                >
                  {/* 分镜编号 */}
                  <div className="flex items-center gap-2 mb-2">
                    <span className={`text-xs px-2 py-0.5 rounded ${
                      selectedIndex === index
                        ? 'bg-purple-500/20 text-purple-400'
                        : 'bg-[#333] text-gray-400'
                    }`}>
                      分镜{String(index + 1).padStart(2, '0')}
                    </span>
                    <span className="text-gray-500 text-xs">
                      {formatShortTime(shot.media.durationMs)}
                    </span>
                  </div>

                  {/* 字幕内容 */}
                  <div className="space-y-1">
                    {shot.caption.slice(0, 3).map((cap, capIndex) => (
                      <p key={capIndex} className="text-gray-300 text-sm leading-relaxed line-clamp-1">
                        {cap.content}
                      </p>
                    ))}
                    {shot.caption.length > 3 && (
                      <p className="text-gray-500 text-xs">...还有 {shot.caption.length - 3} 条字幕</p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 收起状态下的展开按钮 */}
        {!showTranscript && (
          <button
            onClick={() => setShowTranscript(true)}
            className="w-8 bg-[#1a1a1a] border-r border-[#2a2a2a] flex items-center justify-center hover:bg-[#222] transition-colors"
            title="展开文稿字幕"
          >
            <svg className="w-4 h-4 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M9 18l6-6-6-6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        )}

        {/* 中间 - 视频预览区 */}
        <div className="flex-1 flex flex-col bg-[#0d0d0d] min-w-0 overflow-hidden">
          {/* 视频预览 */}
          <div className="flex-1 flex items-center justify-center relative min-h-0 overflow-hidden">
            {/* 视频播放器 */}
            <div className="relative max-w-[80%] max-h-[90%] aspect-video">
              <video
                ref={videoRef}
                src={currentShot ? getProxyUrl(currentShot.media.url) : ''}
                className="w-full h-full rounded-lg bg-black"
                onTimeUpdate={handleTimeUpdate}
                onEnded={handleVideoEnded}
                playsInline
              />
              {/* 隐藏音频 */}
              <audio
                ref={audioRef}
                src={currentShot ? getProxyUrl(currentShot.audio.url) : ''}
              />

              {/* 字幕显示 */}
              <div className="absolute bottom-8 left-0 right-0 text-center pointer-events-none">
                <span className="px-4 py-2 bg-black/70 text-white text-lg rounded">
                  {getCurrentCaption()}
                </span>
              </div>
            </div>
          </div>

          {/* 播放控制栏 */}
          <div className="h-14 bg-[#1a1a1a] border-t border-[#2a2a2a] flex items-center px-6 relative">
            {/* 左侧：生成进度指示 */}
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-purple-500 animate-pulse"></div>
              <span className="text-gray-400 text-sm">生成中...{generatingProgress}%</span>
            </div>

            {/* 中间：播放控制按钮（绝对居中） */}
            <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 flex items-center gap-4">
              <button onClick={prevShot} className="text-gray-400 hover:text-white transition-colors p-2">
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M6 6h2v12H6zm3.5 6l8.5 6V6z" />
                </svg>
              </button>
              <button
                onClick={togglePlay}
                className="w-10 h-10 rounded-full bg-white flex items-center justify-center hover:bg-gray-200 transition-colors"
              >
                {isPlaying ? (
                  <svg className="w-5 h-5 text-black" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z" />
                  </svg>
                ) : (
                  <svg className="w-5 h-5 text-black ml-0.5" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M8 5v14l11-7z" />
                  </svg>
                )}
              </button>
              <button onClick={nextShot} className="text-gray-400 hover:text-white transition-colors p-2">
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M6 18l8.5-6L6 6v12zM16 6v12h2V6h-2z" />
                </svg>
              </button>
              {/* 时间显示 */}
              <div className="ml-2 text-gray-400 text-sm font-mono">
                {formatTime(globalTime)} / {formatTime(totalDuration)}
              </div>
            </div>

            {/* 右侧工具按钮 */}
            <div className="ml-auto flex items-center gap-2">
              <button className="text-gray-400 hover:text-white p-2 transition-colors" title="字幕">
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="2" y="4" width="20" height="16" rx="2" />
                  <path d="M7 15h10M7 11h6" />
                </svg>
              </button>
              <button className="text-gray-400 hover:text-white p-2 transition-colors" title="全屏">
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3" />
                </svg>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* 底部时间轴 - 横向分镜列表 */}
      <div className="h-32 bg-[#141414] border-t border-[#2a2a2a] flex flex-col">
        {/* 进度条 */}
        <div 
          className="h-1 bg-[#333] cursor-pointer mx-4 mt-2 rounded-full"
          onClick={handleProgressClick}
        >
          <div
            className="h-full bg-purple-500 rounded-full relative"
            style={{ width: `${(globalTime / totalDuration) * 100}%` }}
          >
            {/* 播放头 */}
            <div className="absolute right-0 top-1/2 -translate-y-1/2 w-3 h-3 bg-white rounded-full shadow-lg transform translate-x-1/2" />
          </div>
        </div>

        {/* 分镜缩略图列表 */}
        <div 
          ref={timelineRef}
          className="flex-1 flex items-center px-4 overflow-x-auto gap-2 py-2"
        >
          {data.shots.map((shot, index) => (
            <div
              key={index}
              onClick={() => selectShot(index)}
              className={`flex-shrink-0 cursor-pointer transition-all ${
                selectedIndex === index
                  ? 'ring-2 ring-purple-500 ring-offset-2 ring-offset-[#141414]'
                  : 'opacity-70 hover:opacity-100'
              }`}
            >
              {/* 缩略图容器 */}
              <div className="relative w-24 h-16 bg-[#2a2a2a] rounded overflow-hidden">
                <video
                  src={getProxyUrl(shot.media.url)}
                  className="w-full h-full object-cover"
                  muted
                  preload="metadata"
                />
                {/* 时长标签 */}
                <div className="absolute bottom-1 right-1 bg-black/70 text-white text-xs px-1.5 py-0.5 rounded">
                  {formatShortTime(shot.media.durationMs)}
                </div>
                {/* 当前播放指示 */}
                {selectedIndex === index && isPlaying && (
                  <div className="absolute inset-0 bg-purple-500/20 flex items-center justify-center">
                    <div className="w-6 h-6 rounded-full bg-white/90 flex items-center justify-center">
                      <svg className="w-3 h-3 text-purple-600" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z" />
                      </svg>
                    </div>
                  </div>
                )}
              </div>
              {/* 分镜编号 */}
              <div className="text-center mt-1">
                <span className={`text-xs ${selectedIndex === index ? 'text-purple-400' : 'text-gray-500'}`}>
                  分镜{String(index + 1).padStart(2, '0')}
                </span>
              </div>
            </div>
          ))}

          {/* 占位 - 未生成的分镜 */}
          {[4, 5, 6, 7, 8].map((num) => (
            <div key={num} className="flex-shrink-0 opacity-40">
              <div className="relative w-24 h-16 bg-[#2a2a2a] rounded overflow-hidden flex items-center justify-center border border-dashed border-gray-600">
                <svg className="w-6 h-6 text-gray-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1">
                  <rect x="3" y="3" width="18" height="18" rx="2" />
                  <path d="M12 8v8M8 12h8" />
                </svg>
              </div>
              <div className="text-center mt-1">
                <span className="text-gray-600 text-xs">分镜{String(num).padStart(2, '0')}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
});

VideoEditor.displayName = 'VideoEditor';

export default VideoEditor;
