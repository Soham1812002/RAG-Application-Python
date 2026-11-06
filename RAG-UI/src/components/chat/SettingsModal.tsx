import React, { useState } from 'react';
import { X, Settings2, RefreshCw, CheckCircle2, XCircle } from 'lucide-react';
import type { ChatSettings } from '../../types/chat';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  settings: ChatSettings;
  onSave: (settings: Partial<ChatSettings>) => void;
  backendStatus: 'checking' | 'online' | 'offline';
  statusMessage: string;
  onCheckBackend: () => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  isOpen,
  onClose,
  settings,
  onSave,
  backendStatus,
  statusMessage,
  onCheckBackend,
}) => {
  const [baseUrl, setBaseUrl] = useState(settings.apiBaseUrl);
  const [endpoint, setEndpoint] = useState(settings.chatEndpoint);
  const [useProxy, setUseProxy] = useState(settings.useProxy);
  const [enableMockFallback, setEnableMockFallback] = useState(settings.enableMockFallback);

  if (!isOpen) return null;

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    onSave({
      apiBaseUrl: baseUrl.trim(),
      chatEndpoint: endpoint.trim(),
      useProxy,
      enableMockFallback,
    });
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="w-full max-w-lg bg-slate-900 border border-slate-700 rounded-2xl shadow-2xl p-6 text-slate-200">
        <div className="flex items-center justify-between pb-4 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <Settings2 size={20} className="text-indigo-400" />
            <h3 className="font-semibold text-lg text-white">FastAPI Connection Settings</h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <X size={18} />
          </button>
        </div>

        {/* Backend Status Card */}
        <div className="my-4 p-3.5 rounded-xl bg-slate-800/80 border border-slate-700/80 flex items-center justify-between">
          <div className="flex items-center gap-3">
            {backendStatus === 'online' ? (
              <CheckCircle2 size={20} className="text-emerald-400" />
            ) : backendStatus === 'checking' ? (
              <RefreshCw size={20} className="text-amber-400 animate-spin" />
            ) : (
              <XCircle size={20} className="text-rose-400" />
            )}
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Backend Status
              </div>
              <div className="text-xs text-slate-200 font-medium">
                {statusMessage || (backendStatus === 'online' ? 'Connected' : 'Offline / Unreachable')}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onCheckBackend}
            className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-slate-200 transition-colors flex items-center gap-1.5"
          >
            <RefreshCw size={12} />
            Test
          </button>
        </div>

        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">
              FastAPI Base URL
            </label>
            <input
              type="text"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="http://localhost:8000"
              disabled={useProxy}
              className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
            />
            <span className="text-[11px] text-slate-500 mt-1 block">
              Default: http://localhost:8000
            </span>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">
              Chat Endpoint Path
            </label>
            <input
              type="text"
              value={endpoint}
              onChange={(e) => setEndpoint(e.target.value)}
              placeholder="/api/v1/chat"
              className="w-full px-3.5 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
            />
            <span className="text-[11px] text-slate-500 mt-1 block">
              Matches FastAPI router path: /api/v1/chat
            </span>
          </div>

          <div className="space-y-2 pt-2 border-t border-slate-800">
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={useProxy}
                onChange={(e) => setUseProxy(e.target.checked)}
                className="w-4 h-4 rounded text-indigo-600 bg-slate-950 border-slate-700 focus:ring-indigo-500"
              />
              <span className="text-xs text-slate-300">
                Use Vite Dev Proxy (routes <code>/api</code> through Vite server to prevent CORS)
              </span>
            </label>

            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={enableMockFallback}
                onChange={(e) => setEnableMockFallback(e.target.checked)}
                className="w-4 h-4 rounded text-indigo-600 bg-slate-950 border-slate-700 focus:ring-indigo-500"
              />
              <span className="text-xs text-slate-300">
                Enable Demo Fallback response if FastAPI backend is offline
              </span>
            </label>
          </div>

          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-5 py-2 rounded-xl text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white shadow-lg shadow-indigo-600/25 transition-all"
            >
              Save Changes
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
