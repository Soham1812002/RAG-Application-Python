import React, { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useChat } from '../../hooks/useChat';
import { Sidebar } from './Sidebar';
import { ChatHeader } from './ChatHeader';
import { ChatMessageItem } from './ChatMessageItem';
import { ChatInput } from './ChatInput';
import { EmptyState } from './EmptyState';
import { SettingsModal } from './SettingsModal';

export const ChatContainer: React.FC = () => {
  const navigate = useNavigate();
  const {
    sessions,
    currentSession,
    currentSessionId,
    messages,
    isLoading,
    backendStatus,
    statusMessage,
    settings,
    sendMessage,
    cancelRequest,
    createNewSession,
    selectSession,
    deleteSession,
    clearCurrentSession,
    updateSettings,
    checkBackend,
  } = useChat();

  const [isSidebarOpenMobile, setIsSidebarOpenMobile] = useState(false);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  // Auto scroll to bottom
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const hasOnlyInitialGreeting =
    messages.length <= 1 && (!messages[0] || messages[0].role === 'assistant');

  return (
    <div className="flex h-screen w-full bg-slate-950 text-slate-100 overflow-hidden font-sans">
      {/* Sidebar */}
      <Sidebar
        sessions={sessions}
        currentSessionId={currentSessionId}
        onSelectSession={selectSession}
        onNewSession={createNewSession}
        onDeleteSession={deleteSession}
        backendStatus={backendStatus}
        onOpenSettings={() => setIsSettingsOpen(true)}
        onNavigateHome={() => navigate('/')}
        onNavigateDocuments={() => navigate('/documents')}
        isOpenMobile={isSidebarOpenMobile}
        onCloseMobile={() => setIsSidebarOpenMobile(false)}
      />

      {/* Main Chat Area */}
      <main className="flex-1 flex flex-col min-w-0 h-full bg-slate-900/50">
        <ChatHeader
          title={currentSession?.title || 'Chat'}
          backendStatus={backendStatus}
          onClearChat={clearCurrentSession}
          onOpenSettings={() => setIsSettingsOpen(true)}
          onToggleSidebar={() => setIsSidebarOpenMobile((prev) => !prev)}
        />

        {/* Message Thread */}
        <div className="flex-1 overflow-y-auto">
          {hasOnlyInitialGreeting ? (
            <div className="min-h-full flex flex-col justify-center py-8">
              <EmptyState onSelectPrompt={(prompt) => sendMessage(prompt)} />
            </div>
          ) : (
            <div className="divide-y divide-slate-800/40 pb-6">
              {messages.map((msg) => (
                <ChatMessageItem key={msg.id} message={msg} />
              ))}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input area */}
        <div className="pt-2 bg-gradient-to-t from-slate-950 via-slate-950/80 to-transparent">
          <ChatInput
            onSendMessage={sendMessage}
            isLoading={isLoading}
            onCancel={cancelRequest}
          />
        </div>
      </main>

      {/* Settings Modal */}
      <SettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        settings={settings}
        onSave={updateSettings}
        backendStatus={backendStatus}
        statusMessage={statusMessage}
        onCheckBackend={checkBackend}
      />
    </div>
  );
};
