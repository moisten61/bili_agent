import React, { useState } from 'react';

interface InputSectionProps {
  onSubmit: (content: string) => void;
  isLoading?: boolean;
}

const InputSection: React.FC<InputSectionProps> = ({ onSubmit, isLoading = false }) => {
  const [content, setContent] = useState('');
  const [activeTab, setActiveTab] = useState<'input' | 'upload'>('input');
  const [materialType, setMaterialType] = useState('video');
  const [voiceType, setVoiceType] = useState('male');

  const handleSubmit = () => {
    if (content.trim() && !isLoading) {
      onSubmit(content);
    }
  };

  const suggestions = [
    '花生AI的介绍视频',
    '解析显示器色彩原理',
    '分析最近国际经济形式',
    '什么是新丝绸之路',
  ];

  return (
    <div className="w-full max-w-2xl mx-auto relative">
      {/* Background Glow - 顶部紫色光晕 */}
      <div className="absolute -top-20 left-1/2 -translate-x-1/2 w-[600px] h-[200px] bg-gradient-to-b from-purple-500/30 via-pink-500/20 to-transparent blur-3xl pointer-events-none" />
      
      {/* Input Card */}
      <div className="relative bg-[#1c1c1e] border border-[#3a3a3c] rounded-2xl overflow-hidden shadow-2xl">
        {/* Tabs */}
        <div className="flex gap-2 p-3 pb-0">
          <button
            onClick={() => setActiveTab('input')}
            className={`px-4 py-2 text-sm font-medium rounded-lg transition-all ${
              activeTab === 'input'
                ? 'text-text-primary bg-[#3a3a3c]'
                : 'text-text-secondary hover:text-text-primary'
            }`}
          >
            输入文稿
          </button>
          <button
            onClick={() => setActiveTab('upload')}
            className={`px-4 py-2 text-sm font-medium rounded-lg transition-all ${
              activeTab === 'upload'
                ? 'text-text-primary bg-[#3a3a3c]'
                : 'text-text-secondary hover:text-text-primary'
            }`}
          >
            上传文稿
          </button>
        </div>

        {/* Content Area */}
        <div className="px-4 py-3">
          {activeTab === 'input' ? (
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="输入/粘贴你的视频文稿，最多1000字"
              className="w-full h-20 bg-transparent text-text-primary placeholder-text-secondary/50 outline-none resize-none text-sm leading-relaxed"
              maxLength={1000}
            />
          ) : (
            <div className="h-20 flex items-center justify-center border-2 border-dashed border-[#3a3a3c] rounded-xl">
              <div className="text-center">
                <span className="text-2xl">📄</span>
                <p className="text-text-secondary/60 text-sm mt-2">点击或拖拽上传文档</p>
              </div>
            </div>
          )}
        </div>

        {/* Bottom Options */}
        <div className="px-4 pb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            {/* Material Type */}
            <button className="bg-[#2c2c2e] border border-[#3a3a3c] rounded-lg px-3 py-1.5 text-sm text-text-primary hover:bg-[#3a3a3c] transition-colors flex items-center gap-1.5">
              <span className="w-5 h-5 bg-gradient-to-br from-purple-500 to-pink-500 rounded flex items-center justify-center text-xs">🎬</span>
              <span>视频素材画面</span>
              <span className="text-xs text-text-secondary ml-1">▾</span>
            </button>

            {/* Attachment Button */}
            <button className="p-2 bg-[#2c2c2e] border border-[#3a3a3c] rounded-lg text-text-secondary hover:text-text-primary hover:bg-[#3a3a3c] transition-colors">
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>

            {/* Voice Type */}
            <button className="bg-[#2c2c2e] border border-[#3a3a3c] rounded-lg px-3 py-1.5 text-sm text-text-primary hover:bg-[#3a3a3c] transition-colors flex items-center gap-1.5">
              <span>🎤</span>
              <span>配音</span>
              <span className="text-text-secondary/70">幽默小哥</span>
              <span className="text-xs text-text-secondary ml-1">▾</span>
            </button>
          </div>

          {/* Submit Button */}
          <button
            onClick={handleSubmit}
            disabled={!content.trim() || isLoading}
            className={`px-4 py-2 rounded-lg font-medium transition-all duration-200 flex items-center gap-1.5 text-sm ${
              content.trim() && !isLoading
                ? 'bg-gradient-to-r from-purple-500 to-blue-500 text-white hover:opacity-90 shadow-lg shadow-purple-500/25'
                : 'bg-[#2c2c2e] text-text-secondary/40 cursor-not-allowed'
            }`}
          >
            {isLoading ? (
              <>
                <span className="animate-spin">⏳</span>
                处理中...
              </>
            ) : (
              <>
                <span>✨</span>
                创建
              </>
            )}
          </button>
        </div>
      </div>

      {/* Suggestions */}
      <div className="flex flex-wrap gap-2.5 mt-6 justify-center relative z-10">
        {suggestions.map((suggestion, index) => (
          <button
            key={index}
            onClick={() => setContent(suggestion)}
            className="px-4 py-2 bg-[#1c1c1e]/80 backdrop-blur-sm border border-[#3a3a3c] rounded-full text-sm text-text-secondary hover:text-text-primary hover:border-purple-500/50 hover:bg-[#2c2c2e] transition-all duration-200"
          >
            {suggestion}
          </button>
        ))}
      </div>
    </div>
  );
};

export default InputSection;
