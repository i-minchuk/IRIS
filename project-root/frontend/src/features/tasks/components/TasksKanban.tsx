import { useCallback, useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';
import {
  Plus,
  Play,
  CheckCircle,
  XCircle,
  UserPlus,
  RotateCcw,
  Loader2,
  Calendar,
  AlertTriangle,
  Clock,
  Briefcase,
} from 'lucide-react';
import * as tasksApi from '../api/tasks';
import type { Task, TaskCreateInput, TaskStatus, TaskPriority, TaskType } from '../types';
import type { User } from '@/types';
import type { Project } from '@/features/projects/api/projects';
import Modal from '@/components/ui/Modal';
import Select from '@/components/ui/Select';
import Button from '@/components/ui/Button';
import Badge from '@/components/ui/Badge';

interface Props {
  currentUserId?: number;
  users: User[];
  projects: Project[];
  canEdit: boolean;
}

const STATUS_LABEL: Record<TaskStatus, string> = {
  new: 'Новая',
  in_progress: 'В работе',
  on_hold: 'Приостановлена',
  done: 'Выполнена',
  cancelled: 'Отменена',
  review: 'На проверке',
  approval: 'На согласовании',
};

const STATUS_COLOR: Record<TaskStatus, BadgeVariant> = {
  new: 'neutral',
  in_progress: 'warning',
  on_hold: 'info',
  done: 'success',
  cancelled: 'error',
  review: 'approvals',
  approval: 'approvals',
};

const PRIORITY_LABEL: Record<TaskPriority, string> = {
  low: 'Низкий',
  normal: 'Обычный',
  high: 'Высокий',
  critical: 'Критичный',
};

const TYPE_LABEL: Record<TaskType, string> = {
  production: 'Производство',
  document: 'Документ',
  approval: 'Согласование',
  review: 'Проверка',
  issue: 'Проблема',
  planning: 'Планирование',
  meeting: 'Совещание',
  other: 'Прочее',
};

type BadgeVariant = 'success' | 'warning' | 'error' | 'info' | 'neutral' | 'leaders' | 'engineering' | 'production' | 'docs' | 'approvals' | 'audit';

interface ColumnDef {
  key: string;
  title: string;
  statuses: TaskStatus[];
  icon: React.ReactNode;
  emptyText: string;
  allowedNext?: TaskStatus[];
}

export default function TasksKanban({ currentUserId, users, projects, canEdit }: Props) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  const [form, setForm] = useState<TaskCreateInput>({
    title: '',
    description: '',
    type: 'production',
    priority: 'normal',
    due_date: null,
    assignee_id: currentUserId ?? null,
    project_id: null,
  });
  const [saving, setSaving] = useState(false);

  // Быстрое создание поручения
  const [quickText, setQuickText] = useState('');
  const [quickAssignee, setQuickAssignee] = useState<string>('');
  const [quickProject, setQuickProject] = useState<string>('');
  const [quickSaving, setQuickSaving] = useState(false);

  const [delegateOpen, setDelegateOpen] = useState(false);
  const [delegateTask, setDelegateTask] = useState<Task | null>(null);
  const [delegateTo, setDelegateTo] = useState<string>('');
  const [delegateReason, setDelegateReason] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const items = await tasksApi.getTasks(
        currentUserId ? { assignee_id: currentUserId, page_size: 100 } : { page_size: 100 }
      );
      setTasks(items);
    } catch {
      toast.error('Не удалось загрузить поручения');
    } finally {
      setLoading(false);
    }
  }, [currentUserId]);

  useEffect(() => {
    load();
  }, [load]);

  const columns: ColumnDef[] = useMemo(
    () => [
      {
        key: 'todo',
        title: 'К выполнению',
        statuses: ['new', 'on_hold'],
        icon: <Clock size={14} />,
        emptyText: 'Нет задач к выполнению',
        allowedNext: ['in_progress'],
      },
      {
        key: 'in_progress',
        title: 'В работе',
        statuses: ['in_progress'],
        icon: <Play size={14} />,
        emptyText: 'Нет задач в работе',
        allowedNext: ['done', 'cancelled'],
      },
      {
        key: 'done',
        title: 'Выполнено',
        statuses: ['done'],
        icon: <CheckCircle size={14} />,
        emptyText: 'Нет выполненных задач',
        allowedNext: ['new'],
      },
      {
        key: 'cancelled',
        title: 'Отменено',
        statuses: ['cancelled'],
        icon: <XCircle size={14} />,
        emptyText: 'Нет отменённых задач',
        allowedNext: ['new'],
      },
    ],
    []
  );

  const userOptions = useMemo(
    () =>
      users.map((u) => ({
        value: String(u.id),
        label: u.full_name || u.username || u.email || `Пользователь #${u.id}`,
      })),
    [users]
  );

  const projectOptions = useMemo(
    () =>
      projects.map((p) => ({
        value: String(p.id),
        label: `${p.name} (${p.code})`,
      })),
    [projects]
  );

  const priorityOptions = useMemo(
    () =>
      (['low', 'normal', 'high', 'critical'] as TaskPriority[]).map((p) => ({
        value: p,
        label: PRIORITY_LABEL[p],
      })),
    []
  );

  const typeOptions = useMemo(
    () =>
      (['production', 'document', 'approval', 'review', 'issue', 'planning', 'meeting', 'other'] as TaskType[]).map(
        (t) => ({ value: t, label: TYPE_LABEL[t] })
      ),
    []
  );

  const changeStatus = async (task: Task, status: TaskStatus) => {
    setBusyId(task.id);
    try {
      await tasksApi.updateTaskStatus(task.id, status, status === 'done' ? 100 : undefined);
      toast.success(`Статус изменён на «${STATUS_LABEL[status]}»`);
      await load();
    } catch {
      // toast об ошибке показал интерцептор
    } finally {
      setBusyId(null);
    }
  };

  const openCreate = () => {
    setEditingTask(null);
    setForm({
      title: '',
      description: '',
      type: 'production',
      priority: 'normal',
      due_date: null,
      assignee_id: currentUserId ?? null,
      project_id: null,
    });
    setModalOpen(true);
  };

  const openEdit = (task: Task) => {
    setEditingTask(task);
    setForm({
      title: task.title,
      description: task.description ?? '',
      type: task.type,
      priority: task.priority,
      due_date: task.due_date,
      assignee_id: task.assignee_id,
      project_id: task.project_id,
      document_id: task.document_id ?? undefined,
      estimated_hours: task.estimated_hours ?? undefined,
    });
    setModalOpen(true);
  };

  const saveTask = async () => {
    if (!form.title.trim()) {
      toast.error('Укажите название задачи');
      return;
    }
    setSaving(true);
    try {
      if (editingTask) {
        await tasksApi.updateTask(editingTask.id, form);
        toast.success('Задача обновлена');
      } else {
        await tasksApi.createTask(form);
        toast.success('Задача создана');
      }
      setModalOpen(false);
      await load();
    } catch {
      // toast об ошибке показал интерцептор
    } finally {
      setSaving(false);
    }
  };

  const createQuickTask = async () => {
    const text = quickText.trim();
    if (!text) {
      toast.error('Напишите текст поручения');
      return;
    }
    if (!quickAssignee) {
      toast.error('Выберите исполнителя');
      return;
    }
    setQuickSaving(true);
    try {
      await tasksApi.createTask({
        title: text.length > 100 ? `${text.slice(0, 100)}…` : text,
        description: text,
        type: 'production',
        priority: 'normal',
        due_date: null,
        assignee_id: Number(quickAssignee),
        project_id: quickProject ? Number(quickProject) : null,
      });
      toast.success('Поручение создано');
      setQuickText('');
      setQuickAssignee('');
      setQuickProject('');
      await load();
    } catch {
      // toast об ошибке показал интерцептор
    } finally {
      setQuickSaving(false);
    }
  };

  const openDelegate = (task: Task) => {
    setDelegateTask(task);
    setDelegateTo(task.assignee_id ? String(task.assignee_id) : '');
    setDelegateReason('');
    setDelegateOpen(true);
  };

  const submitDelegate = async () => {
    if (!delegateTask || !delegateTo) return;
    setBusyId(delegateTask.id);
    try {
      await tasksApi.updateTask(delegateTask.id, { assignee_id: Number(delegateTo) });
      toast.success('Задача делегирована');
      setDelegateOpen(false);
      await load();
    } catch {
      // toast об ошибке показал интерцептор
    } finally {
      setBusyId(null);
    }
  };

  const formatDate = (value: string | null) =>
    value ? new Date(value).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric' }) : null;

  const renderTaskCard = (task: Task, column: ColumnDef) => {
    const overdue = task.overdue_days !== null && task.overdue_days > 0;
    const isBusy = busyId === task.id;
    return (
      <div
        key={task.id}
        className="rounded-xl p-3.5 transition-all hover:-translate-y-0.5"
        style={{ background: 'var(--card-bg)', border: '1px solid var(--border-default)' }}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0">
            <p className="text-sm font-bold" style={{ color: 'var(--text-primary)' }}>
              {task.title}
            </p>
            {task.description && (
              <p className="text-xs mt-1 line-clamp-2" style={{ color: 'var(--text-tertiary)' }}>
                {task.description}
              </p>
            )}
          </div>
          <Badge variant={STATUS_COLOR[task.status]} className="text-xs shrink-0">
            {STATUS_LABEL[task.status]}
          </Badge>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 mt-2">
          <Badge variant="neutral" className="text-xs">
            {PRIORITY_LABEL[task.priority]}
          </Badge>
          {task.type && (
            <Badge variant="info" className="text-xs">
              {TYPE_LABEL[task.type]}
            </Badge>
          )}
          {overdue && (
            <Badge variant="error" className="text-xs inline-flex items-center gap-1">
              <AlertTriangle size={10} />
              Просрочена
            </Badge>
          )}
        </div>

        <div className="mt-2 space-y-0.5 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          {task.due_date && (
            <div className="flex items-center gap-1.5">
              <Calendar size={11} />
              Срок: {formatDate(task.due_date)}
            </div>
          )}
          {task.assignee_name && (
            <div className="flex items-center gap-1.5">
              <UserPlus size={11} />
              Исполнитель: {task.assignee_name}
            </div>
          )}
          {task.project_name && (
            <div className="flex items-center gap-1.5">
              <Briefcase size={11} />
              Проект: {task.project_name}
            </div>
          )}
          {task.percent_complete > 0 && (
            <div className="flex items-center gap-1.5">
              <Clock size={11} />
              Готовность: {task.percent_complete}%
            </div>
          )}
        </div>

        {canEdit && (
          <div className="flex items-center gap-2 mt-3 flex-wrap">
            {column.allowedNext?.includes('in_progress') && (
              <Button
                variant="outline"
                size="sm"
                className="text-xs gap-1"
                leftIcon={<Play size={12} />}
                onClick={() => changeStatus(task, 'in_progress')}
                isLoading={isBusy}
              >
                В работу
              </Button>
            )}
            {column.allowedNext?.includes('done') && (
              <Button
                variant="success"
                size="sm"
                className="text-xs gap-1"
                leftIcon={<CheckCircle size={12} />}
                onClick={() => changeStatus(task, 'done')}
                isLoading={isBusy}
              >
                Выполнено
              </Button>
            )}
            {column.allowedNext?.includes('cancelled') && (
              <Button
                variant="danger"
                size="sm"
                className="text-xs gap-1"
                leftIcon={<XCircle size={12} />}
                onClick={() => changeStatus(task, 'cancelled')}
                isLoading={isBusy}
              >
                Отменить
              </Button>
            )}
            {column.allowedNext?.includes('new') && (
              <Button
                variant="outline"
                size="sm"
                className="text-xs gap-1"
                leftIcon={<RotateCcw size={12} />}
                onClick={() => changeStatus(task, 'new')}
                isLoading={isBusy}
              >
                Вернуть
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              className="text-xs gap-1"
              leftIcon={<UserPlus size={12} />}
              onClick={() => openDelegate(task)}
              isLoading={isBusy}
            >
              Делегировать
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="text-xs"
              onClick={() => openEdit(task)}
            >
              Редактировать
            </Button>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      <div className="space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
            Поручения и производственные задачи
          </p>
          {canEdit && (
            <Button variant="ghost" size="sm" className="text-xs gap-1" leftIcon={<Plus size={14} />} onClick={openCreate}>
              Расширенное создание
            </Button>
          )}
        </div>

        {canEdit && (
          <div
            className="rounded-xl p-3 space-y-3"
            style={{ background: 'var(--bg-surface)', border: '1px solid var(--border-default)' }}
          >
            <div>
              <label className="block text-xs mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                Поручение <span style={{ color: 'var(--error)' }}>*</span>
              </label>
              <textarea
                value={quickText}
                onChange={(e) => setQuickText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
                    e.preventDefault();
                    createQuickTask();
                  }
                }}
                rows={2}
                className="w-full px-3 py-2 rounded-md border text-sm resize-none"
                style={{
                  borderColor: 'var(--border-default)',
                  background: 'var(--bg-surface-2)',
                  color: 'var(--text-primary)',
                }}
                placeholder="Напишите, какое поручение нужно поставить исполнителю…"
              />
            </div>
            <div className="flex flex-col sm:flex-row items-start sm:items-end gap-3">
              <div className="w-full sm:w-64">
                <Select
                  label="Исполнитель"
                  value={quickAssignee}
                  onChange={(e) => setQuickAssignee(e.target.value)}
                  options={userOptions}
                  placeholder="— выберите —"
                  required
                />
              </div>
              <div className="w-full sm:w-64">
                <Select
                  label="Проект"
                  value={quickProject}
                  onChange={(e) => setQuickProject(e.target.value)}
                  options={projectOptions}
                  placeholder="— без проекта —"
                />
              </div>
              <div className="flex items-center gap-2 ml-auto w-full sm:w-auto">
                <Button
                  variant="outline"
                  size="sm"
                  className="text-xs flex-1 sm:flex-none"
                  onClick={() => {
                    setQuickText('');
                    setQuickAssignee('');
                    setQuickProject('');
                  }}
                  disabled={quickSaving}
                >
                  Очистить
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  className="text-xs gap-1 flex-1 sm:flex-none"
                  leftIcon={<Plus size={14} />}
                  onClick={createQuickTask}
                  isLoading={quickSaving}
                >
                  Создать задачу
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>

      {loading ? (
        <div className="flex items-center gap-2 text-sm py-10 justify-center" style={{ color: 'var(--text-tertiary)' }}>
          <Loader2 size={16} className="animate-spin" style={{ color: 'var(--brand-iris)' }} />
          Загрузка поручений…
        </div>
      ) : (
        <div className="flex flex-col lg:flex-row gap-4 overflow-x-auto pb-2">
          {columns.map((col) => {
            const colTasks = tasks.filter((t) => col.statuses.includes(t.status));
            return (
              <div
                key={col.key}
                className="flex-1 min-w-[280px] lg:min-w-[260px] rounded-xl flex flex-col"
                style={{ background: 'var(--bg-surface)', border: '1px solid var(--border-default)' }}
              >
                <div
                  className="flex items-center justify-between px-3.5 py-2.5 rounded-t-xl"
                  style={{ borderBottom: '1px solid var(--border-default)' }}
                >
                  <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                    {col.icon}
                    {col.title}
                  </div>
                  <span
                    className="text-xs px-2 py-0.5 rounded-full font-medium"
                    style={{ background: 'var(--bg-surface-2)', color: 'var(--text-secondary)' }}
                  >
                    {colTasks.length}
                  </span>
                </div>
                <div className="p-3 space-y-3 min-h-[120px]">
                  {colTasks.length === 0 ? (
                    <p className="text-xs text-center py-6" style={{ color: 'var(--text-tertiary)' }}>
                      {col.emptyText}
                    </p>
                  ) : (
                    colTasks.map((t) => renderTaskCard(t, col))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Модалка создания/редактирования */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingTask ? 'Редактировать задачу' : 'Создать задачу'}
        size="md"
        footer={
          <div className="flex items-center justify-end gap-2">
            <Button variant="outline" size="sm" onClick={() => setModalOpen(false)} disabled={saving}>
              Отмена
            </Button>
            <Button size="sm" isLoading={saving} onClick={saveTask} leftIcon={<Plus size={14} />}>
              {editingTask ? 'Сохранить' : 'Создать'}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          <div>
            <label className="block text-xs mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              Название <span style={{ color: 'var(--error)' }}>*</span>
            </label>
            <input
              type="text"
              value={form.title}
              onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
              className="w-full px-3 py-2 rounded-md border text-sm"
              style={{ borderColor: 'var(--border-default)', background: 'var(--bg-surface)', color: 'var(--text-primary)' }}
              placeholder="Например: Разработать компоновочный чертёж"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Select
              label="Исполнитель"
              value={form.assignee_id ?? ''}
              onChange={(e) => setForm((f) => ({ ...f, assignee_id: e.target.value ? Number(e.target.value) : null }))}
              options={userOptions}
              placeholder="— выберите —"
            />
            <Select
              label="Проект"
              value={form.project_id ?? ''}
              onChange={(e) => setForm((f) => ({ ...f, project_id: e.target.value ? Number(e.target.value) : null }))}
              options={projectOptions}
              placeholder="— выберите —"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                Срок выполнения
              </label>
              <input
                type="datetime-local"
                value={form.due_date ? form.due_date.slice(0, 16) : ''}
                onChange={(e) =>
                  setForm((f) => ({ ...f, due_date: e.target.value ? new Date(e.target.value).toISOString() : null }))
                }
                className="w-full px-3 py-2 rounded-md border text-sm"
                style={{ borderColor: 'var(--border-default)', background: 'var(--bg-surface)', color: 'var(--text-primary)' }}
              />
            </div>
            <Select
              label="Приоритет"
              value={form.priority ?? 'normal'}
              onChange={(e) => setForm((f) => ({ ...f, priority: e.target.value as TaskPriority }))}
              options={priorityOptions}
            />
            <Select
              label="Тип"
              value={form.type ?? 'production'}
              onChange={(e) => setForm((f) => ({ ...f, type: e.target.value as TaskType }))}
              options={typeOptions}
            />
          </div>

          <div>
            <label className="block text-xs mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              Описание
            </label>
            <textarea
              value={form.description ?? ''}
              onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
              rows={3}
              className="w-full px-3 py-2 rounded-md border text-sm resize-none"
              style={{ borderColor: 'var(--border-default)', background: 'var(--bg-surface)', color: 'var(--text-primary)' }}
              placeholder="Опишите, что нужно сделать"
            />
          </div>
        </div>
      </Modal>

      {/* Модалка делегирования */}
      <Modal
        isOpen={delegateOpen}
        onClose={() => setDelegateOpen(false)}
        title="Делегировать задачу"
        size="sm"
        footer={
          <div className="flex items-center justify-end gap-2">
            <Button variant="outline" size="sm" onClick={() => setDelegateOpen(false)} disabled={busyId !== null}>
              Отмена
            </Button>
            <Button
              size="sm"
              isLoading={busyId !== null}
              onClick={submitDelegate}
              leftIcon={<UserPlus size={14} />}
            >
              Делегировать
            </Button>
          </div>
        }
      >
        {delegateTask && (
          <div className="space-y-4">
            <div className="rounded-lg p-3" style={{ background: 'var(--bg-surface-2)' }}>
              <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                {delegateTask.title}
              </p>
              <p className="text-xs mt-0.5" style={{ color: 'var(--text-tertiary)' }}>
                {STATUS_LABEL[delegateTask.status]} · {PRIORITY_LABEL[delegateTask.priority]}
              </p>
            </div>
            <Select
              label="Новый исполнитель"
              value={delegateTo}
              onChange={(e) => setDelegateTo(e.target.value)}
              options={userOptions}
              placeholder="— выберите пользователя —"
              required
            />
            <div>
              <label className="block text-xs mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                Причина делегирования (необязательно)
              </label>
              <textarea
                value={delegateReason}
                onChange={(e) => setDelegateReason(e.target.value)}
                rows={2}
                className="w-full px-3 py-2 rounded-md border text-sm resize-none"
                style={{ borderColor: 'var(--border-default)', background: 'var(--bg-surface)', color: 'var(--text-primary)' }}
                placeholder="Например: прошу взять задачу в моё отсутствие"
              />
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
