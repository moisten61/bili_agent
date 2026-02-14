import React from 'react';
import { TodoData, TodoGroup, TodoTaskItem } from '../../services/api';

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

interface TaskListProps {
  todoData?: TodoData | null;
  // Legacy props for backward compatibility
  tasks?: TaskItem[];
  groups?: TaskGroup[];
}

const StatusIcon: React.FC<{ status: string }> = ({ status }) => {
  switch (status) {
    case 'completed':
      return (
        <span className="w-5 h-5 flex items-center justify-center rounded-full bg-green-500/20 flex-shrink-0">
          <svg className="w-3.5 h-3.5 text-green-500" viewBox="0 0 12 12" fill="none">
            <path d="M2.5 6L5 8.5L9.5 3.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </span>
      );
    case 'in_progress':
      return (
        <span className="w-5 h-5 flex items-center justify-center flex-shrink-0">
          <span className="w-3.5 h-3.5 border-2 border-text-secondary/30 rounded-full border-t-accent-purple animate-spin" />
        </span>
      );
    case 'pending':
    default:
      return (
        <span className="w-5 h-5 flex items-center justify-center text-text-secondary/30 flex-shrink-0">
          <svg className="w-3.5 h-3.5" viewBox="0 0 12 12" fill="none">
            <path d="M2.5 2.5L9.5 9.5M9.5 2.5L2.5 9.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
        </span>
      );
  }
};

const TodoTaskComponent: React.FC<{ task: TodoTaskItem }> = ({ task }) => {
  const textClass = task.status === 'pending'
    ? 'text-text-secondary/40'
    : 'text-text-primary/90';

  return (
    <div className="flex items-center gap-3 py-1.5 transition-all duration-300">
      <StatusIcon status={task.status} />
      <span className={`text-sm ${textClass} transition-colors duration-300`}>
        {task.name}
      </span>
    </div>
  );
};

const TodoGroupComponent: React.FC<{ group: TodoGroup }> = ({ group }) => {
  return (
    <div className="mb-4 last:mb-0">
      {/* Group Header - pill style tag */}
      <div className="flex items-center gap-2 mb-2">
        <span className="inline-flex items-center gap-1.5 px-3 py-1 bg-bg-tertiary/50 rounded-full text-sm border border-border-default/30">
          <span className="text-base">{group.icon}</span>
          <span className="text-text-primary/90 font-medium">{group.title}</span>
        </span>
      </div>

      {/* Group Tasks */}
      <div className="ml-2 space-y-0.5">
        {group.tasks.map((task) => (
          <TodoTaskComponent key={task.id} task={task} />
        ))}
      </div>
    </div>
  );
};

const TaskList: React.FC<TaskListProps> = ({ todoData, tasks, groups }) => {
  // Use todoData if provided (new format)
  if (todoData) {
    return (
      <div className="bg-bg-secondary/60 backdrop-blur rounded-2xl border border-border-default/50 p-5 max-w-md">
        {/* Title */}
        <h3 className="text-text-primary font-medium text-sm mb-4">
          {todoData.title}
        </h3>

        {/* Groups */}
        <div className="space-y-1">
          {todoData.groups.map((group) => (
            <TodoGroupComponent key={group.id} group={group} />
          ))}
        </div>
      </div>
    );
  }

  // Legacy: backward compatibility with old tasks/groups props
  if (!tasks?.length && !groups?.length) {
    return null;
  }

  const displayGroups = groups || convertToGroups(tasks || []);

  return (
    <div className="bg-bg-secondary/60 backdrop-blur rounded-2xl border border-border-default/50 p-5 max-w-md">
      <div className="space-y-1">
        {displayGroups.map((group) => (
          <TodoGroupComponent
            key={group.id}
            group={{
              ...group,
              tasks: group.tasks.map(t => ({ id: t.id, name: t.name, status: t.status })),
            }}
          />
        ))}
      </div>
    </div>
  );
};

// Legacy helper
const convertToGroups = (tasks: TaskItem[]): TaskGroup[] => {
  const defaultGroups: TaskGroup[] = [
    { id: 'planning', icon: '✏️', title: '制片规划', tasks: [] },
    { id: 'editing', icon: '✂️', title: '构建剪辑', tasks: [] },
    { id: 'voiceover', icon: '🎙️', title: '旁白配音', tasks: [] },
    { id: 'review', icon: '🔍', title: '审片检查', tasks: [] },
  ];

  const keywordToGroup: Record<string, string> = {
    '规划': 'planning', '策划': 'planning', '分析': 'planning',
    '剪辑': 'editing', '素材': 'editing', '时间轴': 'editing', '动画': 'editing',
    '配音': 'voiceover', '音频': 'voiceover', '混音': 'voiceover',
    '检查': 'review', '审片': 'review', '修复': 'review', '优化': 'review',
  };

  tasks.forEach((task) => {
    let assigned = false;
    for (const [keyword, groupId] of Object.entries(keywordToGroup)) {
      if (task.name.includes(keyword)) {
        const group = defaultGroups.find(g => g.id === groupId);
        if (group) {
          group.tasks.push(task);
          assigned = true;
          break;
        }
      }
    }
    if (!assigned) {
      defaultGroups[0].tasks.push(task);
    }
  });

  return defaultGroups.filter(g => g.tasks.length > 0);
};

export default TaskList;
