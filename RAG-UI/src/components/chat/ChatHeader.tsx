import React from 'react';
import { Menu, Trash2, Settings, Wifi, WifiOff } from 'lucide-react';

interface ChatHeaderProps {
  title: string;
  backendStatus: 'checking' | 'online' | 'offline';
  onClearChat: () => void;
  onOpenSettings: () => void;
  onToggleSidebar: () => void;
}

export const ChatHeader: React.FC<ChatHeaderProps> = ({
  title,
  backendStatus,
  onClearChat,
  onOpenSettings,
  onToggleSidebar,
}) => {
  return (
    <header className="h-14 border-b border-slate-800/80 bg-slate-900/60 backdrop-blur-md px-4 flex items-center justify-between sticky top-0 z-30">
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onToggleSidebar}
          className="md:hidden p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          title="Toggle menu"
        >
          <Menu size={18} />
        </button>

        <div className="flex items-center gap-2 min-w-0">
          <span className="font-semibold text-sm text-slate-100 truncate max-w-[200px] sm:max-w-md">
            {title || 'Chat'}
          </span>
          <span className="hidden sm:inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] bg-slate-800 text-slate-400 border border-slate-700/60">
            {backendStatus === 'online' ? (
              <>
                <Wifi size={11} className="text-emerald-400" />
                <span className="text-emerald-400 font-medium">FastAPI Ready</span>
              </>
            ) : (
              <>
                <WifiOff size={11} className="text-amber-400" />
                <span className="text-amber-400 font-medium">FastAPI Disconnected</span>
              </>
            )}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-1.5">
        <button
          onClick={onClearChat}
          className="p-2 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800 transition-colors"
          title="Clear conversation"
        >
          <Trash2 size={16} />
        </button>
        <button
          onClick={onOpenSettings}
          className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          title="Connection settings"
        >
          <Settings size={16} />
        </button>
      </div>
    </header>
  );
};
