import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Sidebar from './Sidebar';
import InputSection from './InputSection';
import { chatAPI } from '../../services/api';

const HomePage: React.FC = () => {
  const navigate = useNavigate();
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (content: string) => {
    setIsLoading(true);

    try {
      // Reset session for new creation
      chatAPI.resetSession();

      // Navigate to chat page immediately with the initial message
      navigate('/chat', { state: { initialMessage: content } });
    } catch (error) {
      console.error('Failed to create project:', error);
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-gradient-to-b from-purple-900/20 via-bg-primary to-bg-primary relative">
      {/* Floating Sidebar */}
      <Sidebar activeItem="home" />

      {/* Main Content */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <header className="h-16 flex items-center justify-between px-6">
          {/* Logo */}
          <div className="flex items-center gap-2">
            <span className="text-2xl">🥜</span>
            <span className="text-xl font-bold text-text-primary">花生</span>
          </div>

          {/* Right Actions */}
          <div className="flex items-center gap-4">
            <button className="px-4 py-2 bg-gradient-to-r from-accent-purple to-accent-blue rounded-lg text-white text-sm font-medium flex items-center gap-2 hover:opacity-90 transition-opacity">
              <span>✨</span>
              开通套餐
            </button>
            <div className="w-8 h-8 rounded-full bg-bg-tertiary flex items-center justify-center">
              <span>👤</span>
            </div>
          </div>
        </header>

        {/* Content Area */}
        <main className="flex-1 flex flex-col items-center justify-center overflow-auto px-6 -mt-16">
          {/* Hero Section */}
          <div className="text-center mb-10">
            <h1 className="text-5xl md:text-6xl font-bold mb-5 leading-tight">
              穿越到影像的<span className="gradient-text">世界</span>
            </h1>
            <p className="text-text-secondary text-base md:text-lg">
              即刻成片，让每个观点都被看见
            </p>
          </div>

          {/* Input Section */}
          <InputSection onSubmit={handleSubmit} isLoading={isLoading} />
        </main>

        {/* Microphone Entry Button */}
        <button
          onClick={() => navigate('/chat')}
          className="fixed bottom-6 right-6 w-14 h-14 bg-bg-secondary rounded-full flex items-center justify-center shadow-lg hover:scale-110 transition-transform border border-border-default"
          title="语音输入"
        >
          <span className="text-2xl">🎤</span>
        </button>

        {/* Skills Management Entry Button */}
        <button
          onClick={() => navigate('/skills')}
          className="fixed bottom-6 right-24 w-14 h-14 bg-bg-secondary rounded-full flex items-center justify-center shadow-lg hover:scale-110 transition-transform border border-border-default"
          title="Skills 管理"
        >
          <span className="text-2xl">⚙️</span>
        </button>
      </div>
    </div>
  );
};

export default HomePage;
