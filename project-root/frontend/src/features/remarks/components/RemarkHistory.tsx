import React, { useState } from 'react';
import { toast } from 'sonner';
import { getRemark } from '@/features/remarks/api/remarks';
import type { RemarkHistoryEntry } from '@/types/remarks';

const STATUS_LABELS: Record<string, string> = {
  new: 'Новое',
  in_progress: 'В работе',
  resolved: 'Устранено',
  rejected: 'Отклонено',
  deferred: 'Отложено',
  closed: 'Закрыто',
};

function statusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status;
}

function actionLabel(h: RemarkHistoryEntry): string {
  if (h.action === 'status_change' && h.new_status) {
    return `Смена статуса: ${statusLabel(h.old_status ?? '?')} → ${statusLabel(h.new_status)}`;
  }
  switch (h.action) {
    case 'assignee_change':
      return 'Смена исполнителя';
    case 'priority_change':
      return 'Смена приоритета';
    case 'comment':
      return 'Комментарий';
    case 'create':
    case 'created':
      return 'Замечание создано';
    default:
      return h.action;
  }
}

interface RemarkHistoryProps {
  remarkId: string;
  /** Раскрыт сразу (без клика по кнопке) */
  defaultOpen?: boolean;
  /** Не рендерить собственную кнопку-переключатель (управление снаружи) */
  hideToggle?: boolean;
}

/**
 * Кнопка «История» + раскрываемый таймлайн событий замечания
 * (кто, когда, какое действие). Данные подгружаются лениво по первому открытию.
 */
export const RemarkHistory: React.FC<RemarkHistoryProps> = ({
  remarkId,
  defaultOpen = false,
  hideToggle = false,
}) => {
  const [open, setOpen] = useState(defaultOpen);
  const [entries, setEntries] = useState<RemarkHistoryEntry[] | null>(null);
  const [loading, setLoading] = useState(false);

  const c = {
    text: 'var(--text-secondary)',
    muted: 'var(--text-tertiary)',
    border: 'var(--border-default)',
    dot: 'var(--brand-iris, #5B7CFF)',
  };

  const load = async () => {
    if (entries !== null || loading) return;
    setLoading(true);
    try {
      const detail = await getRemark(remarkId);
      setEntries(detail.history ?? []);
    } catch {
      toast.error('Не удалось загрузить историю замечания');
      setOpen(false);
    } finally {
      setLoading(false);
    }
  };

  const toggle = () => {
    if (open) {
      setOpen(false);
      return;
    }
    setOpen(true);
    void load();
  };

  // При defaultOpen данные подгружаются сразу при монтировании
  React.useEffect(() => {
    if (open && entries === null && !loading) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  return (
    <div>
      {!hideToggle && (
      <button
        type="button"
        onClick={toggle}
        className="text-xs px-2 py-1 rounded border font-medium transition-colors hover:opacity-80"
        style={{ color: 'var(--text-tertiary)', borderColor: 'var(--border-default)', background: 'transparent' }}
      >
        {open ? '▴ Скрыть историю' : '▾ История'}
      </button>
      )}
      {open && (
        <div className="mt-2 pt-2 border-t" style={{ borderColor: c.border }}>
          {loading && entries === null ? (
            <p className="text-xs" style={{ color: c.muted }}>Загрузка истории…</p>
          ) : (entries?.length ?? 0) === 0 ? (
            <p className="text-xs" style={{ color: c.muted }}>История пуста</p>
          ) : (
            <div className="space-y-1.5">
              {(entries ?? []).map((h, idx) => (
                <div key={idx} className="flex items-start gap-2 text-xs">
                  <span className="mt-1 w-1.5 h-1.5 rounded-full shrink-0" style={{ background: c.dot }} />
                  <div className="min-w-0">
                    <span style={{ color: c.text }}>
                      {h.user_name || `Пользователь #${h.user_id}`}
                    </span>
                    <span style={{ color: c.muted }}>
                      {' · '}{h.timestamp ? new Date(h.timestamp).toLocaleString('ru-RU') : '—'}
                    </span>
                    <div style={{ color: c.muted }}>
                      {actionLabel(h)}
                      {h.comment && h.action !== 'created' && h.action !== 'create' && (
                        <span style={{ color: c.text }}> — {h.comment}</span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
