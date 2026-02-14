import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { API_BASE_URL } from '../../services/api';

interface FileCardData {
  filename: string;
  fileType: string;
  fileUrl: string;
}

interface MarkdownRendererProps {
  content: string;
  onFileClick?: (fileData: FileCardData) => void;
  className?: string;
}

// 判断是否为文件链接
const isFileLink = (href: string): boolean => {
  return href.startsWith('file/') || href.startsWith('/output/') || href.startsWith('output/');
};

/**
 * 通用 Markdown 渲染组件
 * 支持将 file/ 或 /output/ 开头的链接渲染为文件卡片
 */
const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({
  content,
  onFileClick,
  className = 'prose prose-invert prose-sm max-w-none',
}) => {
  return (
    <div className={className}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          // 自定义链接渲染，file/ 或 /output/ 开头的链接渲染为文件卡片
          a: ({ href, children }) => {
            if (href && isFileLink(href)) {
              const filename = String(children);
              const ext = href.split('.').pop()?.toLowerCase() || '';
              const fileType = ext === 'md' ? 'markdown' : ext;

              return (
                <button
                  onClick={(e) => {
                    e.preventDefault();
                    if (onFileClick) {
                      onFileClick({
                        filename,
                        fileType,
                        fileUrl: href,
                      });
                    }
                  }}
                  className="bg-[#2a2a2a] rounded-xl p-4 flex items-center gap-4 hover:bg-[#333] transition-colors text-left max-w-[320px] my-2"
                >
                  <div className="w-12 h-14 bg-[#3a3a3a] rounded-lg flex items-center justify-center relative flex-shrink-0">
                    <svg
                      className="w-6 h-6 text-gray-400"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.5"
                    >
                      <path
                        d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                  </div>
                  <div className="flex-1 min-w-0">
                    <h3 className="text-white font-medium text-sm truncate">
                      {filename}
                    </h3>
                    <p className="text-gray-500 text-xs mt-1">
                      <span className="flex items-center gap-1">
                        <span className="text-green-500">✓</span>
                        生成完成
                      </span>
                    </p>
                  </div>
                </button>
              );
            }
            // 普通链接正常渲染
            return (
              <a href={href} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
};

// 辅助函数：获取文件内容
export const fetchFileContent = async (fileUrl: string): Promise<string> => {
  // 确保不会产生双斜杠
  const normalizedUrl = fileUrl.startsWith('/') ? fileUrl : `/${fileUrl}`;
  const response = await fetch(`${API_BASE_URL}${normalizedUrl}`);
  return response.text();
};

export type { FileCardData };
export default MarkdownRenderer;
