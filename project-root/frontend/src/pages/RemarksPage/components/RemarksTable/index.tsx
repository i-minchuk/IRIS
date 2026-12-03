import React, { useState } from 'react';
import { Send } from 'lucide-react';
import { RemarkListItem, RemarkPriority, RemarkStatus, REMARK_CATEGORY_LABELS } from '@/types/remarks';
import { RemarkHistory } from '@/features/remarks/components/RemarkHistory';
import { useRemarksStore } from '@/stores/remarksStore';
import { useCan } from '@/shared/hooks/useCan';

interface RemarksTableProps {
  remarks: RemarkListItem[];
  selectedRemarks: Set<string>;
  setSelectedRemarks: React.Dispatch<React.SetStateAction<Set<string>>>;
  priorityColors: Record<RemarkPriority, string>;
  statusColors: Record<RemarkStatus, string>;
}

const STATUS_LABELS: Record<RemarkStatus, string> = {
  new: 'Новое',
  in_progress: 'В работе',
  resolved: 'Устранено',
  rejected: 'Отклонено',
  deferred: 'Отложено',
  closed: 'Закрыто',
};

const PRIORITY_LABELS: Record<RemarkPriority, string> = {
  critical: 'Критический',
  high: 'Высокий',
  medium: 'Средний',
  low: 'Низкий',
};

const WORKFLOW_STATUS_LABELS: Record<string, string> = {
  draft: 'Черновик',
  running: 'На согласовании',
  completed: 'Согласовано',
  paused: 'Приостановлено',
  cancelled: 'Отменено',
  failed: 'Ошибка',
};

const workflowStatusColors: Record<string, string> = {
  draft: 'bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-200',
  running: 'bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200',
  completed: 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200',
  paused: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200',
  cancelled: 'bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200',
  failed: 'bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200',
};

export const RemarksTable: React.FC<RemarksTableProps> = ({
  remarks,
  selectedRemarks,
  setSelectedRemarks,
  priorityColors,
  statusColors,
}) => {
  const { startWorkflow } = useRemarksStore();
  const canWrite = useCan('remarks.write');
  const [historyRemarkId, setHistoryRemarkId] = useState<string | null>(null);
  const toggleSelect = (id: string) => {
    const newSet = new Set(selectedRemarks);
    if (newSet.has(id)) {
      newSet.delete(id);
    } else {
      newSet.add(id);
    }
    setSelectedRemarks(newSet);
  };

  const toggleSelectAll = () => {
    if (selectedRemarks.size === remarks.length) {
      setSelectedRemarks(new Set());
    } else {
      setSelectedRemarks(new Set(remarks.map(r => r.id)));
    }
  };

  if (remarks.length === 0) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center text-[var(--text-muted)]">
          <div className="text-4xl mb-3">📋</div>
          <div className="text-sm font-bold">Замечаний не найдено</div>
          <div className="text-xs mt-2">Создайте новое замечание или измените фильтры</div>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-[var(--bg-surface)] rounded-lg overflow-hidden">
      <table className="w-full">
        <thead className="bg-[var(--bg-app)] border-b border-[var(--border-default)]">
          <tr>
            <th className="px-3 py-2 text-left">
              <input
                type="checkbox"
                checked={selectedRemarks.size === remarks.length}
                onChange={toggleSelectAll}
                className="rounded bg-[var(--bg-surface-2)] border-[var(--border-default)]"
              />
            </th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">№</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Приоритет</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Статус</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Название</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Категория</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Автор</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Назначено</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Согласование</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Дедлайн</th>
            <th className="px-3 py-2 text-left text-xs font-medium text-[var(--text-secondary)]">Действия</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--border-default)]">
          {remarks.map((remark, index) => (
            <React.Fragment key={remark.id}>
            <tr className="hover:bg-[var(--bg-hover)] transition-colors">
              <td className="px-3 py-3">
                <input
                  type="checkbox"
                  checked={selectedRemarks.has(remark.id)}
                  onChange={() => toggleSelect(remark.id)}
                  className="rounded bg-[var(--bg-surface-2)] border-[var(--border-default)]"
                />
              </td>
              <td className="px-3 py-3 text-xs font-medium text-[var(--text-muted)]">
                {index + 1}
              </td>
              <td className="px-3 py-3">
                <span
                  className={`inline-block w-3.5 h-3.5 rounded-full ${priorityColors[remark.priority]}`}
                  title={PRIORITY_LABELS[remark.priority]}
                />
              </td>
              <td className="px-3 py-3">
                <span className={`px-2 py-0.5 rounded text-xs ${statusColors[remark.status]}`}>
                  {STATUS_LABELS[remark.status] ?? remark.status}
                </span>
              </td>
              <td className="px-3 py-3 text-sm text-[var(--text-primary)]">
                {remark.title}
              </td>
              <td className="px-3 py-3 text-xs text-[var(--text-secondary)]">
                {REMARK_CATEGORY_LABELS[remark.category] ?? remark.category}
              </td>
              <td className="px-3 py-3 text-xs text-[var(--text-secondary)]">
                {remark.author_name}
              </td>
              <td className="px-3 py-3 text-xs text-[var(--text-secondary)]">
                {remark.assignee_name || '—'}
              </td>
              <td className="px-3 py-3">
                {remark.workflow_status ? (
                  <span className={`px-2 py-0.5 rounded text-xs ${workflowStatusColors[remark.workflow_status] || 'bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-200'}`}>
                    {WORKFLOW_STATUS_LABELS[remark.workflow_status] ?? remark.workflow_status}
                  </span>
                ) : remark.workflow_instance_id ? (
                  <span className="px-2 py-0.5 rounded text-xs bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-200">
                    —
                  </span>
                ) : canWrite ? (
                  <button
                    onClick={() => startWorkflow(remark.id)}
                    className="flex items-center gap-1 px-2 py-0.5 bg-[#3b82f6] text-white rounded text-xs hover:bg-[#2563eb] transition-colors"
                    title="Отправить на согласование"
                  >
                    <Send className="w-3 h-3" />
                    На согласование
                  </button>
                ) : null}
              </td>
              <td className="px-3 py-3 text-xs text-[var(--text-secondary)]">
                {remark.due_date ? (
                  <span className={new Date(remark.due_date) < new Date() ? 'text-red-400 font-bold' : ''}>
                    {remark.due_date}
                  </span>
                ) : '—'}
              </td>
              <td className="px-3 py-3">
                <div className="flex items-center gap-2">
                  {canWrite && (
                    <button className="text-[var(--brand-iris)] hover:text-[var(--brand-iris)] text-xs">
                      ✏️
                    </button>
                  )}
                  <button
                    onClick={() =>
                      setHistoryRemarkId(historyRemarkId === remark.id ? null : remark.id)
                    }
                    className={`text-xs px-2 py-0.5 rounded border transition-colors ${
                      historyRemarkId === remark.id
                        ? 'text-[var(--brand-iris)] border-[var(--brand-iris)]'
                        : 'text-[var(--text-muted)] border-[var(--border-default)] hover:text-[var(--text-secondary)] hover:border-[var(--border-default)]'
                    }`}
                  >
                    {historyRemarkId === remark.id ? '▴ История' : '▾ История'}
                  </button>
                </div>
              </td>
            </tr>
            {historyRemarkId === remark.id && (
              <tr className="bg-[var(--bg-app)]">
                <td colSpan={11} className="px-6 py-3">
                  <RemarkHistory
                    remarkId={remark.id}
                    defaultOpen
                    hideToggle
                  />
                </td>
              </tr>
            )}
            </React.Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
};
