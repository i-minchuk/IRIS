import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import {
  GitBranch,
  CheckCircle,
  Clock,
  AlertTriangle,
  ExternalLink,
  UserPlus,
  XCircle,
  FileCheck,
  Loader2,
  Kanban,
  List,
  Filter,
  Briefcase,
  CheckSquare,
  MessageSquare,
} from 'lucide-react';
import { workflowApi, type MyTask } from '@/features/workflow/api/workflowApi';
import ChatPanel from '@/features/chat/components/ChatPanel';
import { getUsers } from '@/features/users/api/users';
import { getProjects } from '@/features/projects/api/projects';
import { useCan } from '@/lib/useCan';
import { useAuth } from '@/context/useAuth';
import Modal from '@/components/ui/Modal';
import Select from '@/components/ui/Select';
import Button from '@/components/ui/Button';
import Badge from '@/components/ui/Badge';
import TasksKanban from '@/features/tasks/components/TasksKanban';
import { PageTabs } from '@/shared/components/PageTabs';
import type { User } from '@/types';
import type { Project } from '@/features/projects/api/projects';

const APPROVAL_TYPE: Record<string, string> = {
  approve: 'Утверждение',
  approve_with_comments: 'Согласование с замечаниями',
  view_only: 'Просмотр',
};

const ASSIGNMENT_TYPE: Record<string, string> = {
  sequential: 'Последовательно',
  parallel: 'Параллельно',
  any: 'Любой исполнитель',
};

type ActionKind = 'approve' | 'reject' | 'delegate' | null;
type ViewMode = 'kanban' | 'list';
type MainTab = 'approval' | 'tasks' | 'chat';

interface ColumnDef {
  key: string;
  title: string;
  icon: React.ReactNode;
  filter: (task: MyTask) => boolean;
  emptyText: string;
}

