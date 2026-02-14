import React, { useState } from 'react';

interface ChatInputProps {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
  compact?: boolean;
}

const ChatInput: React.FC<ChatInputProps> = ({
  onSend,
  disabled = false,
  placeholder = '输入你的想法',
  compact = false,
}) => {
  const [message, setMessage] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (message.trim() && !disabled) {
      onSend(message.trim());
      setMessage('');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <form onSubmit={handleSubmit} className={compact ? "relative z-10" : "p-4 relative z-10"}>
      <div className={`flex items-center gap-2 bg-bg-tertiary/80 backdrop-blur-sm rounded-2xl border border-border-default/50 ${compact ? 'px-3 py-2' : 'px-4 py-3'}`}>
        {/* Attachment Button - 隐藏在compact模式 */}
        {!compact && (
          <button
            type="button"
            className="w-8 h-8 flex items-center justify-center rounded-lg bg-bg-secondary/80 text-text-secondary hover:text-text-primary hover:bg-bg-secondary transition-colors"
          >
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="12" y1="5" x2="12" y2="19" strokeLinecap="round"/>
              <line x1="5" y1="12" x2="19" y2="12" strokeLinecap="round"/>
            </svg>
          </button>
        )}

        {/* Input */}
        <input
          type="text"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          className={`flex-1 bg-transparent outline-none text-text-primary placeholder-text-secondary/60 ${compact ? 'text-xs' : 'text-sm'}`}
        />

        {/* Send Button */}
        <button
          type="submit"
          disabled={!message.trim() || disabled}
          className={`rounded-full flex items-center justify-center transition-all duration-200 ${
            compact ? 'w-7 h-7' : 'w-10 h-10'
          } ${
            message.trim() && !disabled
              ? 'bg-gradient-to-r from-accent-purple to-accent-blue text-white shadow-lg shadow-accent-purple/25'
              : 'bg-bg-secondary/80 text-text-secondary/50'
          }`}
        >
          <svg
            className={compact ? "w-4 h-4" : "w-5 h-5"}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <line x1="12" y1="19" x2="12" y2="5" />
            <polyline points="5 12 12 5 19 12" />
          </svg>
        </button>
      </div>
    </form>
  );
};

export default ChatInput;
