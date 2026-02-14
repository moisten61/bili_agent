import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useParams, useLocation } from 'react-router-dom';
import TaskList, { TaskItem, TaskGroup } from './TaskList';
import ChatInput from './ChatInput';
import DocumentPanel from './DocumentPanel';
import VideoEditor from './VideoEditor';
import MarkdownRenderer, { fetchFileContent } from '../common/MarkdownRenderer';
import { chatAPI, Message, ProductionPlan, FileEvent, fileAPI, TodoData, parseTodoFromContent, VideoClip, videoClipsAPI } from '../../services/api';

interface PlanDocument {
  title: string;
  date: string;
  confirmed: boolean;
}

interface FileState {
  filename: string;
  fileType: string;
  content: string;
  isWriting: boolean;
  fileUrl: string | null;
  isVisible: boolean;
}

// 生成的文件卡片信息
interface GeneratedFile {
  id: string;
  filename: string;
  fileType: string;
  fileUrl: string;
  contentLength: number;
  createdAt: Date;
}

// 解析消息中的文件链接，格式: [文件名](file/路径.ext) 或 [文件名](/output/docs/路径.ext)
const parseFileLink = (content: string): { filename: string; fileUrl: string; fileType: string } | null => {
  // 匹配 [文件名](file/xxx.ext) 或 [文件名](/output/xxx.ext) 格式
  const fileLinkRegex = /^\[([^\]]+)\]\(((?:file|\/output|output)\/[^)]+)\)$/;
  const match = content.trim().match(fileLinkRegex);
  
  if (match) {
    const filename = match[1];
    const fileUrl = match[2];
    // 从URL提取文件类型
    const ext = fileUrl.split('.').pop()?.toLowerCase() || '';
    const fileType = ext === 'md' ? 'markdown' : ext;
    
    return { filename, fileUrl, fileType };
  }
  return null;
};

// 处理历史消息，将包含文件链接的消息转换为文件类型，包含 TODO 标记的转换为 todo 类型
const processHistoryMessages = (messages: Message[]): Message[] => {
  const result: Message[] = [];
  for (const msg of messages) {
    if (msg.role === 'agent' && msg.content) {
      // 检查文件链接
      const fileInfo = parseFileLink(msg.content);
      if (fileInfo) {
        result.push({
          ...msg,
          type: 'file' as const,
          fileData: {
            filename: fileInfo.filename,
            fileType: fileInfo.fileType,
            isWriting: false,
            fileUrl: fileInfo.fileUrl,
          }
        });
        continue;
      }

      // 检查 TODO 标记
      const { todoData, cleanContent } = parseTodoFromContent(msg.content);
      if (todoData) {
        // 如果有文本内容（去掉 TODO 标记后），保留文本消息
        if (cleanContent) {
          result.push({ ...msg, content: cleanContent });
        }
        // 添加 todo 类型消息
        result.push({
          id: `todo-history-${msg.id}`,
          role: 'agent' as const,
          content: '',
          timestamp: msg.timestamp,
          type: 'todo' as const,
          todoData,
        });
        continue;
      }
    }
    result.push(msg);
  }
  return result;
};

const ChatPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { sessionId: urlSessionId } = useParams();
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const initialMessageProcessed = useRef(false);

  const [messages, setMessages] = useState<Message[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [taskGroups, setTaskGroups] = useState<TaskGroup[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [projectTitle, setProjectTitle] = useState('看完想吃，奶酪为什么这么香');
  const [planDocument, setPlanDocument] = useState<PlanDocument>({
    title: '创作规划书',
    date: new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit' }),
    confirmed: false,
  });

  // 文件状态
  const [fileState, setFileState] = useState<FileState>({
    filename: '',
    fileType: 'markdown',
    content: '',
    isWriting: false,
    fileUrl: null,
    isVisible: false,
  });

  // 生成的文件列表
  const [generatedFiles, setGeneratedFiles] = useState<GeneratedFile[]>([]);

  // Todo 数据状态
  const [todoData, setTodoData] = useState<TodoData | null>(null);

  // 视频分镜状态
  const [videoClips, setVideoClips] = useState<VideoClip[]>([]);
  const [showVideoEditor, setShowVideoEditor] = useState(false);

  // 调试：监听videoClips变化
  useEffect(() => {
    console.log('🎬 videoClips state changed:', videoClips.length, 'clips');
    // 当有视频分镜数据时自动打开视频编辑器
    if (videoClips.length > 0 && !showVideoEditor) {
      setShowVideoEditor(true);
    }
  }, [videoClips]);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Load session messages on mount
  const isMounted = useRef(false);
  useEffect(() => {
    const loadSession = async () => {
      const sessionId = urlSessionId || chatAPI.getCurrentSessionId();
      if (sessionId) {
        try {
          const history = await chatAPI.fetchSessionMessages(sessionId);
          if (history.length > 0) {
            // 处理历史消息，将文件链接转换为文件卡片
            const processedMessages = processHistoryMessages(history);
            setMessages(processedMessages);
          }

          // 加载视频分镜数据
          const clips = await videoClipsAPI.getClips(sessionId);
          console.log('🎬 Loaded video clips on mount:', clips.length, clips);
          setVideoClips(clips);
        } catch (error) {
          console.error('Failed to load session:', error);
        }
      }
    };

    if(!isMounted.current) {
      loadSession();
    }

    return () => {
      isMounted.current = true;
    };
  }, [urlSessionId]);

  // Handle initial message from navigation state
  useEffect(() => {
    const state = location.state as { initialMessage?: string } | null;
    if (state?.initialMessage && !initialMessageProcessed.current) {
      initialMessageProcessed.current = true;

      // Format the message
      const content = `${state.initialMessage}`;

      // Send the message automatically
      handleSend(content);

      // Clear the location state to prevent re-processing on re-render
      window.history.replaceState({}, document.title);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSend = async (content: string) => {
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);

    const agentMessageId = (Date.now() + 1).toString();
    const agentMessage: Message = {
      id: agentMessageId,
      role: 'agent',
      content: '',
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, agentMessage]);

    // SSE 连接管理 - 使用对象存储引用以便在闭包中修改
    const sseState = { eventSource: null as EventSource | null, sessionId: null as string | null };
    
    const connectSSE = (sessionId: string) => {
      if (sseState.eventSource || !sessionId || sessionId === sseState.sessionId) return;
      sseState.sessionId = sessionId;
      console.log('Connecting SSE for session:', sessionId);
      
      sseState.eventSource = new EventSource(fileAPI.getStreamUrl(sessionId));
      sseState.eventSource.onmessage = (event: MessageEvent) => {
        try {
          const data = JSON.parse(event.data);
          console.log('SSE event received:', data.type);
          
          if (data.type === 'file_chunk') {
            setFileState(prev => ({
              ...prev,
              content: data.data?.full_content || prev.content + (data.data?.chunk || ''),
              isWriting: true,
              isVisible: true,
            }));
          } else if (data.type === 'file_start') {
            setFileState(prev => ({
              ...prev,
              filename: data.data?.filename || 'output',
              fileType: data.data?.file_type || 'markdown',
              content: '',
              isWriting: true,
              isVisible: true,
              fileUrl: null,
            }));
          } else if (data.type === 'file_finish') {
            setFileState(prev => ({
              ...prev,
              content: data.data?.content || prev.content,
              isWriting: false,
              fileUrl: data.data?.file_url || null,
            }));
            // 添加到生成文件列表
            if (data.data?.file_url) {
              const fileData = data.data;
              setGeneratedFiles(prev => [...prev, {
                id: Date.now().toString(),
                filename: fileData.filename || 'output',
                fileType: fileData.file_type || 'markdown',
                fileUrl: fileData.file_url!,
                contentLength: fileData.content_length || 0,
                createdAt: new Date(),
              }]);
            }
          }
        } catch {
          // Ignore parse errors
        }
      };
      sseState.eventSource.onerror = () => {
        console.error('SSE connection error');
      };
    };
    
    // 如果已有 session_id，立即连接 SSE
    const existingSessionId = chatAPI.getCurrentSessionId();
    if (existingSessionId) {
      connectSSE(existingSessionId);
    }

    // 累积的内容用于 todo 解析
    let accumulatedContent = '';
    let todoMessageCreated = false;

    try {
      await chatAPI.sendMessage(
        content,
        // On chunk
        (chunk: string) => {
          accumulatedContent += chunk;

          // 检查是否包含完整的 TODO 标记
          const { todoData: newTodoData, todoUpdates, cleanContent } = parseTodoFromContent(accumulatedContent);

          if (newTodoData && !todoMessageCreated) {
            todoMessageCreated = true;
            setTodoData(newTodoData);
            // 插入 todo 类型消息到消息流
            const todoMessageId = `todo-${Date.now()}`;
            setMessages(prev => {
              // 更新当前 agent 消息内容（去掉 TODO 标记）
              const updated = prev.map(msg =>
                msg.id === agentMessageId
                  ? { ...msg, content: cleanContent }
                  : msg
              );
              // 添加 todo 消息
              return [...updated, {
                id: todoMessageId,
                role: 'agent' as const,
                content: '',
                timestamp: new Date(),
                type: 'todo' as const,
                todoData: newTodoData,
              }];
            });
          } else if (newTodoData && todoMessageCreated) {
            // 更新已有的 todo 消息
            setTodoData(newTodoData);
            setMessages(prev => prev.map(msg =>
              msg.type === 'todo'
                ? { ...msg, todoData: newTodoData }
                : msg.id === agentMessageId
                  ? { ...msg, content: cleanContent }
                  : msg
            ));
          } else if (todoUpdates.length > 0) {
            // 处理 todo 更新
            setTodoData(prev => {
              if (!prev) return prev;
              const updated = { ...prev, groups: prev.groups.map(g => ({
                ...g,
                tasks: g.tasks.map(t => {
                  const upd = todoUpdates.find(u => u.id === t.id);
                  return upd ? { ...t, status: upd.status as 'pending' | 'in_progress' | 'completed' } : t;
                })
              }))};
              // 同步更新消息流中的 todo 消息
              setMessages(prevMsgs => prevMsgs.map(msg =>
                msg.type === 'todo'
                  ? { ...msg, todoData: updated }
                  : msg.id === agentMessageId
                    ? { ...msg, content: cleanContent }
                    : msg
              ));
              return updated;
            });
          } else {
            // 普通内容追加
            setMessages((prev) =>
              prev.map((msg) =>
                msg.id === agentMessageId
                  ? { ...msg, content: msg.content + chunk }
                  : msg
              )
            );
          }
        },
        // On plan
        (plan: ProductionPlan) => {
          if (plan.tasks) {
            setTasks(plan.tasks);
          }
          if (plan.taskGroups) {
            setTaskGroups(plan.taskGroups);
          }
          if (plan.title) {
            setProjectTitle(plan.title);
          }
        },
        // On file event (工具开始/完成通知)
        (event: FileEvent) => {
          console.log('onFileEvent received:', event);
          if (event.type === 'file_start') {
            // 立即显示文件卡片
            console.log('Setting fileState for file_start');
            const filename = event.data?.filename || 'output';
            const fileType = event.data?.file_type || 'markdown';
            
            // 添加文件消息到聊天流
            const fileMessageId = `file-${Date.now()}`;
            setMessages(prev => [...prev, {
              id: fileMessageId,
              role: 'agent' as const,
              content: '',
              timestamp: new Date(),
              type: 'file' as const,
              fileData: {
                filename,
                fileType,
                isWriting: true,
                fileUrl: null,
              }
            }]);
            
            setFileState(prev => ({
              ...prev,
              filename,
              fileType,
              content: '',
              isWriting: true,
              isVisible: true,
              fileUrl: null,
            }));
          } else if (event.type === 'file_finish') {
            const fileUrl = event.data?.file_url || null;
            
            // 更新文件消息状态
            setMessages(prev => prev.map(msg => 
              msg.type === 'file' && msg.fileData?.isWriting
                ? {
                    ...msg,
                    fileData: {
                      ...msg.fileData!,
                      isWriting: false,
                      fileUrl,
                    }
                  }
                : msg
            ));
            
            setFileState(prev => ({
              ...prev,
              isWriting: false,
              fileUrl,
            }));
            // 添加到生成文件列表
            if (fileUrl && event.data) {
              const fileData = event.data;
              setGeneratedFiles(prev => [...prev, {
                id: Date.now().toString(),
                filename: fileData.filename || 'output',
                fileType: fileData.file_type || 'markdown',
                fileUrl: fileData.file_url!,
                contentLength: fileData.content_length || 0,
                createdAt: new Date(),
              }]);
            }
            // 更新规划文档信息
            setPlanDocument(prev => ({
              ...prev,
              title: event.data?.filename || prev.title,
              date: new Date().toLocaleDateString('zh-CN', { 
                year: 'numeric', 
                month: 'long', 
                day: 'numeric', 
                hour: '2-digit', 
                minute: '2-digit' 
              }),
            }));
          }
        },
        // On session id - 收到 session_id 后连接 SSE，并更新 URL
        (sessionId: string) => {
          console.log('Received session_id:', sessionId);
          connectSSE(sessionId);
          // 将 session_id 同步到 URL
          if (sessionId && !urlSessionId) {
            navigate(`/chat/${sessionId}`, { replace: true });
          }
        },
        // On video clips update - 当 manage_video_clips 工具完成时刷新数据
        async () => {
          console.log('🎬 Video clips updated, refreshing data...');
          const sessionId = chatAPI.getCurrentSessionId();
          if (sessionId) {
            try {
              const clips = await videoClipsAPI.getClips(sessionId);
              console.log('🎬 Fetched clips:', clips.length);
              setVideoClips(clips);
            } catch (error) {
              console.error('Failed to refresh video clips:', error);
            }
          }
        }
      );
    } catch (error) {
      console.error('Failed to send message:', error);
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === agentMessageId
            ? { ...msg, content: '抱歉，发生了错误，请稍后重试。' }
            : msg
        )
      );
    } finally {
      setIsLoading(false);
      // 关闭SSE连接
      if (sseState.eventSource) {
        sseState.eventSource.close();
      }

      // 刷新视频分镜数据
      const sessionId = chatAPI.getCurrentSessionId();
      if (sessionId) {
        try {
          const clips = await videoClipsAPI.getClips(sessionId);
          setVideoClips(clips);
        } catch (error) {
          console.error('Failed to refresh video clips:', error);
        }
      }
    }
  };

  const handleBack = () => {
    navigate('/');
  };

  const handleNewSession = () => {
    if (window.confirm('确定要开始新的会话吗？')) {
      chatAPI.resetSession();
      setMessages([]);
      setTasks([]);
      setTaskGroups([]);
      setTodoData(null);
      setVideoClips([]);
      navigate('/chat');
    }
  };

  const handleConfirmPlan = () => {
    setPlanDocument(prev => ({ ...prev, confirmed: true }));
  };

  const handleCloseFile = () => {
    setFileState(prev => ({ ...prev, isVisible: false }));
  };

  const handleConfirmFile = (filename: string) => {
    setPlanDocument(prev => ({ ...prev, confirmed: true }));
    // 发送确认消息
    handleSend(`已确认${filename || '创作规划书'}`);
  };

  const handleOpenFile = () => {
    setFileState(prev => ({ ...prev, isVisible: true }));
  };

  // 如果显示视频编辑器，渲染编辑器布局
  if (showVideoEditor) {
    return (
      <div className="flex h-screen bg-bg-primary">
        {/* Header - 共享头部 */}
        <div className="fixed top-0 left-0 right-0 h-14 bg-bg-primary/90 backdrop-blur-sm border-b border-border-default/50 flex items-center px-6 z-10">
          {/* Left: Back button */}
          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowVideoEditor(false)}
              className="flex items-center gap-2 text-text-secondary hover:text-text-primary transition-colors"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M19 12H5M12 19l-7-7 7-7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            <div className="w-8 h-8 rounded-full bg-gradient-to-r from-pink-500 to-purple-500 flex items-center justify-center">
              <span className="text-sm">🥜</span>
            </div>
          </div>

          {/* Center: Project title */}
          <div className="flex-1 flex justify-center">
            <h1 className="text-text-primary font-medium text-sm flex items-center gap-2">
              {projectTitle}
              <svg className="w-4 h-4 text-text-secondary" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </h1>
          </div>

          {/* Right: 返回聊天按钮 */}
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowVideoEditor(false)}
              className="flex items-center gap-2 px-3 py-1.5 bg-bg-secondary/60 rounded-lg text-text-secondary hover:text-text-primary transition-colors border border-border-default/50"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span className="text-xs">返回聊天</span>
            </button>
          </div>
        </div>

        {/* Main Content - 视频编辑器 */}
        <div className="flex-1 pt-14 flex">
          {/* 视频编辑器占主区域 */}
          <div style={{ width: 'calc(100vw - 400px)' }}>
            <VideoEditor onClose={() => setShowVideoEditor(false)} />
          </div>

          {/* 右侧聊天区域 */}
          <div className="w-[400px] border-l border-border-default/50 flex flex-col bg-bg-primary">
            {/* 聊天消息区 */}
            <div className="flex-1 overflow-auto px-3 py-4">
              <div className="space-y-3">
                {messages.slice(-5).map((message) => (
                  <div
                    key={message.id}
                    className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    <div
                      className={`max-w-[90%] rounded-xl px-3 py-2 text-xs ${
                        message.role === 'user'
                          ? 'bg-accent-purple/90 text-white'
                          : 'bg-bg-secondary text-text-primary'
                      }`}
                    >
                      {message.content}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* 输入区 */}
            <div className="p-3 border-t border-border-default/50">
              <ChatInput onSend={handleSend} disabled={isLoading} compact />
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-bg-primary">
      {/* Header */}
      <div className="fixed top-0 left-0 right-0 h-14 bg-bg-primary/90 backdrop-blur-sm border-b border-border-default/50 flex items-center px-6 z-10">
        {/* Left: Back button with avatar and clips toggle */}
        <div className="flex items-center gap-3">
          <button
            onClick={handleBack}
            className="flex items-center gap-2 text-text-secondary hover:text-text-primary transition-colors"
          >
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M19 12H5M12 19l-7-7 7-7" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
          <div className="w-8 h-8 rounded-full bg-gradient-to-r from-pink-500 to-purple-500 flex items-center justify-center">
            <span className="text-sm">🥜</span>
          </div>
        </div>

        {/* Center: Project title */}
        <div className="flex-1 flex justify-center">
          <h1 className="text-text-primary font-medium text-sm flex items-center gap-2">
            {projectTitle}
            <svg className="w-4 h-4 text-text-secondary" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </h1>
        </div>

        {/* Right: File toggle button */}
        <div className="flex items-center gap-2">
          {/* 视频编辑器按钮 */}
          <button
            onClick={() => setShowVideoEditor(true)}
            className="flex items-center gap-2 px-3 py-1.5 bg-purple-600/80 hover:bg-purple-600 rounded-lg text-white transition-colors"
          >
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span className="text-xs">视频编辑</span>
          </button>
          {fileState.content && !fileState.isVisible && (
            <button
              onClick={handleOpenFile}
              className="flex items-center gap-2 px-3 py-1.5 bg-bg-secondary/60 rounded-lg text-text-secondary hover:text-text-primary transition-colors border border-border-default/50"
            >
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span className="text-xs">查看文件</span>
            </button>
          )}
        </div>
      </div>

      {/* Main Content */}
      <div className={`flex-1 flex flex-col pt-14 transition-all duration-300 ${fileState.isVisible ? 'mr-[400px]' : ''}`}>
        {/* Messages Area */}
        <div className="flex-1 overflow-auto px-4 py-6">
          <div className="max-w-3xl mx-auto">
            {/* Messages */}
            <div className="space-y-4">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {/* Todo 类型消息 - 渲染为 TodoList */}
                  {message.type === 'todo' && message.todoData ? (
                    <TaskList todoData={message.todoData} />
                  ) : message.type === 'file' && message.fileData ? (
                    <button
                      onClick={() => {
                        // 设置文件信息并打开面板
                        setFileState(prev => ({
                          ...prev,
                          filename: message.fileData!.filename,
                          fileType: message.fileData!.fileType,
                          fileUrl: message.fileData!.fileUrl,
                          isVisible: true,
                        }));
                        // 如果有 fileUrl，异步加载文件内容
                        if (message.fileData!.fileUrl) {
                          fetchFileContent(message.fileData!.fileUrl)
                            .then(content => {
                              setFileState(prev => ({ ...prev, content }));
                            })
                            .catch(console.error);
                        }
                      }}
                      className="bg-[#2a2a2a] rounded-xl p-4 flex items-center gap-4 hover:bg-[#333] transition-colors text-left max-w-[320px]"
                    >
                      <div className="w-12 h-14 bg-[#3a3a3a] rounded-lg flex items-center justify-center relative flex-shrink-0">
                        <svg className="w-6 h-6 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                          <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                        {message.fileData.isWriting && (
                          <span className="absolute -top-1 -right-1 w-2.5 h-2.5 bg-accent-purple rounded-full animate-pulse"></span>
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <h3 className="text-white font-medium text-sm truncate">{message.fileData.filename || '创作规划书'}</h3>
                        <p className="text-gray-500 text-xs mt-1">
                          {message.fileData.isWriting ? (
                            <span className="flex items-center gap-1">
                              <span className="w-1.5 h-1.5 bg-accent-purple rounded-full animate-pulse"></span>
                              正在生成中...
                            </span>
                          ) : (
                            <span className="flex items-center gap-1">
                              <span className="text-green-500">✓</span>
                              生成完成
                            </span>
                          )}
                        </p>
                      </div>
                    </button>
                  ) : (
                    /* 普通文本消息 */
                    <div
                      className={`max-w-[80%] rounded-3xl px-5 py-3.5 ${message.role === 'user'
                          ? 'bg-gradient-to-r from-accent-purple to-accent-blue text-white'
                          : 'bg-bg-secondary/80 backdrop-blur text-text-primary border border-border-default'
                        }`}
                    >
                      {message.role === 'agent' ? (
                        <MarkdownRenderer
                          content={message.content || '思考中...'}
                          onFileClick={(fileData) => {
                            setFileState(prev => ({
                              ...prev,
                              filename: fileData.filename,
                              fileType: fileData.fileType,
                              fileUrl: fileData.fileUrl,
                              isVisible: true,
                            }));
                            // 异步加载文件内容
                            fetchFileContent(fileData.fileUrl)
                              .then(content => {
                                setFileState(prev => ({ ...prev, content }));
                              })
                              .catch(console.error);
                          }}
                        />
                      ) : (
                        <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                      )}
                    </div>
                  )}
                </div>
              ))}

              {/* Loading indicator */}
              {isLoading && messages[messages.length - 1]?.content === '' && !fileState.isWriting && (
                <div className="flex justify-start">
                  <div className="bg-bg-secondary/80 backdrop-blur rounded-3xl px-5 py-3.5 border border-border-default">
                    <div className="flex items-center gap-1.5">
                      <span className="w-2 h-2 bg-text-secondary rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></span>
                      <span className="w-2 h-2 bg-text-secondary rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></span>
                      <span className="w-2 h-2 bg-text-secondary rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></span>
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          </div>
        </div>

        {/* Input */}
        <div className="max-w-3xl mx-auto w-full relative">
          {/* Gradient Background */}
          <div className="absolute bottom-0 left-0 right-0 h-32 bg-gradient-to-t from-bg-primary via-bg-primary/80 to-transparent pointer-events-none" />
          <ChatInput onSend={handleSend} disabled={isLoading} />
        </div>
      </div>

      {/* Right Side File Panel */}
      {fileState.isVisible && (
        <div className="fixed top-14 right-0 w-[400px] h-[calc(100vh-3.5rem)] z-20">
          <DocumentPanel
            filename={fileState.filename}
            fileType={fileState.fileType}
            content={fileState.content}
            isWriting={fileState.isWriting}
            fileUrl={fileState.fileUrl}
            onClose={handleCloseFile}
            onConfirm={handleConfirmFile}
            confirmed={planDocument.confirmed}
            sessionId={chatAPI.getCurrentSessionId() || undefined}
          />
        </div>
      )}
    </div>
  );
};

export default ChatPage;
