// src/pages/PortfolioPage/components/RemarksPanel/index.tsx
import React, { useState, useEffect } from 'react';
import { Loader2 } from 'lucide-react';
import { Document, Remark } from '../../types/portfolio';
import { AUTHOR_COLORS } from '../../constants/statusColors';
import { getRemarks } from '@/features/remarks/api/remarks';

interface RemarksPanelProps {
  document: Document | null;
}

export const RemarksPanel: React.FC<RemarksPanelProps> = ({ document }) => {
  const [remarks, setRemarks] = useState<Remark[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!document) {
      setRemarks([]);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    const doc = document;
    async function fetchRemarks() {
      try {
        const response = await getRemarks({
          project_id: Number(doc.projectId),
          page: 1,
          page_size: 100,
        });
        if (cancelled) return;
        // Filter remarks for this document if possible, otherwise show all
        const filtered = response.items.filter((r: any) =>
          (doc.documentId && r.document_id === doc.documentId) ||
          (doc.code && r.document_name === doc.code)
        );
        setRemarks(filtered.map((r: any) => ({
          id: String(r.id),
          documentId: doc.id,
          author: {
            type: 'customer' as const,
            name: r.author_name || 'Система',
            color: AUTHOR_COLORS.customer,
          },
          text: r.description || r.title || '',
          createdAt: r.created_at,
          status: r.status === 'resolved' ? 'fixed' : r.status === 'rejected' ? 'rejected' : 'open',
          replies: [],
        })));
      } catch (err) {
        if (!cancelled) setError('Не удалось загрузить замечания');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchRemarks();
    return () => { cancelled = true; };
  }, [document]);

  if (!document) {
    return (
      <div className="flex flex-col items-center justify-center h-full bg-[var(--bg-app)] text-[var(--text-muted)]">
        <svg
          className="w-16 h-16 mb-4"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1.5}
            d="M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z"
          />
        </svg>
        <p className="text-lg">Выберите документ для просмотра замечаний</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-full bg-[var(--bg-app)] text-[var(--text-secondary)]">
        <Loader2 className="animate-spin mb-2" size={20} />
        <p className="text-sm">Загрузка замечаний...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-full bg-[var(--bg-app)] text-[var(--text-secondary)]">
        <p className="text-sm text-red-400">{error}</p>
      </div>
    );
  }

  if (remarks.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full bg-[var(--bg-app)] text-[var(--text-muted)]">
        <svg
          className="w-16 h-16 mb-4"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1.5}
            d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"
          />
        </svg>
        <p className="text-lg">Нет замечаний</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-[var(--bg-app)]">
      {/* Header */}
      <div className="px-4 py-3 border-b border-[var(--border-default)]">
        <h2 className="text-lg font-semibold text-[var(--text-primary)]">
          Замечания ({remarks.length})
        </h2>
      </div>

      {/* Remarks list */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {remarks.map((remark) => (
          <div
            key={remark.id}
            className="bg-[var(--bg-surface)] rounded-lg p-4 border border-[var(--border-default)]"
          >
            {/* Author info */}
            <div className="flex items-center gap-2 mb-3">
              <div
                className="w-2 h-2 rounded-full"
                style={{ backgroundColor: remark.author.color }}
              />
              <span className="text-sm font-medium text-[var(--text-primary)]">
                {remark.author.name}
              </span>
              <span className="text-xs text-[var(--text-secondary)]">
                {new Date(remark.createdAt).toLocaleString('ru-RU')}
              </span>
            </div>

            {/* Remark text */}
            <p className="text-[var(--text-primary)] text-sm mb-3">{remark.text}</p>

            {/* Status */}
            <div className="flex items-center justify-between">
              <span
                className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                  remark.status === 'open'
                    ? 'bg-orange-500/20 text-orange-400'
                    : remark.status === 'fixed'
                    ? 'bg-green-500/20 text-green-400'
                    : 'bg-gray-500/20 text-gray-400'
                }`}
              >
                {remark.status === 'open'
                  ? 'Открыто'
                  : remark.status === 'fixed'
                  ? 'Исправлено'
                  : remark.status === 'rejected'
                  ? 'Отклонено'
                  : 'Инфо'}
              </span>
            </div>

            {/* Replies */}
            {remark.replies && remark.replies.length > 0 && (
              <div className="mt-3 pt-3 border-t border-[var(--border-default)] space-y-2">
                {remark.replies.map((reply) => (
                  <div key={reply.id} className="text-sm">
                    <span className="font-medium text-[var(--text-primary)]">
                      {reply.author}:
                    </span>
                    <span className="text-[var(--text-primary)] ml-2">{reply.text}</span>
                    <span className="text-xs text-[var(--text-secondary)] ml-2">
                      {new Date(reply.date).toLocaleString('ru-RU')}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Add remark button */}
      <div className="p-4 border-t border-[var(--border-default)]">
        <button className="w-full px-4 py-2 bg-[#4F7A4C] hover:bg-[#3d6b41] text-white rounded-lg font-medium transition-colors">
          Добавить замечание
        </button>
      </div>
    </div>
  );
};