export default function MyTasksPage() {
  const can = useCan();
  const { user } = useAuth();
  const canRead = can('tasks.read');
  const canApprove = can('workflow.approve');

  const [mainTab, setMainTab] = useState<MainTab>('approval');

  const [tasks, setTasks] = useState<MyTask[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [onlyOverdue, setOnlyOverdue] = useState(false);
  const [viewMode, setViewMode] = useState<ViewMode>('kanban');

  const [actionStepId, setActionStepId] = useState<number | null>(null);
  const [actionKind, setActionKind] = useState<ActionKind>(null);
  const [actionText, setActionText] = useState('');
  const [delegateTo, setDelegateTo] = useState<string>('');
  const [returnToAuthor, setReturnToAuthor] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!canRead) {
      setTasks([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [fetchedTasks, fetchedUsers, fetchedProjects] = await Promise.all([
        workflowApi.getMyTasks(),
        getUsers().catch(() => [] as User[]),
        getProjects().catch(() => [] as Project[]),
      ]);
      setTasks(fetchedTasks);
      setUsers(fetchedUsers);
      setProjects(fetchedProjects);
    } catch {
      toast.error('Не удалось загрузить задачи на согласование');
    } finally {
      setLoading(false);
    }
  }, [canRead]);

  useEffect(() => {
    load();
  }, [load]);

  const filteredTasks = useMemo(
    () => (onlyOverdue ? tasks.filter((t) => t.overdue_hours !== null) : tasks),
    [tasks, onlyOverdue]
  );

  const overdueCount = useMemo(
    () => tasks.filter((t) => t.overdue_hours !== null).length,
    [tasks]
  );

  const columns: ColumnDef[] = useMemo(
    () => [
      {
        key: 'in_progress',
        title: 'На согласовании',
        icon: <GitBranch size={14} />,
        filter: (t) => !t.is_delegated,
        emptyText: 'Нет задач на согласовании',
      },
      {
        key: 'delegated',
        title: 'Делегировано',
        icon: <UserPlus size={14} />,
        filter: (t) => t.is_delegated,
        emptyText: 'Нет делегированных задач',
      },
    ],
    []
  );

  const openAction = (stepId: number, kind: Exclude<ActionKind, null>) => {
    setActionStepId(stepId);
    setActionKind(kind);
    setActionText('');
    setDelegateTo('');
    setReturnToAuthor(true);
  };

  const closeAction = () => {
    setActionStepId(null);
    setActionKind(null);
    setActionText('');
    setDelegateTo('');
    setBusy(false);
  };

  const runAction = async () => {
    if (!actionStepId || !actionKind) return;
    setBusy(true);
    try {
      if (actionKind === 'approve') {
        await workflowApi.approveStep(actionStepId, actionText.trim() || undefined);
        toast.success('Задача согласована');
      } else if (actionKind === 'reject') {
        if (!actionText.trim()) {
          toast.error('Укажите причину отклонения');
          setBusy(false);
          return;
        }
        await workflowApi.rejectStep(actionStepId, actionText.trim(), returnToAuthor);
        toast.success(returnToAuthor ? 'Возвращено автору на доработку' : 'Возвращено на доработку');
      } else if (actionKind === 'delegate') {
        if (!delegateTo) {
          toast.error('Выберите, кому делегировать');
          setBusy(false);
          return;
        }
        await workflowApi.delegateStep(actionStepId, Number(delegateTo), actionText.trim() || undefined);
        toast.success('Задача делегирована');
      }
      closeAction();
      await load();
    } catch {
      // toast об ошибке показал интерцептор
    } finally {
      setBusy(false);
    }
  };

  const currentTask = useMemo(
    () => tasks.find((t) => t.step_id === actionStepId) || null,
    [tasks, actionStepId]
  );

  const userOptions = useMemo(
    () =>
      users
        .filter((u) => u.id !== user?.id)
        .map((u) => ({
          value: String(u.id),
          label: u.full_name || u.username || u.email || `Пользователь #${u.id}`,
        })),
    [users, user?.id]
  );

  const renderTaskCard = (task: MyTask) => {
    const overdue = task.overdue_hours !== null;
    const deadlineDate = task.deadline ? new Date(task.deadline) : null;
    return (
      <div
        key={task.step_id}
        className="rounded-xl p-3.5 transition-all hover:-translate-y-0.5"
        style={{
          background: 'var(--card-bg)',
          border: `1px solid ${overdue ? 'rgba(220,38,38,0.4)' : 'var(--border-default)'}`,
        }}
      >
        <div className="flex items-start gap-3">
          <div
            className="w-9 h-9 rounded-full flex items-center justify-center shrink-0"
            style={
              overdue
                ? { background: 'rgba(220,38,38,0.12)', color: '#DC2626' }
                : { background: 'var(--bg-surface-2)', color: 'var(--brand-iris)' }
            }
          >
            {overdue ? <AlertTriangle size={16} /> : <GitBranch size={16} />}
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm font-bold truncate" style={{ color: 'var(--text-primary)' }}>
                {task.document_name || 'Документ'}
              </span>
              {task.template_name && (
                <Badge variant="info" className="text-xs">
                  {task.template_name}
                </Badge>
              )}
              {task.is_delegated && (
                <Badge variant="warning" className="text-xs">
                  Делегировано
                </Badge>
              )}
            </div>
            <div className="text-xs mt-1" style={{ color: 'var(--text-tertiary)' }}>
              Этап: {task.step_name} · {APPROVAL_TYPE[task.approval_type] ?? task.approval_type}
            </div>
            <div className="text-xs mt-0.5" style={{ color: 'var(--text-tertiary)' }}>
              {ASSIGNMENT_TYPE[task.assignment_type] ?? task.assignment_type}
              {task.assigned_at && ` · назначено ${new Date(task.assigned_at).toLocaleString('ru-RU')}`}
            </div>
            {deadlineDate && (
              <div className="mt-2">
                {overdue ? (
                  <Badge variant="error" className="text-xs inline-flex items-center gap-1">
                    <AlertTriangle size={11} />
                    Просрочено на {task.overdue_hours} ч
                  </Badge>
                ) : (
                  <Badge variant="neutral" className="text-xs inline-flex items-center gap-1">
                    <Clock size={11} />
                    До {deadlineDate.toLocaleString('ru-RU')}
                  </Badge>
                )}
              </div>
            )}
            {canApprove && (
              <div className="flex items-center gap-2 mt-3 flex-wrap">
                <Button
                  variant="success"
                  size="sm"
                  className="text-xs gap-1"
                  leftIcon={<FileCheck size={12} />}
                  onClick={() => openAction(task.step_id, 'approve')}
                >
                  Согласовать
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  className="text-xs gap-1"
                  leftIcon={<XCircle size={12} />}
                  onClick={() => openAction(task.step_id, 'reject')}
                >
                  Отклонить
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="text-xs gap-1"
                  leftIcon={<UserPlus size={12} />}
                  onClick={() => openAction(task.step_id, 'delegate')}
                >
                  Делегировать
                </Button>
              </div>
            )}
            {task.document_id && (
              <div className="mt-2.5">
                <Link
                  to={`/documents/${task.document_id}?tab=workflow`}
                  className="inline-flex items-center gap-1 text-xs font-medium hover:underline"
                  style={{ color: 'var(--brand-iris)' }}
                >
                  Открыть документ
                  <ExternalLink size={11} />
                </Link>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  };

  const renderApprovalKanban = () => (
    <div className="flex flex-col lg:flex-row gap-4 overflow-x-auto pb-2">
      {columns.map((col) => {
        const colTasks = filteredTasks.filter(col.filter);
        return (
          <div
            key={col.key}
            className="flex-1 min-w-[300px] lg:min-w-[320px] rounded-xl flex flex-col"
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
                colTasks.map(renderTaskCard)
              )}
            </div>
          </div>
        );
      })}
    </div>
  );

  const renderApprovalList = () =>
    filteredTasks.length === 0 ? (
      <div className="rounded-xl p-10 text-center" style={{ border: '1px solid var(--border-default)' }}>
        <CheckCircle size={28} className="mx-auto mb-3" style={{ color: '#4F7A4C' }} />
        <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
          {onlyOverdue ? 'Просроченных задач нет' : 'Задач на согласование нет'}
        </p>
        <p className="text-xs mt-1" style={{ color: 'var(--text-tertiary)' }}>
          {onlyOverdue
            ? 'Все дедлайны выдержаны — отличная работа.'
            : 'Новые задачи появятся, когда документ попадёт к вам на этап согласования.'}
        </p>
      </div>
    ) : (
      <div className="space-y-2">{filteredTasks.map(renderTaskCard)}</div>
    );

  const renderApprovalContent = () => (
    <>
      <div className="flex items-center gap-3 flex-wrap">
        <div
          className="inline-flex items-center rounded-lg p-1"
          style={{ background: 'var(--bg-surface)', border: '1px solid var(--border-default)' }}
        >
          <button
            type="button"
            onClick={() => setViewMode('kanban')}
            className={`flex items-center gap-1 text-xs px-2.5 py-1.5 rounded-md transition-colors ${
              viewMode === 'kanban' ? 'font-medium' : ''
            }`}
            style={
              viewMode === 'kanban'
                ? { background: 'var(--bg-surface-2)', color: 'var(--text-primary)' }
                : { color: 'var(--text-secondary)' }
            }
          >
            <Kanban size={13} />
            Канбан
          </button>
          <button
            type="button"
            onClick={() => setViewMode('list')}
            className={`flex items-center gap-1 text-xs px-2.5 py-1.5 rounded-md transition-colors ${
              viewMode === 'list' ? 'font-medium' : ''
            }`}
            style={
              viewMode === 'list'
                ? { background: 'var(--bg-surface-2)', color: 'var(--text-primary)' }
                : { color: 'var(--text-secondary)' }
            }
          >
            <List size={13} />
            Список
          </button>
        </div>
        <label className="flex items-center gap-2 text-xs cursor-pointer" style={{ color: 'var(--text-secondary)' }}>
          <Filter size={13} />
          <input
            type="checkbox"
            checked={onlyOverdue}
            onChange={(e) => setOnlyOverdue(e.target.checked)}
            className="cursor-pointer"
          />
          Только просроченные
        </label>
      </div>

      {loading ? (
        <div className="flex items-center gap-2 text-sm py-10 justify-center" style={{ color: 'var(--text-tertiary)' }}>
          <Loader2 size={16} className="animate-spin" style={{ color: 'var(--brand-iris)' }} />
          Загрузка задач…
        </div>
      ) : (
        <>
          {viewMode === 'kanban' ? renderApprovalKanban() : renderApprovalList()}
          {filteredTasks.length === 0 && viewMode === 'kanban' && (
            <div className="rounded-xl p-10 text-center mt-4" style={{ border: '1px solid var(--border-default)' }}>
              <CheckCircle size={28} className="mx-auto mb-3" style={{ color: '#4F7A4C' }} />
              <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                {onlyOverdue ? 'Просроченных задач нет' : 'Задач на согласование нет'}
              </p>
              <p className="text-xs mt-1" style={{ color: 'var(--text-tertiary)' }}>
                {onlyOverdue
                  ? 'Все дедлайны выдержаны — отличная работа.'
                  : 'Новые задачи появятся, когда документ попадёт к вам на этап согласования.'}
              </p>
            </div>
          )}
        </>
      )}
    </>
  );

  return (
    <div className="w-full pt-2 pb-6 px-4 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold flex items-center gap-2" style={{ color: 'var(--text-primary)' }}>
            <GitBranch size={18} style={{ color: 'var(--brand-iris)' }} />
            Мои задачи
          </h1>
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
            Согласование документов и поручения
            {mainTab === 'approval' && overdueCount > 0 && (
              <span style={{ color: '#DC2626' }}>
                {' '}· {overdueCount} просрочено
              </span>
            )}
          </p>
        </div>
      </div>

      {/* Основные табы */}
      <PageTabs
        tabs={[
          { key: 'approval', label: 'На согласовании', icon: <CheckSquare size={15} />, count: tasks.length || undefined },
          { key: 'tasks', label: 'Поручения', icon: <Briefcase size={15} /> },
          { key: 'chat', label: 'Чат', icon: <MessageSquare size={15} /> },
        ]}
        active={mainTab}
        onChange={(tab) => setMainTab(tab as MainTab)}
        color="#0EA5E9"
      />

      {mainTab === 'approval' && renderApprovalContent()}
      {mainTab === 'tasks' && (
        <TasksKanban
          currentUserId={user?.id}
          users={users}
          projects={projects}
          canEdit={can('tasks.create')}
        />
      )}
      {mainTab === 'chat' && <ChatPanel />}

      {/* Модальное окно действия согласования */}
      <Modal
        isOpen={actionKind !== null}
        onClose={closeAction}
        title={
          actionKind === 'approve'
            ? 'Согласовать задачу'
            : actionKind === 'reject'
            ? 'Отклонить задачу'
            : 'Делегировать задачу'
        }
        size="md"
        footer={
          <div className="flex items-center justify-end gap-2">
            <Button variant="outline" size="sm" onClick={closeAction} disabled={busy}>
              Отмена
            </Button>
            <Button
              variant={actionKind === 'reject' ? 'danger' : actionKind === 'approve' ? 'success' : 'primary'}
              size="sm"
              isLoading={busy}
              onClick={runAction}
              leftIcon={
                actionKind === 'approve' ? <FileCheck size={14} /> : actionKind === 'reject' ? <XCircle size={14} /> : <UserPlus size={14} />
              }
            >
              {actionKind === 'approve' ? 'Согласовать' : actionKind === 'reject' ? 'Отклонить' : 'Делегировать'}
            </Button>
          </div>
        }
      >
        {currentTask && (
          <div className="space-y-4">
            <div className="rounded-lg p-3" style={{ background: 'var(--bg-surface-2)' }}>
              <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                {currentTask.document_name || 'Документ'}
              </p>
              <p className="text-xs mt-0.5" style={{ color: 'var(--text-tertiary)' }}>
                {currentTask.step_name} · {APPROVAL_TYPE[currentTask.approval_type] ?? currentTask.approval_type}
              </p>
            </div>

            {actionKind === 'delegate' && (
              <Select
                label="Исполнитель"
                value={delegateTo}
                onChange={(e) => setDelegateTo(e.target.value)}
                options={userOptions}
                placeholder="— выберите пользователя —"
                required
              />
            )}

            {actionKind === 'reject' && (
              <label className="flex items-center gap-2 text-xs cursor-pointer" style={{ color: 'var(--text-secondary)' }}>
                <input
                  type="checkbox"
                  checked={returnToAuthor}
                  onChange={(e) => setReturnToAuthor(e.target.checked)}
                  className="cursor-pointer"
                />
                Вернуть автору маршрута (иначе — на доработку текущему шагу)
              </label>
            )}

            <div>
              <label className="block text-xs mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                {actionKind === 'approve'
                  ? 'Комментарий к согласованию (необязательно)'
                  : actionKind === 'reject'
                  ? 'Причина отклонения (обязательно)'
                  : 'Причина делегирования (необязательно)'}
              </label>
              <textarea
                value={actionText}
                onChange={(e) => setActionText(e.target.value)}
                rows={3}
                className="w-full px-3 py-2 rounded-md border text-sm resize-none"
                style={{ borderColor: 'var(--border-default)', background: 'var(--bg-surface)', color: 'var(--text-primary)' }}
                placeholder={
                  actionKind === 'approve'
                    ? 'Например: замечаний нет'
                    : actionKind === 'reject'
                    ? 'Укажите, что необходимо доработать'
                    : 'Например: прошу согласовать в моё отсутствие'
                }
              />
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
