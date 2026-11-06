import type { DocumentItem, DocumentListResponse, DocumentCreatePayload } from '../types/document';
import { defaultSettings, getBaseUrl } from './chatApi';

/**
 * Lists ingested documents with pagination
 */
export async function fetchDocuments(
  limit: number = 50,
  offset: number = 0
): Promise<DocumentListResponse> {
  const base = getBaseUrl(defaultSettings);
  const url = `${base}/api/v1/documents?limit=${limit}&offset=${offset}`;

  const response = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });

  if (!response.ok) {
    let errorMsg = `HTTP ${response.status}: ${response.statusText}`;
    try {
      const err = await response.json();
      if (err.detail) errorMsg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore
    }
    throw new Error(errorMsg);
  }

  return response.json();
}

/**
 * Uploads a document file (.pdf, .txt, .md) to FastAPI knowledge base
 */
export async function uploadDocumentFile(
  file: File,
  customTitle?: string
): Promise<DocumentItem> {
  const base = getBaseUrl(defaultSettings);
  const url = `${base}/api/v1/documents/upload`;

  const formData = new FormData();
  formData.append('file', file);
  if (customTitle && customTitle.trim()) {
    formData.append('title', customTitle.trim());
  }

  const response = await fetch(url, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    let errorMsg = `Upload failed (${response.status}: ${response.statusText})`;
    try {
      const err = await response.json();
      if (err.detail) errorMsg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore
    }
    throw new Error(errorMsg);
  }

  return response.json();
}

/**
 * Ingests raw text directly into FastAPI knowledge base
 */
export async function ingestRawDocument(
  payload: DocumentCreatePayload
): Promise<DocumentItem> {
  const base = getBaseUrl(defaultSettings);
  const url = `${base}/api/v1/documents`;

  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    let errorMsg = `Ingestion failed (${response.status}: ${response.statusText})`;
    try {
      const err = await response.json();
      if (err.detail) errorMsg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore
    }
    throw new Error(errorMsg);
  }

  return response.json();
}

/**
 * Deletes a document and all its vector chunks
 */
export async function deleteDocument(documentId: number): Promise<void> {
  const base = getBaseUrl(defaultSettings);
  const url = `${base}/api/v1/documents/${documentId}`;

  const response = await fetch(url, {
    method: 'DELETE',
  });

  if (!response.ok && response.status !== 204) {
    let errorMsg = `Deletion failed (${response.status}: ${response.statusText})`;
    try {
      const err = await response.json();
      if (err.detail) errorMsg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore
    }
    throw new Error(errorMsg);
  }
}

/**
 * Fetches details for a single document
 */
export async function fetchDocumentDetails(documentId: number): Promise<DocumentItem> {
  const base = getBaseUrl(defaultSettings);
  const url = `${base}/api/v1/documents/${documentId}`;

  const response = await fetch(url, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });

  if (!response.ok) {
    throw new Error(`Failed to load document (${response.status})`);
  }

  return response.json();
}
