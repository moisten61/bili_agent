import axios from 'axios';

// 开发环境使用 localhost:8000，生产环境使用相对路径
export const API_BASE_URL = import.meta.env.DEV ? 'http://localhost:8000' : '';

const api = axios.create({
  baseURL: API_BASE_URL,
});

// Session management
const SESSION_STORAGE_KEY = 'ai_agent_session_id';

const loadSessionId = (): string | null => {
  try {
    return localStorage.getItem(SESSION_STORAGE_KEY);
  } catch {
    return null;
  }
};

const saveSessionId = (sessionId: string): void => {
  try {
    localStorage.setItem(SESSION_STORAGE_KEY, sessionId);
  } catch {
    console.error('Failed to save session');
  }
};

const clearSessionId = (): void => {
  try {
    localStorage.removeItem(SESSION_STORAGE_KEY);
  } catch {
    console.error('Failed to clear session');
  }
};

let currentSessionId: string | null = loadSessionId();

export interface FileData {
  filename: string;
  fileType: string;
  isWriting: boolean;
  fileUrl: string | null;
}

export interface Message {
  id: string;
  role: 'user' | 'agent';
  content: string;
  timestamp: Date;
  type?: 'text' | 'file' | 'todo';  // 消息类型：普通文本、文件卡片或Todo列表
  fileData?: FileData;     // 文件相关数据
  todoData?: TodoData;     // Todo列表数据
}

export interface ChatResponse {
  message: string;
  sessionId?: string;
}

export interface TaskItem {
  id: string;
  name: string;
  status: 'pending' | 'in_progress' | 'completed';
  subtasks?: TaskItem[];
}

export interface TaskGroup {
  id: string;
  icon: string;
  title: string;
  tasks: TaskItem[];
}

export interface ProductionPlan {
  title: string;
  tasks: TaskItem[];
  taskGroups?: TaskGroup[];
  estimatedDuration: number;
}

export interface DocumentState {
  filename: string;
  file_type: string;
  content: string;
  is_writing: boolean;
  file_url: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface FileEvent {
  type: 'file_start' | 'file_chunk' | 'file_finish' | 'file_state' | 'file_error' | 'heartbeat';
  data?: {
    filename?: string;
    file_type?: string;
    chunk?: string;
    full_content?: string;
    content?: string;
    file_url?: string;
    content_length?: number;
    error?: string;
  };
  timestamp?: string;
}

// Todo 相关接口
export interface TodoTaskItem {
  id: string;
  name: string;
  status: 'pending' | 'in_progress' | 'completed';
}

export interface TodoGroup {
  id: string;
  icon: string;
  title: string;
  tasks: TodoTaskItem[];
}

export interface TodoData {
  title: string;
  groups: TodoGroup[];
}

export interface TodoEvent {
  type: 'todo_init' | 'todo_update';
  data: TodoData | { id: string; status: 'pending' | 'in_progress' | 'completed' };
}

// 解析消息内容中的 TODO 标记
export const parseTodoFromContent = (content: string): { todoData: TodoData | null; todoUpdates: Array<{ id: string; status: string }>; cleanContent: string } => {
  let cleanContent = content;
  let todoData: TodoData | null = null;
  const todoUpdates: Array<{ id: string; status: string }> = [];

  // 解析 <!--TODO_START-->...<!--TODO_END-->
  const todoStartRegex = /<!--TODO_START-->([\s\S]*?)<!--TODO_END-->/g;
  let match;
  while ((match = todoStartRegex.exec(content)) !== null) {
    try {
      todoData = JSON.parse(match[1].trim());
    } catch {
      // ignore parse error
    }
    cleanContent = cleanContent.replace(match[0], '');
  }

  // 解析 <!--TODO_UPDATE-->...<!--TODO_UPDATE_END-->
  const todoUpdateRegex = /<!--TODO_UPDATE-->([\s\S]*?)<!--TODO_UPDATE_END-->/g;
  while ((match = todoUpdateRegex.exec(content)) !== null) {
    try {
      const update = JSON.parse(match[1].trim());
      todoUpdates.push(update);
    } catch {
      // ignore parse error
    }
    cleanContent = cleanContent.replace(match[0], '');
  }

  return { todoData, todoUpdates, cleanContent: cleanContent.trim() };
};

export const chatAPI = {
  sendMessage: async (
    message: string,
    onChunk?: (chunk: string) => void,
    onPlan?: (plan: ProductionPlan) => void,
    onFileEvent?: (event: FileEvent) => void,
    onSessionId?: (sessionId: string) => void,
    onVideoClipsUpdate?: () => void
  ): Promise<ChatResponse> => {
    const formData = new FormData();
    formData.append('message', message);
    formData.append('stream', 'true');

    if (currentSessionId) {
      formData.append('session_id', currentSessionId);
    }

    const response = await fetch(`${API_BASE_URL}/agents/peanut-agent/runs`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const reader = response.body?.getReader();
    const decoder = new TextDecoder();
    let fullContent = '';
    let sessionId: string | undefined;
    let sessionIdNotified = false;

    if (reader) {
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          const chunk = decoder.decode(value, { stream: true });
          const lines = chunk.split('\n');

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const data = line.slice(6);
              if (data === '[DONE]') continue;

              try {
                const parsed = JSON.parse(data);

                if (parsed.session_id && !sessionIdNotified) {
                  sessionId = parsed.session_id as string;
                  currentSessionId = sessionId;
                  saveSessionId(sessionId);
                  sessionIdNotified = true;
                  // 立即通知 session_id
                  if (onSessionId) {
                    onSessionId(sessionId);
                  }
                }

                // Check for tool results containing production plan
                if (parsed.event === 'ToolCallCompleted' && parsed.tool?.result) {
                  try {
                    const toolResult = JSON.parse(parsed.tool.result);
                    const toolName = parsed.tool?.tool_name || parsed.tool?.name;

                    if (toolResult.success && toolResult.plan && onPlan) {
                      onPlan(toolResult.plan);
                    }
                    // 处理 llm_write_file 工具结果
                    if (toolResult.success && toolResult.file_url && onFileEvent) {
                      onFileEvent({
                        type: 'file_finish',
                        data: {
                          filename: toolResult.filename,
                          file_type: toolResult.file_type,
                          file_url: toolResult.file_url,
                          content_length: toolResult.content_length
                        }
                      });
                    }
                    // 处理 manage_video_clips 工具结果
                    if (toolName === 'manage_video_clips' && toolResult.success && onVideoClipsUpdate) {
                      console.log('✅ manage_video_clips completed, triggering update');
                      onVideoClipsUpdate();
                    }
                  } catch {
                    // Ignore parse errors
                  }
                }

                // 处理 ToolCallStarted 事件 - 任何工具开始时检查是否是 llm_write_file
                if (parsed.event === 'ToolCallStarted') {
                  console.log('ToolCallStarted event:', JSON.stringify(parsed, null, 2));
                  const toolName = parsed.tool?.tool_name || parsed.tool?.name || parsed.tool_name || parsed.name;
                  console.log('Tool name detected:', toolName);
                  
                  if (toolName === 'llm_write_file') {
                    const args = parsed.tool?.arguments || parsed.tool?.tool_args || parsed.tool_args || {};
                    console.log('llm_write_file started with args:', args);
                    if (onFileEvent) {
                      onFileEvent({
                        type: 'file_start',
                        data: {
                          filename: args?.filename || '创作规划书',
                          file_type: args?.file_type || 'markdown'
                        }
                      });
                    }
                  }
                }

                if (parsed.event === 'RunContent' && parsed.content) {
                  fullContent += parsed.content;
                  if (onChunk) {
                    onChunk(parsed.content);
                  }
                } else if (parsed.content) {
                  fullContent += parsed.content;
                  if (onChunk) {
                    onChunk(parsed.content);
                  }
                }
              } catch {
                // Ignore parse errors
              }
            }
          }
        }
      } finally {
        reader.releaseLock();
      }
    }

    return {
      message: fullContent,
      sessionId: currentSessionId || undefined,
    };
  },

  fetchSessionMessages: async (sessionId: string): Promise<Message[]> => {
    try {
      const response = await api.get(`/api/sessions/${sessionId}/messages`);
      if (response.data?.messages) {
        return response.data.messages.map((msg: any) => ({
          ...msg,
          timestamp: msg.timestamp ? new Date(msg.timestamp * 1000) : new Date(),
        }));
      }
      return [];
    } catch {
      return [];
    }
  },

  resetSession: () => {
    currentSessionId = null;
    clearSessionId();
  },

  getCurrentSessionId: (): string | null => currentSessionId,

  setCurrentSessionId: (id: string) => {
    currentSessionId = id;
    saveSessionId(id);
  },
};

