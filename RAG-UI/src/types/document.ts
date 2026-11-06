export interface DocumentItem {
  id: number;
  title: string;
  source?: string;
  doc_metadata?: Record<string, unknown> & {
    filename?: string;
    content_type?: string;
    size?: number;
  };
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface DocumentListResponse {
  items: DocumentItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface DocumentCreatePayload {
  title: string;
  content: string;
  source?: string;
  metadata?: Record<string, unknown>;
}
