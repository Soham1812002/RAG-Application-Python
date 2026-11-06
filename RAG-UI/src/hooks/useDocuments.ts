import { useState, useEffect, useCallback } from 'react';
import type { DocumentItem, DocumentCreatePayload } from '../types/document';
import {
  fetchDocuments,
  uploadDocumentFile,
  ingestRawDocument,
  deleteDocument,
} from '../services/documentApi';

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const clearMessages = () => {
    setError(null);
    setSuccessMessage(null);
  };

  const loadDocuments = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchDocuments(100, 0);
      setDocuments(data.items || []);
      setTotal(data.total || 0);
    } catch (err: unknown) {
      const e = err as Error;
      setError(e.message || 'Failed to fetch documents from FastAPI.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const uploadFile = useCallback(
    async (file: File, title?: string) => {
      setIsUploading(true);
      clearMessages();
      try {
        const newDoc = await uploadDocumentFile(file, title);
        setDocuments((prev) => [newDoc, ...prev]);
        setTotal((prev) => prev + 1);
        setSuccessMessage(`Document "${newDoc.title}" uploaded & indexed successfully!`);
        return newDoc;
      } catch (err: unknown) {
        const e = err as Error;
        setError(e.message || 'File upload failed.');
        throw err;
      } finally {
        setIsUploading(false);
      }
    },
    []
  );

  const ingestText = useCallback(
    async (payload: DocumentCreatePayload) => {
      setIsUploading(true);
      clearMessages();
      try {
        const newDoc = await ingestRawDocument(payload);
        setDocuments((prev) => [newDoc, ...prev]);
        setTotal((prev) => prev + 1);
        setSuccessMessage(`Document "${newDoc.title}" ingested & indexed successfully!`);
        return newDoc;
      } catch (err: unknown) {
        const e = err as Error;
        setError(e.message || 'Text ingestion failed.');
        throw err;
      } finally {
        setIsUploading(false);
      }
    },
    []
  );

  const removeDoc = useCallback(
    async (id: number) => {
      clearMessages();
      try {
        await deleteDocument(id);
        setDocuments((prev) => prev.filter((d) => d.id !== id));
        setTotal((prev) => Math.max(0, prev - 1));
        setSuccessMessage('Document removed from knowledge base.');
      } catch (err: unknown) {
        const e = err as Error;
        setError(e.message || 'Failed to delete document.');
        throw err;
      }
    },
    []
  );

  return {
    documents,
    total,
    isLoading,
    isUploading,
    error,
    successMessage,
    uploadFile,
    ingestText,
    removeDoc,
    refreshDocuments: loadDocuments,
    clearMessages,
  };
}
