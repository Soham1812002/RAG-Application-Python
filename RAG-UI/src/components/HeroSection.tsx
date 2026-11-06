import { useNavigate } from 'react-router-dom';
import { MessageSquare, ArrowRight, Zap, Shield, Sparkles, Database } from 'lucide-react';

export default function HeroSection() {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-slate-950 text-white flex flex-col justify-between relative overflow-hidden">
      {/* Background glow effects */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[600px] h-[350px] bg-indigo-600/20 blur-[120px] pointer-events-none rounded-full" />
      <div className="absolute bottom-10 right-10 w-[400px] h-[300px] bg-purple-600/15 blur-[140px] pointer-events-none rounded-full" />

      {/* Navigation Bar */}
      <nav className="w-full max-w-6xl mx-auto px-6 py-6 flex items-center justify-between z-10">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-600 to-purple-600 flex items-center justify-center font-bold text-white shadow-lg shadow-indigo-600/30">
            ⚡
          </div>
          <span className="font-bold text-lg tracking-tight text-white">FastAPI + React</span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate('/chat')}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 border border-indigo-500/30 font-medium text-xs md:text-sm transition-all"
          >
            <MessageSquare size={16} />
            <span>Open Chatbot</span>
          </button>
          <button
            onClick={() => navigate('/documents')}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800/60 hover:bg-slate-800 text-slate-300 border border-slate-700/60 font-medium text-xs md:text-sm transition-all"
          >
            <Database size={16} />
            <span>Knowledge Base</span>
          </button>
        </div>
      </nav>

      {/* Hero Content */}
      <div className="flex-1 flex items-center justify-center px-6 py-12 z-10">
        <div className="text-center max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-indigo-950/80 border border-indigo-800/60 text-indigo-300 text-xs font-semibold mb-6 shadow-inner">
            <Sparkles size={14} className="text-indigo-400" />
            <span>FastAPI Backend Integrated</span>
          </div>

          <h1 className="text-5xl md:text-7xl font-extrabold text-white mb-6 leading-tight tracking-tight">
            Next-Gen AI Chat <br />
            <span className="bg-gradient-to-r from-indigo-400 via-purple-300 to-pink-400 bg-clip-text text-transparent">
              FastAPI & React
            </span>
          </h1>

          <p className="text-lg md:text-xl text-slate-400 mb-10 leading-relaxed max-w-2xl mx-auto">
            A fast, type-safe chatbot UI connected seamlessly with your Python FastAPI backend services, session history, and real-time responses.
          </p>

          <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
            <button
              onClick={() => navigate('/chat')}
              className="w-full sm:w-auto px-8 py-3.5 bg-indigo-600 hover:bg-indigo-500 text-white font-semibold rounded-xl transition duration-300 shadow-xl shadow-indigo-600/30 flex items-center justify-center gap-2 group"
            >
              <span>Launch Chatbot</span>
              <ArrowRight size={18} className="group-hover:translate-x-1 transition-transform" />
            </button>
            <a
              href="http://localhost:8000/docs"
              target="_blank"
              rel="noreferrer"
              className="w-full sm:w-auto px-8 py-3.5 bg-slate-900 text-slate-300 font-semibold rounded-xl hover:bg-slate-800 hover:text-white transition duration-300 border border-slate-700/80"
            >
              FastAPI Swagger Docs
            </a>
          </div>

          {/* Feature Badges */}
          <div className="mt-16 grid grid-cols-1 md:grid-cols-3 gap-5 text-left">
            <div className="bg-slate-900/60 backdrop-blur-md p-5 rounded-2xl border border-slate-800 shadow-sm">
              <div className="w-10 h-10 rounded-xl bg-indigo-600/20 text-indigo-400 flex items-center justify-center mb-3">
                <Zap size={20} />
              </div>
              <h3 className="text-base font-semibold text-white mb-1">Function-Based Architecture</h3>
              <p className="text-slate-400 text-xs leading-relaxed">
                Clean React functional components, custom hooks, and pure fetch services.
              </p>
            </div>

            <div className="bg-slate-900/60 backdrop-blur-md p-5 rounded-2xl border border-slate-800 shadow-sm">
              <div className="w-10 h-10 rounded-xl bg-purple-600/20 text-purple-400 flex items-center justify-center mb-3">
                <Shield size={20} />
              </div>
              <h3 className="text-base font-semibold text-white mb-1">FastAPI Integration</h3>
              <p className="text-slate-400 text-xs leading-relaxed">
                Configured with REST endpoints, proxying support, and session state persistence.
              </p>
            </div>

            <div className="bg-slate-900/60 backdrop-blur-md p-5 rounded-2xl border border-slate-800 shadow-sm">
              <div className="w-10 h-10 rounded-xl bg-pink-600/20 text-pink-400 flex items-center justify-center mb-3">
                <MessageSquare size={20} />
              </div>
              <h3 className="text-base font-semibold text-white mb-1">Rich Markdown & Code</h3>
              <p className="text-slate-400 text-xs leading-relaxed">
                Full markdown rendering, code block snippets, and one-click copy.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <footer className="w-full text-center py-6 text-xs text-slate-500 border-t border-slate-800/60 z-10">
        React 19 + TypeScript + Vite + Tailwind CSS + Python FastAPI
      </footer>
    </div>
  );
}
