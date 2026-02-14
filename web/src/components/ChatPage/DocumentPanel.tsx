import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { fileAPI } from '../../services/api';

interface DocumentPanelProps {
  filename: string;
  fileType: string;
  content: string;
  isWriting: boolean;
  fileUrl?: string | null;
  onClose: () => void;
  onConfirm?: (filename: string) => void;
  confirmed?: boolean;
  sessionId?: string;
}

const DocumentPanel: React.FC<DocumentPanelProps> = ({
  filename,
  fileType,
  content,
  isWriting,
  fileUrl,
  onClose,
  onConfirm,
  confirmed = false,
  sessionId,
}) => {
  const [isExpanded, setIsExpanded] = useState(true);

  const handleDownload = () => {
    const ext = fileType === 'markdown' || fileType === 'md' ? '.md' : `.${fileType}`;
    const downloadFilename = `${filename || 'output'}${ext}`;
    
    // 优先使用 fileUrl 直接下载
    if (fileUrl) {
      // fileUrl 格式如 /output/docs/xxx.md，构建完整 URL
      const downloadUrl = fileUrl.startsWith('http') ? fileUrl : `${window.location.protocol}//${window.location.hostname}:7002${fileUrl.startsWith('/') ? '' : '/'}${fileUrl}`;
      const a = document.createElement('a');
      a.href = downloadUrl;
      a.download = downloadFilename;
      a.target = '_blank';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } else if (content) {
      // 使用当前内容创建 Blob 下载
      const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = downloadFilename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } else if (sessionId) {
      // 最后才尝试从会话获取
      const a = document.createElement('a');
      a.href = fileAPI.downloadFile(sessionId);
      a.download = downloadFilename;
      a.target = '_blank';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }
  };

  // 获取文件图标
  const getFileIcon = () => {
    const iconMap: Record<string, string> = {
      markdown: '📄',
      md: '📄',
      python: '🐍',
      javascript: '📜',
      typescript: '📘',
      json: '📋',
      yaml: '⚙️',
      html: '🌐',
      css: '🎨',
    };
    return iconMap[fileType?.toLowerCase()] || '📄';
  };

  return (
    <div className="h-full flex flex-col bg-bg-secondary/60 backdrop-blur border-l border-border-default/50">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border-default/50">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-bg-tertiary/60 rounded-lg flex items-center justify-center text-lg">
            {getFileIcon()}
          </div>
          <div>
            <h3 className="text-text-primary font-medium text-sm">{filename || '文件'}</h3>
            {isWriting && (
              <p className="text-xs text-accent-purple flex items-center gap-1">
                <span className="w-1.5 h-1.5 bg-accent-purple rounded-full animate-pulse"></span>
                正在生成...
              </p>
            )}
            {fileUrl && !isWriting && (
              <p className="text-xs text-text-secondary/60">已保存 · {fileType}</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="p-1.5 text-text-secondary hover:text-text-primary transition-colors"
            title={isExpanded ? '折叠' : '展开'}
          >
            <svg className={`w-4 h-4 transition-transform ${isExpanded ? '' : 'rotate-180'}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M19 9l-7 7-7-7" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
          <button
            onClick={handleDownload}
            className="p-1.5 text-text-secondary hover:text-text-primary transition-colors"
            title="下载文档"
          >
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
          <button
            onClick={onClose}
            className="p-1.5 text-text-secondary hover:text-text-primary transition-colors"
            title="关闭"
          >
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M6 18L18 6M6 6l12 12" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
      </div>

      {/* Content */}
      {isExpanded && (
        <div className="flex-1 overflow-auto">
          <div className="p-4">
            {content ? (
              <div className="prose prose-invert prose-sm max-w-none">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {content}
                </ReactMarkdown>
                {isWriting && (
                  <span className="inline-block w-2 h-4 bg-accent-purple animate-pulse ml-1"></span>
                )}
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center h-40 text-text-secondary/60">
                <svg className="w-12 h-12 mb-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1">
                  <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                <p className="text-sm">等待生成内容...</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Footer */}
      {content && !isWriting && onConfirm && (
        <div className="px-4 py-3 border-t border-border-default/50">
          <button
            onClick={() => onConfirm(filename)}
            disabled={confirmed}
            className={`w-full py-2.5 rounded-xl text-sm font-medium transition-all ${
              confirmed
                ? 'bg-green-500/20 text-green-400 cursor-not-allowed'
                : 'bg-gradient-to-r from-accent-purple to-accent-blue text-white hover:opacity-90'
            }`}
          >
            {confirmed ? '✓ 已确认规划书' : '确认并继续'}
          </button>
        </div>
      )}
    </div>
  );
};

export default DocumentPanel;
