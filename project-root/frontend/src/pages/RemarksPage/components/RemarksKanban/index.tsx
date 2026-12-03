import React, { useState } from 'react';
import { RemarkListItem, RemarkPriority, RemarkCategory, REMARK_CATEGORY_LABELS } from '@/types/remarks';
import { RemarkHistory } from '@/features/remarks/components/RemarkHistory';

interface RemarksKanbanProps {
  remarks: RemarkListItem[];
  priorityColors: Record<RemarkPriority, string>;
  /** Вызывается при перетаскивании карточки в другую колонку */
  onStatusChange?: (remarkId: string, status: string) => void;
}

const columns = [
  { id: 'new', label: 'Новые', color: 'bg-blue-500' },
  { id: 'in_progress', label: 'В работе', color: 'bg-yellow-500' },
  { id: 'resolved', label: 'Решённые', color: 'bg-green-500' },
  { id: 'rejected', label: 'Отклонённые', color: 'bg-red-500' },
  { id: 'deferred', label: 'Отложенные', color: 'bg-gray-500' },
];

export const RemarksKanban: React.FC<RemarksKanbanProps> = ({
  remarks,
  priorityColors,
  onStatusChange,
}) => {
  const [draggingId, setDraggingId] = useState<string | null>(null);
  const [dragOverColumn, setDragOverColumn] = useState<string | null>(null);

  const getRemarksByStatus = (status: string) => {
    return remarks.filter(r => r.status === status);
  };

  const handleDrop = (e: React.DragEvent, columnId: string) => {
    e.preventDefault();
    setDragOverColumn(null);
    const remarkId = e.dataTransfer.getData('text/plain');
    if (!remarkId || !onStatusChange) return;
    const remark = remarks.find(r => r.id === remarkId);
    if (!remark || remark.status === columnId) return;
    onStatusChange(remarkId, columnId);
  };

  return (
    <div className="flex gap-4 h-full overflow-x-auto pb-4">
      {columns.map((column) => {
        const columnRemarks = getRemarksByStatus(column.id);
        const isDropTarget = dragOverColumn === column.id && draggingId !== null;

        return (
          <div
            key={column.id}
            className={`flex-shrink-0 w-80 bg-[var(--bg-surface)] rounded-lg flex flex-col transition-all ${
              isDropTarget ? 'ring-2 ring-[#3b82f6] bg-[var(--bg-surface-2)]' : ''
            }`}
            onDragOver={(e) => {
              if (!draggingId) return;
              e.preventDefault();
              e.dataTransfer.dropEffect = 'move';
              if (dragOverColumn !== column.id) setDragOverColumn(column.id);
            }}
            onDragLeave={() => {
              if (dragOverColumn === column.id) setDragOverColumn(null);
            }}
            onDrop={(e) => handleDrop(e, column.id)}
          >
            <div className={`px-4 py-3 rounded-t-lg ${column.color} text-white`}>
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold">{column.label}</h3>
                <span className="text-xs bg-white/20 px-2 py-0.5 rounded">
                  {columnRemarks.length}
                </span>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-3 space-y-2 min-h-[120px]">
              {columnRemarks.length === 0 ? (
                <div className="text-center py-8 text-[var(--text-muted)] text-xs">
                  {isDropTarget ? 'Отпустите, чтобы переместить' : 'Нет замечаний'}
                </div>
              ) : (
                columnRemarks.map((remark) => (
                  <div
                    key={remark.id}
                    draggable={Boolean(onStatusChange)}
                    onDragStart={(e) => {
                      e.dataTransfer.setData('text/plain', remark.id);
                      e.dataTransfer.effectAllowed = 'move';
                      setDraggingId(remark.id);
                    }}
                    onDragEnd={() => {
                      setDraggingId(null);
                      setDragOverColumn(null);
                    }}
                    className={`bg-[var(--bg-app)] rounded-lg p-3 border border-[var(--border-default)] hover:border-[var(--brand-iris)] transition-colors ${
                      draggingId === remark.id ? 'opacity-40' : ''
                    } ${onStatusChange ? 'cursor-grab active:cursor-grabbing' : ''}`}
                  >
                    <div className={`h-1 rounded-t-lg mb-2 ${priorityColors[remark.priority] ?? ''}`}></div>
                    <h4 className="text-sm text-[var(--text-primary)] font-medium line-clamp-2 mb-2">
                      {remark.title}
                    </h4>
                    <span className="inline-block px-2 py-0.5 bg-[var(--bg-surface-2)] text-[var(--text-secondary)] rounded text-xs mb-2">
                      {REMARK_CATEGORY_LABELS[remark.category as RemarkCategory] ?? remark.category ?? 'Прочее'}
                    </span>
                    <div className="flex items-center justify-between mt-2">
                      <div className="flex items-center gap-1 text-xs text-[var(--text-muted)]">
                        <span>👤 {remark.author_name?.split(' ')[0] ?? '—'}</span>
                      </div>
                      {remark.assignee_name && (
                        <div className="flex items-center gap-1 text-xs text-[var(--brand-iris)]">
                          <span>✅ {remark.assignee_name.split(' ')[0]}</span>
                        </div>
                      )}
                    </div>
                    {remark.due_date && (
                      <div className="mt-2 text-xs text-[var(--text-muted)]">
                        📅 {remark.due_date}
                      </div>
                    )}
                    <div className="mt-2">
                      <RemarkHistory remarkId={remark.id} />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};
