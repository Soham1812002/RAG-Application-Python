import React, { useState, useRef, useEffect, type KeyboardEvent } from 'react';
import { Send, Square } from 'lucide-react';

interface ChatInputProps {
  onSendMessage: (message: string) => void;
  isLoading: boolean;
  onCancel: () => void;
  placeholder?: string;
}

export const ChatInput: React.FC<ChatInputProps> = ({
  onSendMessage,
  isLoading,
  onCancel,
  placeholder = 'Type your message... (Press Enter to send, Shift+Enter for newline)',
}) => {
  const [input, setInput] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  // Auto-resize textarea based on scrollHeight
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      const nextHeight = Math.min(textareaRef.current.scrollHeight, 180);
      textareaRef.current.style.height = `${nextHeight}px`;
    }
  }, [input]);

  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (isLoading) return;
    if (!input.trim()) return;

    onSendMessage(input.trim());
    setInput('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="w-full max-w-4xl mx-auto px-4 pb-4">
      <form
        onSubmit={handleSubmit}
        className="relative flex items-end bg-slate-900 border border-slate-700/80 rounded-2xl shadow-xl shadow-black/20 focus-within:border-indigo-500 transition-all overflow-hidden"
      >
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          rows={1}
          className="flex-1 max-h-[180px] py-3.5 pl-4 pr-12 bg-transparent text-slate-100 placeholder-slate-500 focus:outline-none resize-none text-sm md:text-base leading-relaxed"
        />

        <div className="absolute right-2.5 bottom-2.5 flex items-center">
          {isLoading ? (
            <button
              type="button"
              onClick={onCancel}
              className="p-2 rounded-xl bg-red-500/20 text-red-400 hover:bg-red-500/30 transition-colors flex items-center justify-center"
              title="Stop generation"
            >
              <Square size={16} fill="currentColor" />
            </button>
          ) : (
            <button
              type="submit"
              disabled={!input.trim()}
              className="p-2 rounded-xl bg-indigo-600 text-white disabled:opacity-40 disabled:hover:bg-indigo-600 hover:bg-indigo-500 transition-all flex items-center justify-center shadow-md shadow-indigo-600/30"
              title="Send message"
            >
              <Send size={16} />
            </button>
          )}
        </div>
      </form>

      <div className="flex items-center justify-between text-[11px] text-slate-500 mt-2 px-2">
        <span>FastAPI Chat Client</span>
        <span>Enter to send · Shift+Enter for new line</span>
      </div>
    </div>
  );
};
