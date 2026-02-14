import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';

// API 基础地址
const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : '';

interface TreeNode {
  name: string;
  path: string;
  type: 'file' | 'directory';
  children?: TreeNode[];
}

interface FileContent {
  path: string;
  name: string;
  content: string;
}

const SkillsPage: React.FC = () => {
  const navigate = useNavigate();
  const [tree, setTree] = useState<TreeNode | null>(null);
  const [selectedFile, setSelectedFile] = useState<FileContent | null>(null);
  const [editedContent, setEditedContent] = useState<string>('');
  const [isModified, setIsModified] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [restarting, setRestarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedPaths, setExpandedPaths] = useState<Set<string>>(new Set());
  const [contextMenu, setContextMenu] = useState<{
    x: number;
    y: number;
    node: TreeNode;
  } | null>(null);
  const [renameModal, setRenameModal] = useState<{
    node: TreeNode;
    newName: string;
  } | null>(null);
  const [createModal, setCreateModal] = useState<{
    parentPath: string;
    type: 'file' | 'directory';
    name: string;
  } | null>(null);

  // 获取目录树
  const fetchTree = useCallback(async () => {
    try {
      setLoading(true);
      const response = await fetch(`${API_BASE}/api/skills`);
      const data = await response.json();
      if (data.success) {
        setTree(data.data);
        // 默认展开第一层
        if (data.data.children) {
          const paths = new Set<string>();
          data.data.children.forEach((child: TreeNode) => {
            if (child.type === 'directory') {
              paths.add(child.path);
            }
          });
          setExpandedPaths(paths);
        }
      } else {
        setError('加载失败');
      }
    } catch (err) {
      setError('网络错误');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchTree();
  }, [fetchTree]);

  // 获取文件内容
  const fetchFile = async (path: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/skills/file?path=${encodeURIComponent(path)}`);
      const data = await response.json();
      if (data.success) {
        setSelectedFile(data);
        setEditedContent(data.content);
        setIsModified(false);
      } else {
        setError(data.detail || '加载文件失败');
      }
    } catch (err) {
      setError('网络错误');
    }
  };

  // 保存文件
  const saveFile = async () => {
    if (!selectedFile) return;

    try {
      setSaving(true);
      const response = await fetch(`${API_BASE}/api/skills/file`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          path: selectedFile.path,
          content: editedContent
        })
      });
      const data = await response.json();
      if (data.success) {
        setSelectedFile({ ...selectedFile, content: editedContent });
        setIsModified(false);
      } else {
        setError(data.detail || '保存失败');
      }
    } catch (err) {
      setError('网络错误');
    } finally {
      setSaving(false);
    }
  };

  // 重命名
  const handleRename = async () => {
    if (!renameModal) return;

    try {
      const response = await fetch(`${API_BASE}/api/skills/rename`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          old_path: renameModal.node.path,
          new_name: renameModal.newName
        })
      });
      const data = await response.json();
      if (data.success) {
        setRenameModal(null);
        fetchTree();
        if (selectedFile?.path === renameModal.node.path) {
          setSelectedFile(null);
          setEditedContent('');
        }
      } else {
        setError(data.detail || '重命名失败');
      }
    } catch (err) {
      setError('网络错误');
    }
  };

  // 创建新项目
  const handleCreate = async () => {
    if (!createModal) return;

    const newPath = `${createModal.parentPath}/${createModal.name}`;
    try {
      const response = await fetch(`${API_BASE}/api/skills/create`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          path: newPath,
          type: createModal.type,
          content: createModal.type === 'file' ? '---\nname: new-skill\ndescription: ""\n---\n\n# New Skill\n' : ''
        })
      });
      const data = await response.json();
      if (data.success) {
        setCreateModal(null);
        fetchTree();
      } else {
        setError(data.detail || '创建失败');
      }
    } catch (err) {
      setError('网络错误');
    }
  };

  // 删除
  const handleDelete = async (node: TreeNode) => {
    if (!confirm(`确定要删除 ${node.name} 吗？`)) return;

    try {
      const response = await fetch(`${API_BASE}/api/skills/delete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: node.path })
      });
      const data = await response.json();
      if (data.success) {
        fetchTree();
        if (selectedFile?.path === node.path) {
          setSelectedFile(null);
          setEditedContent('');
        }
      } else {
        setError(data.detail || '删除失败');
      }
    } catch (err) {
      setError('网络错误');
    }
  };

  // 切换展开/折叠
  const toggleExpand = (path: string) => {
    const newExpanded = new Set(expandedPaths);
    if (newExpanded.has(path)) {
      newExpanded.delete(path);
    } else {
      newExpanded.add(path);
    }
    setExpandedPaths(newExpanded);
  };

  // 渲染树节点
  const renderTreeNode = (node: TreeNode, depth: number = 0) => {
    const isExpanded = expandedPaths.has(node.path);
    const isSelected = selectedFile?.path === node.path;

    return (
      <div key={node.path}>
        <div
          className={`flex items-center py-1.5 px-2 cursor-pointer hover:bg-gray-700 rounded ${
            isSelected ? 'bg-blue-600 text-white' : ''
          }`}
          style={{ paddingLeft: `${depth * 16 + 8}px` }}
          onClick={() => {
            if (node.type === 'directory') {
              toggleExpand(node.path);
            } else {
              fetchFile(node.path);
            }
          }}
          onContextMenu={(e) => {
            e.preventDefault();
            setContextMenu({ x: e.clientX, y: e.clientY, node });
          }}
        >
          {node.type === 'directory' ? (
            <>
              <span className="mr-1 text-xs">{isExpanded ? '▼' : '▶'}</span>
              <span className="mr-2">📁</span>
            </>
          ) : (
            <>
              <span className="mr-1 text-xs opacity-0">▶</span>
              <span className="mr-2">{node.name.endsWith('.md') ? '📄' : '📝'}</span>
            </>
          )}
          <span className="truncate text-sm">{node.name}</span>
        </div>
        {node.type === 'directory' && isExpanded && node.children && (
          <div>
            {node.children.map((child) => renderTreeNode(child, depth + 1))}
          </div>
        )}
      </div>
    );
  };

  // 点击外部关闭右键菜单
  useEffect(() => {
    const handleClick = () => setContextMenu(null);
    document.addEventListener('click', handleClick);
    return () => document.removeEventListener('click', handleClick);
  }, []);

  // 键盘快捷键
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 's') {
        e.preventDefault();
        if (isModified) saveFile();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isModified, editedContent, selectedFile]);

  // 重启 Agent 服务
  const restartAgent = async () => {
    try {
      setRestarting(true);
      const response = await fetch(`${API_BASE}/api/skills/restart`, {
        method: 'POST',
      });
      const data = await response.json();
      if (data.success) {
        // 显示成功提示
        setError(null);
        alert('Agent 服务重启已触发，请稍候...');
      } else {
        setError(data.detail || '重启失败');
      }
    } catch (err) {
      setError('网络错误，重启失败');
    } finally {
      setRestarting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-screen bg-gray-900 text-white">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-white"></div>
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-gray-900 text-gray-100">
      {/* 侧边栏 - 目录树 */}
      <div className="w-72 bg-gray-800 flex flex-col border-r border-gray-700">
        <div className="p-4 border-b border-gray-700 flex items-center justify-between">
          <h2 className="font-semibold text-lg">Skills 管理</h2>
          <div className="flex items-center gap-2">
            <button
              onClick={restartAgent}
              disabled={restarting}
              className={`px-2 py-1 rounded text-xs font-medium ${
                restarting
                  ? 'bg-gray-700 text-gray-500 cursor-not-allowed'
                  : 'bg-green-600 hover:bg-green-700 text-white'
              }`}
              title="重启 Agent 服务"
            >
              {restarting ? '重启中...' : '🔄 重启'}
            </button>
            <button
              onClick={() => navigate('/')}
              className="text-gray-400 hover:text-white text-sm"
            >
              ← 返回
            </button>
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {tree?.children?.map((child) => renderTreeNode(child))}
        </div>
      </div>

      {/* 主内容区 - 文件编辑器 */}
      <div className="flex-1 flex flex-col">
        {selectedFile ? (
          <>
            {/* 文件标题栏 */}
            <div className="h-12 bg-gray-800 border-b border-gray-700 flex items-center justify-between px-4">
              <div className="flex items-center">
                <span className="text-sm text-gray-300">{selectedFile.path}</span>
                {isModified && <span className="ml-2 text-yellow-500">●</span>}
              </div>
              <button
                onClick={saveFile}
                disabled={!isModified || saving}
                className={`px-4 py-1.5 rounded text-sm font-medium ${
                  isModified
                    ? 'bg-blue-600 hover:bg-blue-700 text-white'
                    : 'bg-gray-700 text-gray-500 cursor-not-allowed'
                }`}
              >
                {saving ? '保存中...' : '保存 (⌘S)'}
              </button>
            </div>
            {/* 编辑器 */}
            <div className="flex-1 overflow-hidden">
              <textarea
                value={editedContent}
                onChange={(e) => {
                  setEditedContent(e.target.value);
                  setIsModified(e.target.value !== selectedFile.content);
                }}
                className="w-full h-full bg-gray-900 text-gray-100 p-4 font-mono text-sm resize-none outline-none"
                spellCheck={false}
              />
            </div>
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-gray-500">
            <div className="text-center">
              <div className="text-4xl mb-4">📂</div>
              <p>选择一个文件进行编辑</p>
            </div>
          </div>
        )}
      </div>

      {/* 右键菜单 */}
      {contextMenu && (
        <div
          className="fixed bg-gray-800 border border-gray-700 rounded shadow-lg py-1 z-50"
          style={{ left: contextMenu.x, top: contextMenu.y }}
        >
          <button
            className="w-full px-4 py-2 text-left text-sm hover:bg-gray-700"
            onClick={() => {
              setRenameModal({ node: contextMenu.node, newName: contextMenu.node.name });
              setContextMenu(null);
            }}
          >
            重命名
          </button>
          {contextMenu.node.type === 'directory' && (
            <>
              <button
                className="w-full px-4 py-2 text-left text-sm hover:bg-gray-700"
                onClick={() => {
                  setCreateModal({ parentPath: contextMenu.node.path, type: 'directory', name: '' });
                  setContextMenu(null);
                }}
              >
                新建文件夹
              </button>
              <button
                className="w-full px-4 py-2 text-left text-sm hover:bg-gray-700"
                onClick={() => {
                  setCreateModal({ parentPath: contextMenu.node.path, type: 'file', name: 'SKILL.md' });
                  setContextMenu(null);
                }}
              >
                新建文件
              </button>
            </>
          )}
          <button
            className="w-full px-4 py-2 text-left text-sm text-red-400 hover:bg-gray-700"
            onClick={() => {
              handleDelete(contextMenu.node);
              setContextMenu(null);
            }}
          >
            删除
          </button>
        </div>
      )}

      {/* 重命名弹窗 */}
      {renameModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-gray-800 rounded-lg p-6 w-96">
            <h3 className="text-lg font-semibold mb-4">重命名</h3>
            <input
              type="text"
              value={renameModal.newName}
              onChange={(e) => setRenameModal({ ...renameModal, newName: e.target.value })}
              className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 mb-4 outline-none focus:border-blue-500"
              autoFocus
              onKeyDown={(e) => e.key === 'Enter' && handleRename()}
            />
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setRenameModal(null)}
                className="px-4 py-2 text-sm text-gray-400 hover:text-white"
              >
                取消
              </button>
              <button
                onClick={handleRename}
                className="px-4 py-2 text-sm bg-blue-600 hover:bg-blue-700 rounded"
              >
                确认
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 新建弹窗 */}
      {createModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-gray-800 rounded-lg p-6 w-96">
            <h3 className="text-lg font-semibold mb-4">
              新建{createModal.type === 'directory' ? '文件夹' : '文件'}
            </h3>
            <input
              type="text"
              value={createModal.name}
              onChange={(e) => setCreateModal({ ...createModal, name: e.target.value })}
              placeholder={createModal.type === 'directory' ? 'skill-name' : 'SKILL.md'}
              className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 mb-4 outline-none focus:border-blue-500"
              autoFocus
              onKeyDown={(e) => e.key === 'Enter' && handleCreate()}
            />
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setCreateModal(null)}
                className="px-4 py-2 text-sm text-gray-400 hover:text-white"
              >
                取消
              </button>
              <button
                onClick={handleCreate}
                className="px-4 py-2 text-sm bg-blue-600 hover:bg-blue-700 rounded"
              >
                创建
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 错误提示 */}
      {error && (
        <div className="fixed bottom-4 right-4 bg-red-600 text-white px-4 py-2 rounded shadow-lg">
          {error}
          <button onClick={() => setError(null)} className="ml-2">✕</button>
        </div>
      )}
    </div>
  );
};

export default SkillsPage;
