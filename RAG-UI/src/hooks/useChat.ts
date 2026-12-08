import { useState, useEffect, useRef, useCallback } from 'react';
import type { ChatMessage, ChatSession, ChatSettings, ReasoningEffort } from '../types/chat';
import {
  checkBackendHealth,
  createBackendSession,
  streamChatMessage,
  getMockStreamResponse,
  defaultSettings,
} from '../services/chatApi';

const STORAGE_KEY_SESSIONS = 'chat_sessions_v2';
const STORAGE_KEY_SETTINGS = 'chat_settings_v2';

function createDefaultSession(): ChatSession {
  const id = `session-${Date.now()}`;
  return {
    id,
    title: 'New Conversation',
    createdAt: Date.now(),
    updatedAt: Date.now(),
    messages: [
      {
        id: `welcome-${Date.now()}`,
        role: 'assistant',
        content:
          '👋 Hello! I am Jarvis, your Knowledge Base AI assistant.\n\nAsk me anything about your uploaded documents or choose one of the suggested prompts below!',
        timestamp: Date.now(),
        status: 'sent',
      },
    ],
  };
}

export function useChat() {
  const [sessions, setSessions] = useState<ChatSession[]>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY_SESSIONS);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed;
        }
      }
    } catch {
      // ignore
    }
    return [createDefaultSession()];
  });

  const [currentSessionId, setCurrentSessionId] = useState<string>(() => sessions[0]?.id || '');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [statusMessage, setStatusMessage] = useState<string>('');

  const [settings, setSettings] = useState<ChatSettings>(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY_SETTINGS);
      if (saved) {
        return { ...defaultSettings, ...JSON.parse(saved) };
      }
    } catch {
      // ignore
    }
    return defaultSettings;
  });

  const abortControllerRef = useRef<AbortController | null>(null);

  // Abort active generation on tab close, page hide, or unmount
  useEffect(() => {
    const handleUnload = () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
    };

    window.addEventListener('beforeunload', handleUnload);
    window.addEventListener('pagehide', handleUnload);

    return () => {
      window.removeEventListener('beforeunload', handleUnload);
      window.removeEventListener('pagehide', handleUnload);
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
    };
  }, []);

  // Sync sessions
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY_SESSIONS, JSON.stringify(sessions));
    } catch {
      // ignore
    }
  }, [sessions]);

  // Sync settings
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY_SETTINGS, JSON.stringify(settings));
    } catch {
      // ignore
    }
  }, [settings]);

  // Health check
  const verifyBackend = useCallback(async () => {
    setBackendStatus('checking');
    const health = await checkBackendHealth(settings);
    setBackendStatus(health.status);
    setStatusMessage(health.message);
  }, [settings]);

  useEffect(() => {
    verifyBackend();
    const interval = setInterval(verifyBackend, 15000);
    return () => clearInterval(interval);
  }, [verifyBackend]);

  const activeSession = sessions.find((s) => s.id === currentSessionId) || sessions[0];

  const updateCurrentSession = useCallback(
    (updater: (session: ChatSession) => ChatSession) => {
      setSessions((prev) =>
        prev.map((s) => {
          if (s.id === currentSessionId) {
            return updater(s);
          }
          return s;
        })
      );
    },
    [currentSessionId]
  );

  const sendMessage = useCallback(
    async (
      text: string,
      reasoningEffort: ReasoningEffort = 'medium',
      images: string[] = []
    ) => {
      const trimmed = text.trim();
      if (!trimmed || isLoading) return;

      setError(null);

      const userMessageId = `msg-user-${Date.now()}`;
      const assistantMessageId = `msg-asst-${Date.now()}`;

      const userMessage: ChatMessage = {
        id: userMessageId,
        role: 'user',
        content: trimmed,
        timestamp: Date.now(),
        status: 'sent',
        ...(images.length > 0 ? { images } : {}),
      };

      const assistantMessage: ChatMessage = {
        id: assistantMessageId,
        role: 'assistant',
        content: '',
        timestamp: Date.now(),
        status: 'sending',
      };

      // Add user message & empty assistant placeholder
      updateCurrentSession((curr) => {
        let newTitle = curr.title;
        if (newTitle === 'New Conversation') {
          newTitle = trimmed.slice(0, 32) + (trimmed.length > 32 ? '...' : '');
        }
        return {
          ...curr,
          title: newTitle,
          messages: [...curr.messages, userMessage, assistantMessage],
          updatedAt: Date.now(),
        };
      });

      setIsLoading(true);

      const controller = new AbortController();
      abortControllerRef.current = controller;

      try {
        // Ensure we have a backend session id
        let backendSessionId = activeSession?.backendSessionId;
        if (!backendSessionId) {
          const createdId = await createBackendSession(
            activeSession?.title || trimmed.slice(0, 32),
            settings
          );
          if (createdId) {
            backendSessionId = createdId;
            updateCurrentSession((s) => ({ ...s, backendSessionId: createdId }));
          }
        }

        if (backendSessionId) {
          // Stream directly from FastAPI SSE endpoint
          let accumulatedContent = '';

          await streamChatMessage(
            backendSessionId,
            trimmed,
            (token) => {
              accumulatedContent += token;
              updateCurrentSession((s) => ({
                ...s,
                messages: s.messages.map((m) =>
                  m.id === assistantMessageId
                    ? { ...m, content: accumulatedContent, status: 'sending' }
                    : m
                ),
              }));
            },
            settings,
            controller.signal,
            reasoningEffort,
            images
          );

          // Mark done
          updateCurrentSession((s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === assistantMessageId ? { ...m, status: 'sent' } : m
            ),
          }));
        } else {
          // Fallback if backend session creation didn't succeed
          let fallbackContent = '';
          await getMockStreamResponse(trimmed, (token) => {
            fallbackContent += token;
            updateCurrentSession((s) => ({
              ...s,
              messages: s.messages.map((m) =>
                m.id === assistantMessageId
                  ? { ...m, content: fallbackContent, status: 'sending' }
                  : m
              ),
            }));
          });

          updateCurrentSession((s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === assistantMessageId ? { ...m, status: 'sent' } : m
            ),
          }));
        }
      } catch (err: unknown) {
        const e = err as Error;
        if (e.name === 'AbortError') {
          updateCurrentSession((s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === assistantMessageId ? { ...m, status: 'sent' } : m
            ),
          }));
        } else {
          const errMsg = e.message || 'Error communicating with FastAPI.';
          setError(errMsg);
          updateCurrentSession((s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === assistantMessageId
                ? {
                    ...m,
                    content: `⚠️ **Error**: ${errMsg}`,
                    status: 'error',
                    error: errMsg,
                  }
                : m
            ),
          }));
        }
      } finally {
        setIsLoading(false);
        abortControllerRef.current = null;
      }
    },
    [activeSession, isLoading, settings, updateCurrentSession]
  );

  const cancelRequest = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setIsLoading(false);
    }
  }, []);

  const createNewSession = useCallback(async () => {
    const newSession = createDefaultSession();
    const createdId = await createBackendSession('New Conversation', settings);
    if (createdId) {
      newSession.backendSessionId = createdId;
    }
    setSessions((prev) => [newSession, ...prev]);
    setCurrentSessionId(newSession.id);
  }, [settings]);

  const selectSession = useCallback((id: string) => {
    setCurrentSessionId(id);
    setError(null);
  }, []);

  const deleteSession = useCallback(
    (id: string) => {
      setSessions((prev) => {
        const filtered = prev.filter((s) => s.id !== id);
        if (filtered.length === 0) {
          const fresh = createDefaultSession();
          setCurrentSessionId(fresh.id);
          return [fresh];
        }
        if (currentSessionId === id) {
          setCurrentSessionId(filtered[0].id);
        }
        return filtered;
      });
    },
    [currentSessionId]
  );

  const clearCurrentSession = useCallback(() => {
    updateCurrentSession((s) => ({
      ...s,
      messages: [
        {
          id: `welcome-${Date.now()}`,
          role: 'assistant',
          content: 'Conversation cleared. How can I help you today?',
          timestamp: Date.now(),
          status: 'sent',
        },
      ],
    }));
  }, [updateCurrentSession]);

  const updateSettings = useCallback((newSettings: Partial<ChatSettings>) => {
    setSettings((prev) => ({ ...prev, ...newSettings }));
  }, []);

  return {
    sessions,
    currentSession: activeSession,
    currentSessionId,
    messages: activeSession?.messages || [],
    isLoading,
    error,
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
    checkBackend: verifyBackend,
  };
}
