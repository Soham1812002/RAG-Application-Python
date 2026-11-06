import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileText,
  Upload,
  Trash2,
  RefreshCw,
  Search,
  ArrowLeft,
  Database,
  Layers,
  AlertCircle,
  CheckCircle2,
} from 'lucide-react';
import { useDocuments } from '../../hooks/useDocuments';
import { DocumentUploadModal } from './DocumentUploadModal';

export const DocumentsPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    documents,
    total,
    isLoading,
    isUploading,
    error,
    successMessage,
    uploadFile,
    ingestText,
    removeDoc,
    refreshDocuments,
    clearMessages,
  } = useDocuments();

  const [searchQuery, setSearchQuery] = useState('');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const filteredDocuments = documents.filter((doc) => {
    const q = searchQuery.toLowerCase();
    return (
      doc.title.toLowerCase().includes(q) ||
      (doc.source && doc.source.toLowerCase().includes(q))
    );
  });

  const totalChunks = documents.reduce((acc, doc) => acc + (doc.chunk_count || 0), 0);

  const handleDelete = async (id: number, title: string) => {
    if (!window.confirm(`Are you sure you want to delete "${title}" and all its vector chunks?`)) {
      return;
    }
    setDeletingId(id);
    try {
      await removeDoc(id);
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* Top Navigation */}
      <header className="h-16 border-b border-slate-800/80 bg-slate-900/60 backdrop-blur-md px-6 flex items-center justify-between sticky top-0 z-30">
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate('/chat')}
            className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition-colors flex items-center gap-2 text-xs font-semibold"
          >
            <ArrowLeft size={16} />
            <span>Back to Chat</span>
          </button>
          <div className="h-4 w-px bg-slate-800" />
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-indigo-600/20 text-indigo-400 flex items-center justify-center">
              <Database size={18} />
            </div>
            <div>
              <h1 className="text-sm md:text-base font-bold text-white tracking-tight">
                Knowledge Base Management
              </h1>
              <p className="text-[11px] text-slate-400">FastAPI RAG Ingestion & Vector Index</p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={() => refreshDocuments()}
            disabled={isLoading}
            className="p-2 rounded-xl bg-slate-800 text-slate-300 hover:text-white hover:bg-slate-700 transition-all text-xs flex items-center gap-1.5"
            title="Refresh documents"
          >
            <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} />
            <span className="hidden sm:inline">Refresh</span>
          </button>

          <button
            onClick={() => setIsUploadModalOpen(true)}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs shadow-lg shadow-indigo-600/25 transition-all"
          >
            <Upload size={14} />
            <span>Upload Document</span>
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 max-w-6xl w-full mx-auto p-4 md:p-8 space-y-6">
        {/* Metric Badges */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="p-4 rounded-2xl bg-slate-900/60 border border-slate-800/80 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-indigo-500/10 text-indigo-400 flex items-center justify-center">
              <FileText size={22} />
            </div>
            <div>
              <span className="text-xs text-slate-400 block">Total Documents</span>
              <span className="text-2xl font-bold text-white">{total}</span>
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-slate-900/60 border border-slate-800/80 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-purple-500/10 text-purple-400 flex items-center justify-center">
              <Layers size={22} />
            </div>
            <div>
              <span className="text-xs text-slate-400 block">Indexed Vector Chunks</span>
              <span className="text-2xl font-bold text-white">{totalChunks}</span>
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-slate-900/60 border border-slate-800/80 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
              <Database size={22} />
            </div>
            <div>
              <span className="text-xs text-slate-400 block">Embedding Storage</span>
              <span className="text-xs font-semibold text-emerald-300">pgvector / PostgreSQL</span>
              <span className="text-[11px] text-slate-500 block">768-dim embeddings</span>
            </div>
          </div>
        </div>

        {/* Alerts */}
        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
            <button
              onClick={clearMessages}
              className="text-xs underline hover:text-white"
            >
              Dismiss
            </button>
          </div>
        )}

        {successMessage && (
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle2 size={16} />
              <span>{successMessage}</span>
            </div>
            <button
              onClick={clearMessages}
              className="text-xs underline hover:text-white"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Filter bar */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="relative w-full sm:w-80">
            <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by title or source..."
              className="w-full pl-10 pr-4 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
            />
          </div>

          <span className="text-xs text-slate-400 self-end sm:self-center">
            Showing {filteredDocuments.length} of {total} documents
          </span>
        </div>

        {/* Documents Table */}
        <div className="rounded-2xl bg-slate-900/60 border border-slate-800/80 overflow-hidden shadow-xl">
          {isLoading ? (
            <div className="py-16 text-center text-slate-400">
              <RefreshCw size={24} className="animate-spin mx-auto mb-2 text-indigo-400" />
              <p className="text-xs">Loading knowledge base documents...</p>
            </div>
          ) : filteredDocuments.length === 0 ? (
            <div className="py-16 text-center text-slate-500">
              <FileText size={40} className="mx-auto mb-3 text-slate-600" />
              <h3 className="text-sm font-semibold text-slate-300 mb-1">No Documents Found</h3>
              <p className="text-xs text-slate-500 max-w-sm mx-auto mb-4">
                {searchQuery
                  ? 'No documents matched your search filter.'
                  : 'Your knowledge base is currently empty. Upload files or paste text to enable RAG answers in Chat.'}
              </p>
              <button
                onClick={() => setIsUploadModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs transition-all shadow-md"
              >
                <Upload size={14} />
                <span>Upload First Document</span>
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 font-semibold uppercase tracking-wider text-[11px]">
                  <tr>
                    <th className="py-3.5 px-4">Document Title</th>
                    <th className="py-3.5 px-4">Source / Origin</th>
                    <th className="py-3.5 px-4 text-center">Chunks</th>
                    <th className="py-3.5 px-4">Created Date</th>
                    <th className="py-3.5 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/50">
                  {filteredDocuments.map((doc) => {
                    const createdDate = new Date(doc.created_at).toLocaleDateString([], {
                      year: 'numeric',
                      month: 'short',
                      day: 'numeric',
                    });

                    return (
                      <tr
                        key={doc.id}
                        className="hover:bg-slate-800/40 transition-colors group"
                      >
                        <td className="py-3.5 px-4 font-medium text-slate-200">
                          <div className="flex items-center gap-2.5">
                            <FileText size={16} className="text-indigo-400 flex-shrink-0" />
                            <span className="truncate max-w-xs md:max-w-md font-semibold text-white">
                              {doc.title}
                            </span>
                          </div>
                        </td>

                        <td className="py-3.5 px-4 text-slate-400">
                          <span className="px-2 py-0.5 rounded-md bg-slate-800 border border-slate-700/60 font-mono text-[10px] text-slate-300 truncate max-w-[200px] inline-block">
                            {doc.source || 'Direct Text'}
                          </span>
                        </td>

                        <td className="py-3.5 px-4 text-center">
                          <span className="px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-300 font-semibold text-[11px] border border-indigo-500/20">
                            {doc.chunk_count} chunks
                          </span>
                        </td>

                        <td className="py-3.5 px-4 text-slate-400">{createdDate}</td>

                        <td className="py-3.5 px-4 text-right">
                          <button
                            onClick={() => handleDelete(doc.id, doc.title)}
                            disabled={deletingId === doc.id}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800 transition-colors disabled:opacity-50"
                            title="Delete document and vector chunks"
                          >
                            <Trash2 size={15} />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>

      {/* Upload Modal */}
      <DocumentUploadModal
        isOpen={isUploadModalOpen}
        onClose={() => setIsUploadModalOpen(false)}
        onUploadFile={uploadFile}
        onIngestText={ingestText}
        isUploading={isUploading}
      />
    </div>
  );
};
