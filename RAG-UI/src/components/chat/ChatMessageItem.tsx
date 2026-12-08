import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { Bot, User, Copy, Check, AlertCircle, Loader2, Volume2, VolumeX } from 'lucide-react';
import type { ChatMessage } from '../../types/chat';

interface ChatMessageItemProps {
  message: ChatMessage;
}

export const ChatMessageItem: React.FC<ChatMessageItemProps> = ({ message }) => {
  const [copied, setCopied] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const isAssistant = message.role === 'assistant';
  const isError = message.status === 'error';
  const isSending = message.status === 'sending';

  const toggleSpeak = () => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(message.content);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  const copyToClipboard = () => {
    navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const formattedTime = new Date(message.timestamp).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });

  return (
    <div
      className={`group flex gap-3 px-4 py-4 md:px-6 transition-colors ${
        isAssistant ? 'bg-slate-900/60' : 'bg-transparent'
      }`}
    >
      {/* Avatar */}
      <div className="flex-shrink-0 mt-0.5">
        {isAssistant ? (
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white shadow-md shadow-indigo-500/20">
            <Bot size={18} />
          </div>
        ) : (
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
            <User size={18} />
          </div>
        )}
      </div>

      {/* Message Body */}
      <div className="flex-1 min-w-0 space-y-1">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              {isAssistant ? 'Jarvis' : 'You'}
            </span>
            <span className="text-[11px] text-slate-500">{formattedTime}</span>
          </div>

          {/* Action Buttons */}
          {message.content && !isSending && (
            <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
              {isAssistant && typeof window !== 'undefined' && 'speechSynthesis' in window && (
                <button
                  onClick={toggleSpeak}
                  className="p-1 text-slate-400 hover:text-slate-200 rounded hover:bg-slate-800"
                  title={speaking ? 'Stop reading' : 'Read aloud'}
                >
                  {speaking ? <VolumeX size={14} className="text-indigo-400" /> : <Volume2 size={14} />}
                </button>
              )}
              <button
                onClick={copyToClipboard}
                className="p-1 text-slate-400 hover:text-slate-200 rounded hover:bg-slate-800"
                title="Copy message"
              >
                {copied ? <Check size={14} className="text-emerald-400" /> : <Copy size={14} />}
              </button>
            </div>
          )}
        </div>

        {/* Attached Images */}
        {message.images && message.images.length > 0 && (
          <div className="flex flex-wrap gap-2 py-1">
            {message.images.map((img, idx) => (
              <img
                key={idx}
                src={img}
                alt={`Uploaded ${idx + 1}`}
                className="max-h-48 rounded-lg border border-slate-700 object-contain"
              />
            ))}
          </div>
        )}

        {/* Content */}
        {isSending && !message.content ? (
          <div className="flex items-center gap-2.5 py-2 text-sm text-indigo-300">
            <Loader2 size={16} className="animate-spin text-indigo-400" />
            <span className="animate-pulse font-medium">Processing...</span>
          </div>
        ) : (
          <div
            className={`prose prose-invert max-w-none text-sm md:text-base leading-relaxed break-words ${
              isError ? 'text-red-300' : 'text-slate-200'
            }`}
          >
            <ReactMarkdown
              components={{
                p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
                pre: ({ children }) => (
                  <pre className="bg-slate-950 text-slate-200 p-3 rounded-lg border border-slate-800 my-2 overflow-x-auto text-xs md:text-sm">
                    {children}
                  </pre>
                ),
                code: ({ children, className }) => {
                  const isInline = !className;
                  return isInline ? (
                    <code className="bg-slate-800 text-indigo-300 px-1.5 py-0.5 rounded text-xs">
                      {children}
                    </code>
                  ) : (
                    <code className={className}>{children}</code>
                  );
                },
                ul: ({ children }) => <ul className="list-disc pl-5 my-2 space-y-1">{children}</ul>,
                ol: ({ children }) => (
                  <ol className="list-decimal pl-5 my-2 space-y-1">{children}</ol>
                ),
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {/* Error icon/note */}
        {isError && (
          <div className="flex items-center gap-1.5 text-xs text-red-400 mt-1">
            <AlertCircle size={13} />
            <span>Delivery failed. Check backend connection or server logs.</span>
          </div>
        )}
      </div>
    </div>
  );
};
