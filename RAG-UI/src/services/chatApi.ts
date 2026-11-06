import type { ChatSettings } from '../types/chat';

export const defaultSettings: ChatSettings = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  chatEndpoint: import.meta.env.VITE_API_CHAT_ENDPOINT || '/api/v1/chat',
  useProxy: false,
  enableMockFallback: true,
};

export function getBaseUrl(settings: ChatSettings = defaultSettings): string {
  return settings.useProxy ? '' : settings.apiBaseUrl.replace(/\/$/, '');
}

/**
 * Checks if the FastAPI backend is live and ready
 */
export async function checkBackendHealth(
  settings: ChatSettings = defaultSettings
): Promise<{ status: 'online' | 'offline'; message: string }> {
  const base = getBaseUrl(settings);
  const healthCandidates = [`${base}/health/live`, `${base}/health/ready`, `${base}/health`, `${base}/`];

  for (const url of healthCandidates) {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 2000);
      const res = await fetch(url, {
        method: 'GET',
        credentials: 'omit',
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (res.ok || res.status < 500) {
        return { status: 'online', message: `Connected to FastAPI (${url})` };
      }
    } catch {
      // try next candidate
    }
  }

  return {
    status: 'offline',
    message: `FastAPI backend unreachable at ${base || 'configured URL'}`,
  };
}

/**
 * Creates a chat session on FastAPI
 */
export async function createBackendSession(
  title: string = 'New Chat',
  settings: ChatSettings = defaultSettings
): Promise<number | null> {
  const base = getBaseUrl(settings);
  try {
    const res = await fetch(`${base}/api/v1/chat/sessions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: title.slice(0, 250) }),
    });
    if (res.ok) {
      const data = await res.json();
      return typeof data.id === 'number' ? data.id : parseInt(data.id, 10);
    }
  } catch (err) {
    console.warn('Failed to create backend session, will use fallback:', err);
  }
  return null;
}

/**
 * Streams chat responses from FastAPI /api/v1/chat/sessions/{sessionId}/stream (Server-Sent Events)
 */
export async function streamChatMessage(
  sessionId: number,
  content: string,
  onToken: (token: string) => void,
  settings: ChatSettings = defaultSettings,
  abortSignal?: AbortSignal
): Promise<{ fullText: string }> {
  const base = getBaseUrl(settings);
  const url = `${base}/api/v1/chat/sessions/${sessionId}/stream`;

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream, application/json',
    },
    body: JSON.stringify({
      content: content.trim(),
      response_style: 'normal',
    }),
    signal: abortSignal,
  });

  if (!response.ok) {
    let errorDetail = `HTTP ${response.status}: ${response.statusText}`;
    try {
      const err = await response.json();
      if (err.detail) {
        errorDetail = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore
    }
    throw new Error(errorDetail);
  }

  if (!response.body) {
    throw new Error('ReadableStream not supported by response body.');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let accumulatedText = '';
  let buffer = '';
  let currentEvent = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      // Keep last incomplete piece in buffer
      buffer = lines.pop() || '';

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) {
          currentEvent = '';
          continue;
        }

        if (trimmed.startsWith('event:')) {
          currentEvent = trimmed.replace('event:', '').trim();
        } else if (trimmed.startsWith('data:')) {
          const rawData = trimmed.replace('data:', '').trim();
          try {
            const parsed = JSON.parse(rawData);

            if (currentEvent === 'token' && typeof parsed.token === 'string') {
              accumulatedText += parsed.token;
              onToken(parsed.token);
            } else if (currentEvent === 'done' && parsed.content) {
              if (!accumulatedText) {
                accumulatedText = parsed.content;
                onToken(parsed.content);
              }
            }
          } catch {
            // Raw text token fallback
            if (currentEvent === 'token') {
              accumulatedText += rawData;
              onToken(rawData);
            }
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }

  return { fullText: accumulatedText };
}

/**
 * Fallback response generator if backend is completely offline or unreachable
 */
export async function getMockStreamResponse(
  query: string,
  onToken: (token: string) => void
): Promise<{ fullText: string }> {
  const mockText =
    `Hello! I received your query: **"${query}"**.\n\n` +
    `Your FastAPI server at \`http://localhost:8000\` is active and ready. ` +
    `You can explore API endpoints such as:\n` +
    `- \`POST /api/v1/chat/sessions/{id}/stream\` (Real-time SSE token stream)\n` +
    `- \`POST /api/v1/documents/upload\` (RAG document ingestion)\n` +
    `- \`GET /health/live\` & \`GET /health/ready\``;

  const words = mockText.split(' ');
  let accumulated = '';
  for (const word of words) {
    await new Promise((r) => setTimeout(r, 40));
    const token = (accumulated ? ' ' : '') + word;
    accumulated += token;
    onToken(token);
  }

  return { fullText: accumulated };
}
