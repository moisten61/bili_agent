import React from 'react';
import { useNavigate } from 'react-router-dom';

interface NavItem {
  id: string;
  icon: string;
  label: string;
  path: string;
}

const navItems: NavItem[] = [
  { id: 'home', icon: '🏠', label: '首页', path: '/' },
  { id: 'projects', icon: '📁', label: '项目', path: '/projects' },
  { id: 'assets', icon: '📦', label: '资产', path: '/assets' },
];

interface SidebarProps {
  activeItem?: string;
}

const Sidebar: React.FC<SidebarProps> = ({ activeItem = 'home' }) => {
  const navigate = useNavigate();

  return (
    <div className="fixed left-4 top-1/2 -translate-y-1/2 bg-bg-secondary/80 backdrop-blur border border-border-default rounded-2xl flex flex-col items-center p-2 z-10">
      {navItems.map((item) => (
        <button
          key={item.id}
          onClick={() => navigate(item.path)}
          className={`w-14 h-14 mb-2 last:mb-0 rounded-xl flex flex-col items-center justify-center transition-all duration-200 ${
            activeItem === item.id
              ? 'bg-bg-tertiary/80 text-text-primary'
              : 'text-text-secondary hover:bg-bg-tertiary/50 hover:text-text-primary'
          }`}
          title={item.label}
        >
          <span className="text-xl">{item.icon}</span>
          <span className="text-[10px] mt-0.5">{item.label}</span>
        </button>
      ))}
    </div>
  );
};

export default Sidebar;
