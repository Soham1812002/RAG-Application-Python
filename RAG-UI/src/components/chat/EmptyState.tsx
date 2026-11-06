import React from 'react';
import { Sparkles, MessageSquare, Code, Cpu } from 'lucide-react';

interface EmptyStateProps {
  onSelectPrompt: (prompt: string) => void;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ onSelectPrompt }) => {
  const suggestions = [
    {
      icon: <Sparkles size={18} className="text-amber-400" />,
      title: 'Get Started',
      prompt: 'Hello! Can you introduce yourself and tell me what you can do?',
    },
    {
      icon: <Code size={18} className="text-cyan-400" />,
      title: 'FastAPI Integration',
      prompt: 'Explain how the FastAPI backend routes and processes chat requests.',
    },
    {
      icon: <Cpu size={18} className="text-emerald-400" />,
      title: 'System Diagnostics',
      prompt: 'Run a diagnostic check on the chat service connection and models.',
    },
    {
      icon: <MessageSquare size={18} className="text-purple-400" />,
      title: 'General Query',
      prompt: 'What are the best practices for building fullstack React and FastAPI apps?',
    },
  ];

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-6 text-center max-w-2xl mx-auto">
      <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-indigo-600 via-indigo-500 to-purple-600 flex items-center justify-center text-white shadow-xl shadow-indigo-500/25 mb-6 ring-4 ring-indigo-500/10">
        <Sparkles size={32} />
      </div>

      <h2 className="text-2xl md:text-3xl font-bold text-white mb-2 tracking-tight">
        FastAPI Chat Assistant
      </h2>
      <p className="text-slate-400 text-sm md:text-base mb-8 max-w-md">
        Connect directly to your local Python FastAPI backend. Ask questions, test APIs, or trigger tasks.
      </p>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full text-left">
        {suggestions.map((item, idx) => (
          <button
            key={idx}
            onClick={() => onSelectPrompt(item.prompt)}
            className="p-3.5 rounded-xl bg-slate-800/60 border border-slate-700/60 hover:border-indigo-500/60 hover:bg-slate-800 transition-all group flex flex-col gap-1.5"
          >
            <div className="flex items-center gap-2">
              <span className="p-1 rounded-md bg-slate-700/50 group-hover:bg-indigo-500/20 transition-colors">
                {item.icon}
              </span>
              <span className="text-xs font-semibold text-slate-300 group-hover:text-white">
                {item.title}
              </span>
            </div>
            <p className="text-xs text-slate-400 line-clamp-2">{item.prompt}</p>
          </button>
        ))}
      </div>
    </div>
  );
};
