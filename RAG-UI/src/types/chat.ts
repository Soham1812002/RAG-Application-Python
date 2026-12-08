export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: number;
  status?: 'sending' | 'sent' | 'error';
  error?: string;
  backendSessionId?: number | string;
  images?: string[];
  sources?: Array<{
    title?: string;
    snippet?: string;
    source?: string;
    similarity?: number;
    chunk_id?: number;
    document_id?: number;
  }>;
}

export interface ChatSession {
  id: string;
  backendSessionId?: number;
  title: string;
  messages: ChatMessage[];
  createdAt: number;
  updatedAt: number;
}

export type ReasoningEffort = 'low' | 'medium' | 'high';

export interface ChatRequestPayload {
  content: string;
  response_style?: string;
  reasoning_effort?: ReasoningEffort;
  images?: string[];
  max_tokens?: number;
}

export interface ChatResponsePayload {
  response?: string;
  message?: string;
  reply?: string;
  content?: string;
  answer?: string;
  session_id?: string | number;
  sources?: Array<{
    title?: string;
    snippet?: string;
    source?: string;
    similarity?: number;
    chunk_id?: number;
    document_id?: number;
  }>;
  [key: string]: unknown;
}

export interface ChatSettings {
  apiBaseUrl: string;
  chatEndpoint: string;
  useProxy: boolean;
  enableMockFallback: boolean;
}