// 文件API
export const fileAPI = {
  // 获取文件内容
  getFile: async (sessionId: string): Promise<DocumentState | null> => {
    try {
      const response = await api.get(`/files/${sessionId}`);
      return response.data;
    } catch {
      return null;
    }
  },

  // 清除文件
  clearFile: async (sessionId: string): Promise<boolean> => {
    try {
      await api.delete(`/files/${sessionId}`);
      return true;
    } catch {
      return false;
    }
  },

  // 下载文件
  downloadFile: (sessionId: string): string => {
    return `${API_BASE_URL}/files/${sessionId}/download`;
  },

  // 获取文件流式事件的 URL
  getStreamUrl: (sessionId: string): string => {
    return `${API_BASE_URL}/files/${sessionId}/stream`;
  },
};

// 视频分镜API
export interface VideoClip {
  clip_id?: number;
  session_id: string;
  clip_number: string;
  duration_ms: number;
  text: string;
  thumbnail_url?: string | null;
  start_time_ms: number;
  sort_order: number;
  metadata?: any;
  created_at?: number;
  updated_at?: number;
}

export const videoClipsAPI = {
  // 获取会话的所有视频分镜
  getClips: async (sessionId: string): Promise<VideoClip[]> => {
    try {
      const response = await api.get(`/api/video_clips/${sessionId}`);
      return response.data.clips || [];
    } catch (error) {
      console.error('Failed to fetch video clips:', error);
      return [];
    }
  },

  // 批量创建视频分镜（替换）
  replaceClips: async (sessionId: string, clips: Omit<VideoClip, 'clip_id' | 'session_id' | 'created_at' | 'updated_at'>[]): Promise<boolean> => {
    try {
      await api.post(`/api/video_clips/replace/${sessionId}`, {
        session_id: sessionId,
        clips: clips.map(clip => ({
          session_id: sessionId,
          ...clip,
        })),
      });
      return true;
    } catch (error) {
      console.error('Failed to replace video clips:', error);
      return false;
    }
  },

  // 删除会话的所有视频分镜
  deleteClips: async (sessionId: string): Promise<boolean> => {
    try {
      await api.delete(`/api/video_clips/session/${sessionId}`);
      return true;
    } catch (error) {
      console.error('Failed to delete video clips:', error);
      return false;
    }
  },
};

export default api;
