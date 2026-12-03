// src/pages/PortfolioPage/components/DocumentViewer/index.tsx
import React from 'react';
import { Document, Project } from '../../types/portfolio';
import { StatusBadge } from '../StatusBadge';
import { ViewerContainer } from '@/components/viewers/ViewerContainer';

interface DocumentViewerProps {
  document: Document | null;
  project: Project | null;
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({
  document,
  project,
}) => {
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
            d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
          />
        </svg>
        <p className="text-lg">Выберите документ для просмотра</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-[var(--bg-app)]">
      {/* Header */}
      <div className="px-6 py-4 border-b border-[var(--border-default)]">
        <h2 className="text-xl font-semibold text-[var(--text-primary)] mb-2">
          {document.name}
        </h2>
        <div className="flex items-center gap-4 text-sm text-[var(--text-secondary)]">
          <span>Проект: {project?.name}</span>
          <span>Ревизия: {document.revision}</span>
          <span>Тип: {document.type.toUpperCase()}</span>
        </div>
      </div>

      {/* Status */}
      <div className="px-6 py-3 border-b border-[var(--border-default)] bg-[var(--bg-surface)]">
        <div className="flex items-center gap-3">
          <span className="text-sm text-[var(--text-secondary)]">Статус:</span>
          <StatusBadge status={document.status} size="md" />
          {document.hasRemarks && (
            <span className="flex items-center gap-1 text-sm text-orange-500">
              <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                <path d="M18 10c0 3.866-3.582 7-8 7a8.841 8.841 0 01-4.083-.98L2 17l1.338-3.123C2.493 12.767 2 11.434 2 10c0-3.866 3.582-7 8-7s8 3.134 8 7zM7 9H5v2h2V9zm8 0h-2v2h2V9zM9 9h2v2H9V9z" />
              </svg>
              Есть замечания
            </span>
          )}
        </div>
      </div>

      {/* File Info + Real Viewer */}
      <div className="flex-1 overflow-hidden flex flex-col">
        <div className="bg-[var(--bg-surface)] px-4 py-2 text-xs text-[var(--text-secondary)]">
          <span>Имя файла: </span>
          <span className="text-[var(--text-primary)]">{document.fileName}</span>
          <span className="mx-2">|</span>
          <span>Обновлено: </span>
          <span className="text-[var(--text-primary)]">
            {new Date(document.lastUpdated).toLocaleString('ru-RU')}
          </span>
        </div>
        <div className="flex-1 overflow-hidden">
          <ViewerContainer
            fileName={document.fileName}
            fileUrl={document.fileUrl}
            mock={!document.fileUrl}
          />
        </div>
      </div>
    </div>
  );
};
