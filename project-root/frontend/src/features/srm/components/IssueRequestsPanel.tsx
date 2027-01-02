import { useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';
import {
  Package, Plus, ChevronDown, ChevronUp, X, Pencil, Trash2,
  CheckCircle2, Truck, Archive, ClipboardList, Wrench, Search, Undo2,
} from 'lucide-react';

import { Card, Badge, EmptyState } from '@/components/ui';
import { useCan } from '@/shared/hooks/useCan';
import { useAuth } from '@/context/useAuth';
import { getEmployeeDirectory } from '@/features/users/api/users';
import type { EmployeeContact } from '@/features/users/api/users';
import { getProjects } from '@/features/projects/api/projects';
import type { Project } from '@/features/projects/api/projects';
import type {
  IssueRequest, IssueRequestReturns, IssueRequestStatus,
  ReturnKind, ReturnStatus,
} from '@/types/srm';
import {
  getIssueRequests,
  createIssueRequest,
  updateIssueRequest,
  transitionIssueRequest,
  getStockAvailability,
  getIssueRequestReturns,
} from '@/features/srm/api/srmApi';
import type { StockAvailability } from '@/types/srm';

/** Статусы заявки: подписи, цвета и следующее действие кладовщика. */
const STATUS_CONFIG: Record<
  IssueRequestStatus,
  { label: string; variant: 'info' | 'warning' | 'success' | 'neutral' | 'error'; }
> = {
  submitted: { label: 'Подана', variant: 'info' },
  picking: { label: 'Комплектация', variant: 'warning' },
  issued: { label: 'Выдана монтажникам', variant: 'success' },
  accepted: { label: 'Принято в работу', variant: 'success' },
  packed: { label: 'Упаковано', variant: 'warning' },
  shipped: { label: 'Отгружена', variant: 'success' },
  written_off: { label: 'Списана', variant: 'neutral' },
  cancelled: { label: 'Отменена', variant: 'error' },
};

/** Действия кладовщика: текущий статус -> (целевой статус, подпись, иконка). */
const STOREKEEPER_ACTIONS: Partial<
  Record<IssueRequestStatus, { target: IssueRequestStatus; label: string }>
> = {
  submitted: { target: 'picking', label: 'В комплектацию' },
  picking: { target: 'issued', label: 'Выдано монтажникам' },
  accepted: { target: 'packed', label: 'Упаковано / готово к отгрузке' },
  packed: { target: 'shipped', label: 'Отгружено' },
  shipped: { target: 'written_off', label: 'Списать' },
};

interface ItemDraft {
  name: string;
  quantity: string;
  unit: string;
}

type SortMode = 'new' | 'old' | 'status';

const SORT_OPTIONS: { value: SortMode; label: string }[] = [
  { value: 'new', label: 'Сначала новые' },
  { value: 'old', label: 'Сначала старые' },
  { value: 'status', label: 'По статусу' },
];

/** Порядок статусов для сортировки «по статусу» (этапы маршрута). */
const STATUS_ORDER: IssueRequestStatus[] = [
  'submitted', 'picking', 'issued', 'accepted', 'packed', 'shipped', 'written_off', 'cancelled',
];

/** Чипы фильтра по статусу: ключ -> подпись. */
const STATUS_FILTERS: { key: IssueRequestStatus | 'all'; label: string }[] = [
  { key: 'all', label: 'Все' },
  { key: 'submitted', label: 'Подана' },
  { key: 'picking', label: 'Комплектация' },
  { key: 'issued', label: 'Выдана' },
  { key: 'accepted', label: 'Принято' },
  { key: 'packed', label: 'Упаковано' },
  { key: 'shipped', label: 'Отгружена' },
  { key: 'written_off', label: 'Списана' },
  { key: 'cancelled', label: 'Отменена' },
];

/** Подписи и цвета статусов возвратов в истории заявки. */
const RETURN_STATUS_CONFIG: Record<
  ReturnStatus,
  { label: string; variant: 'info' | 'warning' | 'success' | 'neutral' | 'error' }
> = {
  submitted: { label: 'Ожидает приёмки', variant: 'warning' },
  accepted: { label: 'Принят на склад', variant: 'success' },
  cancelled: { label: 'Отменён', variant: 'error' },
};

/** Подписи и цвета типов возврата (брак / излишек). */
const RETURN_KIND_CONFIG: Record<ReturnKind, { label: string; variant: 'error' | 'info' }> = {
  defect: { label: 'Брак', variant: 'error' },
  excess: { label: 'Излишек', variant: 'info' },
};

function formatQty(value: number): string {
  return Number(value.toFixed(3)).toLocaleString('ru-RU');
}

function formatDate(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  return isNaN(d.getTime()) ? '—' : d.toLocaleDateString('ru-RU');
}

/** Hex (#RRGGBB) → rgba() для подсветки активных чипов. */
function hexToRgba(hex: string, alpha: number): string {
  const h = hex.replace('#', '');
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
  const r = parseInt(full.slice(0, 2), 16);
  const g = parseInt(full.slice(2, 4), 16);
  const b = parseInt(full.slice(4, 6), 16);
  if ([r, g, b].some((v) => Number.isNaN(v))) return hex;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export default function IssueRequestsPanel({ accentColor = '#B45309' }: { accentColor?: string } = {}) {
  const canPto = useCan('srm.issues.pto');
  const canStore = useCan('srm.receipt.write');
  const canInstall = useCan('srm.issues.installer');
  const { user } = useAuth();
  const [requests, setRequests] = useState<IssueRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const [users, setUsers] = useState<EmployeeContact[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<IssueRequest | null>(null);
  // Окно выдачи: кладовщик отмечает выдачу и при необходимости меняет получателя
  const [issuing, setIssuing] = useState<IssueRequest | null>(null);
  const [issueAssigneeId, setIssueAssigneeId] = useState<string>('');
  const [availability, setAvailability] = useState<Record<string, StockAvailability>>({});
  const [issuingReturns, setIssuingReturns] = useState<IssueRequestReturns | null>(null);
  // История «выдано -> возвращено» по проекту заявки (кэш по id заявки)
  const [returnsHistory, setReturnsHistory] = useState<Record<number, IssueRequestReturns>>({});
  const [projectId, setProjectId] = useState('');
  const [assigneeId, setAssigneeId] = useState<string>('');
  const [comment, setComment] = useState('');
  const [items, setItems] = useState<ItemDraft[]>([{ name: '', quantity: '1', unit: 'шт.' }]);
  const [saving, setSaving] = useState(false);
  // Поиск, фильтр по статусу и сортировка
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<IssueRequestStatus | 'all'>('all');
  const [sortMode, setSortMode] = useState<SortMode>('new');

  const load = async () => {
    try {
      setRequests(await getIssueRequests());
    } catch {
      toast.error('Не удалось загрузить заявки на выдачу');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    getEmployeeDirectory().then(setUsers).catch(() => setUsers([]));
    getProjects()
      .then((rows) =>
        setProjects(
          rows.filter((p) => !(p as { archived_at?: string | null }).archived_at),
        ),
      )
      .catch(() => setProjects([]));
  }, []);

  const installers = useMemo(
    () => users.filter((u) => u.role === 'installer' || u.role === 'site_manager'),
    [users],
  );

  // Отфильтрованный и отсортированный список заявок
  const visibleRequests = useMemo(() => {
    const q = search.trim().toLowerCase();
    const filtered = requests.filter((req) => {
      if (statusFilter !== 'all') {
        // «Отгружена» — все когда-либо отгруженные (включая уже списанные после отгрузки)
        if (statusFilter === 'shipped') {
          if (req.status !== 'shipped' && req.status !== 'written_off') return false;
        } else if (req.status !== statusFilter) {
          return false;
        }
      }
      if (!q) return true;
      const haystack = [
        req.number,
        req.project_name ?? '',
        req.assignee_name ?? '',
        req.created_by_name ?? '',
        req.comment ?? '',
        ...req.items.map((it) => it.name),
      ]
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });
    const ts = (s?: string | null) => {
      if (!s) return 0;
      const t = new Date(s).getTime();
      return isNaN(t) ? 0 : t;
    };
    const sorted = [...filtered];
    if (sortMode === 'new') sorted.sort((a, b) => ts(b.created_at) - ts(a.created_at));
    else if (sortMode === 'old') sorted.sort((a, b) => ts(a.created_at) - ts(b.created_at));
    else sorted.sort((a, b) => STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status));
    return sorted;
  }, [requests, search, statusFilter, sortMode]);

  const statusCounts = useMemo(() => {
    const counts: Partial<Record<IssueRequestStatus, number>> = {};
    for (const req of requests) counts[req.status] = (counts[req.status] ?? 0) + 1;
    return counts;
  }, [requests]);

  const openCreate = () => {
    setEditing(null);
    setProjectId('');
    setAssigneeId('');
    setComment('');
    setItems([{ name: '', quantity: '1', unit: 'шт.' }]);
    setModalOpen(true);
  };

  const openEdit = (req: IssueRequest) => {
    setEditing(req);
    setProjectId(req.project_id ? String(req.project_id) : '');
    setAssigneeId(req.assignee_id ? String(req.assignee_id) : '');
    setComment(req.comment ?? '');
    setItems(
      req.items.map((it) => ({
        name: it.name,
        quantity: String(it.quantity),
        unit: it.unit,
      })),
    );
    setModalOpen(true);
  };

  const save = async () => {
    const cleanItems = items.filter((it) => it.name.trim());
    if (cleanItems.length === 0) {
      toast.error('Добавьте хотя бы одну позицию оборудования');
      return;
    }
    const payload = {
      project_id: projectId ? Number(projectId) : null,
      assignee_id: assigneeId ? Number(assigneeId) : null,
      comment: comment.trim() || undefined,
      items: cleanItems.map((it) => ({
        name: it.name.trim(),
        quantity: parseFloat(it.quantity.replace(',', '.')) || 0,
        unit: it.unit.trim() || 'шт.',
      })),
    };
    setSaving(true);
    try {
      if (editing) {
        await updateIssueRequest(editing.id, payload);
        toast.success(`Заявка ${editing.number} обновлена`);
      } else {
        const created = await createIssueRequest(payload);
        toast.success(`Заявка ${created.number} создана и отправлена кладовщику`);
      }
      setModalOpen(false);
      await load();
    } catch {
      toast.error('Не удалось сохранить заявку');
    } finally {
      setSaving(false);
    }
  };

  const doTransition = async (
    req: IssueRequest,
    target: IssueRequestStatus,
    assigneeId?: number | null,
  ) => {
    try {
      const updated = await transitionIssueRequest(req.id, target, assigneeId);
      toast.success(`Заявка ${req.number}: статус «${STATUS_CONFIG[target].label}»`);
      setRequests((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      // Обновляем историю возвратов по проекту заявки
      getIssueRequestReturns(req.id)
        .then((h) => setReturnsHistory((prev) => ({ ...prev, [req.id]: h })))
        .catch(() => undefined);
    } catch (e) {
      const msg =
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      toast.error(typeof msg === 'string' ? msg : 'Не удалось сменить статус');
    }
  };

  const openIssuance = (req: IssueRequest) => {
    setIssuing(req);
    setIssueAssigneeId(req.assignee_id ? String(req.assignee_id) : '');
    setAvailability({});
    setIssuingReturns(null);
    getStockAvailability(req.items.map((it) => it.name))
      .then((rows) =>
        setAvailability(Object.fromEntries(rows.map((r) => [r.name, r]))),
      )
      .catch(() => setAvailability({}));
    getIssueRequestReturns(req.id).then(setIssuingReturns).catch(() => setIssuingReturns(null));
  };

  const confirmIssuance = async () => {
    if (!issuing) return;
    await doTransition(
      issuing,
      'issued',
      issueAssigneeId ? Number(issueAssigneeId) : null,
    );
    setIssuing(null);
  };

  // Позиции, по которым не хватает остатков (выдача будет заблокирована)
  const insufficientItems = issuing
    ? issuing.items.filter((it) => {
        const a = availability[it.name];
        return !a || a.matches === 0 || a.quantity < Number(it.quantity);
      })
    : [];

  const toggleExpand = (id: number) => {
    const willOpen = !expanded.has(id);
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
    if (willOpen) {
      getIssueRequestReturns(id)
        .then((h) => setReturnsHistory((prev) => ({ ...prev, [id]: h })))
        .catch(() => undefined);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
          ПТО подаёт заявку → кладовщик комплектует и выдаёт монтажникам → после
          отгрузки заявка списывается.
        </p>
        {canPto && (
          <button
            type="button"
            onClick={openCreate}
            className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors"
            style={{ backgroundColor: 'var(--brand-iris)', color: '#fff' }}
          >
            <Plus size={16} /> Новая заявка
          </button>
        )}
      </div>

      {/* Поиск, фильтр по статусу и сортировка */}
      {requests.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 flex-wrap">
            <div className="relative flex-1 min-w-56 max-w-md">
              <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-tertiary)' }} />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Поиск: номер, объект, монтажник, позиция…"
                className="w-full text-sm pl-8 pr-3 py-1.5 rounded-md border outline-none"
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  borderColor: 'var(--border-color)',
                  color: 'var(--text-primary)',
                }}
              />
            </div>
            <select
              value={sortMode}
              onChange={(e) => setSortMode(e.target.value as SortMode)}
              className="text-xs px-2 py-1.5 rounded-md border cursor-pointer"
              style={{
                backgroundColor: 'var(--bg-surface-2)',
                borderColor: 'var(--border-default)',
                color: 'var(--text-secondary)',
              }}
              title="Сортировка заявок"
            >
              {SORT_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-1 flex-wrap">
            {STATUS_FILTERS.map((f) => {
              const active = statusFilter === f.key;
              const count = f.key === 'all'
                ? requests.length
                : f.key === 'shipped'
                ? (statusCounts.shipped ?? 0) + (statusCounts.written_off ?? 0)
                : statusCounts[f.key] ?? 0;
              return (
                <button
                  key={f.key}
                  type="button"
                  onClick={() => setStatusFilter(f.key)}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium transition-all"
                  style={{
                    color: active ? accentColor : 'var(--text-secondary)',
                    backgroundColor: active ? hexToRgba(accentColor, 0.14) : 'var(--bg-surface-2)',
                    border: active ? `2px solid ${accentColor}` : '2px solid transparent',
                  }}
                >
                  {f.label}
                  <span style={{ color: 'var(--text-tertiary)' }}>{count}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {loading ? (
        <Card padding="md"><p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Загрузка…</p></Card>
      ) : requests.length === 0 ? (
        <Card padding="md">
          <EmptyState
            icon={Package}
            title="Заявок на выдачу пока нет"
            description={canPto ? 'Создайте первую заявку — кладовщик получит уведомление.' : 'Ожидайте заявки от ПТО.'}
          />
        </Card>
      ) : (
        <div className="space-y-3">
          {visibleRequests.length === 0 && (
            <Card padding="md">
              <p className="text-sm text-center py-4" style={{ color: 'var(--text-tertiary)' }}>
                По вашему запросу заявок не найдено
              </p>
            </Card>
          )}
          {visibleRequests.map((req) => {
            const cfg = STATUS_CONFIG[req.status];
            const action = canStore ? STOREKEEPER_ACTIONS[req.status] : undefined;
            const canEdit = canPto && req.status === 'submitted';
            const canCancel = canPto && (req.status === 'submitted' || req.status === 'picking');
            const isOpen = expanded.has(req.id);
            return (
              <Card key={req.id} padding="md">
                <div className="flex items-start justify-between gap-3 flex-wrap">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <button
                        type="button"
                        onClick={() => toggleExpand(req.id)}
                        className="flex items-center gap-1 font-semibold text-sm"
                        style={{ color: 'var(--text-primary)' }}
                      >
                        {isOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                        {req.number}
                      </button>
                      <Badge variant={cfg.variant}>{cfg.label}</Badge>
                      <span className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
                        {req.items.length} поз.
                      </span>
                    </div>
                    <div className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
                      {req.project_name ? `Объект: ${req.project_name} • ` : ''}
                      Исполнитель: {req.assignee_name ?? '—'} • Подал: {req.created_by_name}
                    </div>
                    <div className="mt-0.5 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                      Выдана: {formatDate(req.issued_at)} • Принята: {formatDate(req.accepted_at)} • Отгружена: {formatDate(req.shipped_at)} • Списана: {formatDate(req.written_off_at)}
                    </div>
                    {req.comment && (
                      <div className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
                        Комментарий: {req.comment}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    {canEdit && (
                      <button
                        type="button"
                        onClick={() => openEdit(req)}
                        className="flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs border transition-colors"
                        style={{ borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
                      >
                        <Pencil size={13} /> Изменить
                      </button>
                    )}
                    {canCancel && (
                      <button
                        type="button"
                        onClick={() => doTransition(req, 'cancelled')}
                        className="flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs border transition-colors"
                        style={{ borderColor: 'var(--error)', color: 'var(--error)' }}
                      >
                        <Trash2 size={13} /> Отменить
                      </button>
                    )}
                    {/* Приёмку подтверждает только назначенный монтажник */}
                    {canInstall && req.status === 'issued' && req.assignee_id === user?.id && (
                      <button
                        type="button"
                        onClick={() => doTransition(req, 'accepted')}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors"
                        style={{ backgroundColor: 'var(--success, #16a34a)', color: '#fff' }}
                      >
                        <Wrench size={13} /> Принято в работу
                      </button>
                    )}
                    {action && (
                      <button
                        type="button"
                        onClick={() =>
                          action.target === 'issued'
                            ? openIssuance(req)
                            : doTransition(req, action.target)
                        }
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors"
                        style={{ backgroundColor: 'var(--brand-iris)', color: '#fff' }}
                      >
                        {action.target === 'issued' && <CheckCircle2 size={13} />}
                        {action.target === 'packed' && <Package size={13} />}
                        {action.target === 'shipped' && <Truck size={13} />}
                        {action.target === 'written_off' && <Archive size={13} />}
                        {action.target === 'picking' && <ClipboardList size={13} />}
                        {action.label}
                      </button>
                    )}
                  </div>
                </div>

                {isOpen && (
                  <div
                    className="mt-3 rounded-lg border overflow-hidden"
                    style={{ borderColor: 'var(--border-color)' }}
                  >
                    <table className="w-full text-sm">
                      <thead>
                        <tr style={{ backgroundColor: 'var(--bg-surface-2)', color: 'var(--text-secondary)' }}>
                          <th className="text-left px-3 py-2 font-medium">Наименование</th>
                          <th className="text-right px-3 py-2 font-medium w-28">Выдано</th>
                          <th className="text-left px-3 py-2 font-medium w-20">Ед.</th>
                          <th className="text-right px-3 py-2 font-medium w-40">Возвращено на склад</th>
                        </tr>
                      </thead>
                      <tbody>
                        {req.items.map((it) => {
                          const total = returnsHistory[req.id]?.totals.find(
                            (t) => t.name === it.name,
                          );
                          return (
                            <tr key={it.id} style={{ borderTop: '1px solid var(--border-color)' }}>
                              <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>{it.name}</td>
                              <td className="px-3 py-2 text-right" style={{ color: 'var(--text-primary)' }}>
                                {formatQty(Number(it.quantity))}
                              </td>
                              <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{it.unit}</td>
                              <td className="px-3 py-2 text-right text-xs">
                                {total && (total.returned_accepted > 0 || total.returned_pending > 0) ? (
                                  <span>
                                    <span style={{ color: 'var(--success, #16a34a)' }}>
                                      +{formatQty(total.returned_accepted)} принято
                                    </span>
                                    {total.returned_pending > 0 && (
                                      <span style={{ color: '#d97706' }}>
                                        {' '}• {formatQty(total.returned_pending)} ожидает
                                      </span>
                                    )}
                                  </span>
                                ) : (
                                  <span style={{ color: 'var(--text-tertiary)' }}>—</span>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>

                    {(returnsHistory[req.id]?.returns.length ?? 0) > 0 && (
                      <div
                        className="px-3 py-2 border-t"
                        style={{ borderColor: 'var(--border-color)', backgroundColor: 'var(--bg-surface-2)' }}
                      >
                        <p
                          className="text-xs font-medium mb-1.5 flex items-center gap-1"
                          style={{ color: 'var(--text-secondary)' }}
                        >
                          <Undo2 size={12} /> Возвраты по проекту (выдано → возвращено)
                        </p>
                        <div className="space-y-1">
                          {returnsHistory[req.id].returns.map((ret) => {
                            const rStatus = RETURN_STATUS_CONFIG[ret.status];
                            const rKind = RETURN_KIND_CONFIG[ret.kind] ?? RETURN_KIND_CONFIG.excess;
                            return (
                              <div
                                key={ret.id}
                                className="flex items-center gap-2 flex-wrap text-xs"
                                style={{ color: 'var(--text-secondary)' }}
                              >
                                <span className="font-medium" style={{ color: 'var(--text-primary)' }}>
                                  {ret.number}
                                </span>
                                <Badge variant={rStatus.variant}>{rStatus.label}</Badge>
                                <Badge variant={rKind.variant}>{rKind.label}</Badge>
                                <span>
                                  {ret.installer_name} • {formatDate(ret.created_at)}
                                  {ret.status === 'accepted' && ret.accepted_at
                                    ? ` • принят ${formatDate(ret.accepted_at)} (${ret.accepted_by_name ?? '—'})`
                                    : ''}
                                </span>
                                <span style={{ color: 'var(--text-tertiary)' }}>
                                  {ret.items
                                    .map((ri) => `${ri.name} — ${formatQty(Number(ri.quantity))} ${ri.unit}`)
                                    .join('; ')}
                                </span>
                                {ret.reason && (
                                  <span style={{ color: 'var(--text-tertiary)' }}>
                                    Причина: {ret.reason}
                                  </span>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}

      {modalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: 'rgba(0,0,0,0.5)' }}
          onClick={() => setModalOpen(false)}
        >
          <div
            className="w-full max-w-2xl rounded-xl border shadow-xl max-h-[90vh] overflow-y-auto"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-color)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              className="flex items-center justify-between px-4 py-3 border-b"
              style={{ borderColor: 'var(--border-color)' }}
            >
              <h3 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                {editing ? `Заявка ${editing.number}` : 'Новая заявка на выдачу оборудования'}
              </h3>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                style={{ color: 'var(--text-secondary)' }}
              >
                <X size={18} />
              </button>
            </div>

            <div className="px-4 py-4 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                    Проект (объект)
                  </label>
                  <select
                    value={projectId}
                    onChange={(e) => setProjectId(e.target.value)}
                    className="w-full text-sm px-3 py-2 rounded-md border"
                    style={{
                      backgroundColor: 'var(--bg-surface)',
                      borderColor: 'var(--border-color)',
                      color: 'var(--text-primary)',
                    }}
                  >
                    <option value="">— выберите проект —</option>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                    Исполнитель (монтажник)
                  </label>
                  <select
                    value={assigneeId}
                    onChange={(e) => setAssigneeId(e.target.value)}
                    className="w-full text-sm px-3 py-2 rounded-md border"
                    style={{
                      backgroundColor: 'var(--bg-surface)',
                      borderColor: 'var(--border-color)',
                      color: 'var(--text-primary)',
                    }}
                  >
                    <option value="">— не назначен —</option>
                    {installers.map((u) => (
                      <option key={u.user_id} value={u.user_id}>
                        {u.full_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                  Комментарий
                </label>
                <textarea
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  rows={2}
                  className="w-full text-sm px-3 py-2 rounded-md border"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                  }}
                  placeholder="Куда и на какие работы выдаётся"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                    Позиции оборудования
                  </label>
                  <button
                    type="button"
                    onClick={() => setItems((prev) => [...prev, { name: '', quantity: '1', unit: 'шт.' }])}
                    className="flex items-center gap-1 text-xs px-2 py-1 rounded-md border transition-colors"
                    style={{ borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
                  >
                    <Plus size={12} /> Добавить позицию
                  </button>
                </div>
                <div className="space-y-2">
                  {items.map((it, idx) => (
                    <div key={idx} className="flex gap-2 items-center">
                      <input
                        value={it.name}
                        onChange={(e) =>
                          setItems((prev) => prev.map((p, i) => (i === idx ? { ...p, name: e.target.value } : p)))
                        }
                        placeholder="Наименование"
                        className="flex-1 text-sm px-3 py-2 rounded-md border"
                        style={{
                          backgroundColor: 'var(--bg-surface)',
                          borderColor: 'var(--border-color)',
                          color: 'var(--text-primary)',
                        }}
                      />
                      <input
                        value={it.quantity}
                        onChange={(e) =>
                          setItems((prev) => prev.map((p, i) => (i === idx ? { ...p, quantity: e.target.value } : p)))
                        }
                        placeholder="Кол-во"
                        className="w-20 text-sm px-2 py-2 rounded-md border text-right"
                        style={{
                          backgroundColor: 'var(--bg-surface)',
                          borderColor: 'var(--border-color)',
                          color: 'var(--text-primary)',
                        }}
                      />
                      <input
                        value={it.unit}
                        onChange={(e) =>
                          setItems((prev) => prev.map((p, i) => (i === idx ? { ...p, unit: e.target.value } : p)))
                        }
                        placeholder="Ед."
                        className="w-16 text-sm px-2 py-2 rounded-md border"
                        style={{
                          backgroundColor: 'var(--bg-surface)',
                          borderColor: 'var(--border-color)',
                          color: 'var(--text-primary)',
                        }}
                      />
                      <button
                        type="button"
                        onClick={() => setItems((prev) => prev.filter((_, i) => i !== idx))}
                        disabled={items.length === 1}
                        style={{ color: 'var(--error)', opacity: items.length === 1 ? 0.3 : 1 }}
                      >
                        <X size={16} />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div
              className="flex items-center justify-end gap-2 px-4 py-3 border-t"
              style={{ borderColor: 'var(--border-color)' }}
            >
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="px-3 py-2 rounded-lg text-sm border transition-colors"
                style={{ borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
              >
                Отмена
              </button>
              <button
                type="button"
                onClick={save}
                disabled={saving}
                className="px-4 py-2 rounded-lg text-sm font-medium transition-colors"
                style={{ backgroundColor: 'var(--brand-iris)', color: '#fff', opacity: saving ? 0.6 : 1 }}
              >
                {saving ? 'Сохранение…' : editing ? 'Сохранить' : 'Создать заявку'}
              </button>
            </div>
          </div>
        </div>
      )}

      {issuing && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: 'rgba(0,0,0,0.5)' }}
          onClick={() => setIssuing(null)}
        >
          <div
            className="w-full max-w-md rounded-xl border shadow-xl"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-color)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              className="flex items-center justify-between px-4 py-3 border-b"
              style={{ borderColor: 'var(--border-color)' }}
            >
              <h3 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                Выдача оборудования: {issuing.number}
              </h3>
              <button
                type="button"
                onClick={() => setIssuing(null)}
                style={{ color: 'var(--text-secondary)' }}
              >
                <X size={18} />
              </button>
            </div>
            <div className="px-4 py-4 space-y-3">
              <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
                Отметьте выдачу и при необходимости укажите получателя. Получателя можно
                изменить без новой заявки от ПТО — монтажник увидит заявку у себя
                в разделе «Мне выдано».
              </p>
              <div>
                <label className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                  Получатель (монтажник)
                </label>
                <select
                  value={issueAssigneeId}
                  onChange={(e) => setIssueAssigneeId(e.target.value)}
                  className="w-full text-sm px-3 py-2 rounded-md border"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                  }}
                >
                  <option value="">— не назначен —</option>
                  {installers.map((u) => (
                    <option key={u.user_id} value={u.user_id}>
                      {u.full_name}
                    </option>
                  ))}
                </select>
              </div>
              {issuing.items.length > 0 && (
                <div
                  className="rounded-lg border px-3 py-2 text-xs space-y-1"
                  style={{ borderColor: 'var(--border-color)' }}
                >
                  {issuing.items.map((it) => {
                    const a = availability[it.name];
                    const lack = !a || a.matches === 0 || a.quantity < Number(it.quantity);
                    const ret = issuingReturns?.totals.find((t) => t.name === it.name);
                    const hasReturns =
                      ret && (ret.returned_accepted > 0 || ret.returned_pending > 0);
                    return (
                      <div key={it.id}>
                        <div className="flex justify-between gap-2">
                          <span style={{ color: 'var(--text-primary)' }}>{it.name}</span>
                          <span
                            style={{
                              color: lack ? 'var(--error)' : 'var(--text-secondary)',
                              whiteSpace: 'nowrap',
                            }}
                          >
                            нужно {formatQty(Number(it.quantity))} {it.unit}
                            {' · '}
                            {a && a.matches > 0
                              ? `на складе ${formatQty(a.quantity)} ${a.unit ?? ''}`
                              : 'на складе нет'}
                          </span>
                        </div>
                        {hasReturns && (
                          <div className="flex justify-between gap-2 pl-3" style={{ color: 'var(--text-tertiary)' }}>
                            <span>
                              возвращено по проекту:{' '}
                              <span style={{ color: 'var(--success, #16a34a)' }}>
                                +{formatQty(ret!.returned_accepted)} {it.unit} принято
                              </span>
                              {ret!.returned_pending > 0 && (
                                <span style={{ color: '#d97706' }}>
                                  {' '}• {formatQty(ret!.returned_pending)} {it.unit} ожидает приёмки
                                </span>
                              )}
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                  {insufficientItems.length > 0 && (
                    <p className="pt-1" style={{ color: 'var(--error)' }}>
                      Не хватает: {insufficientItems.map((it) => it.name).join(', ')}.
                      Выдача невозможна — заведите позиции на складе или сделайте приход.
                    </p>
                  )}
                </div>
              )}
            </div>
            <div
              className="flex items-center justify-end gap-2 px-4 py-3 border-t"
              style={{ borderColor: 'var(--border-color)' }}
            >
              <button
                type="button"
                onClick={() => setIssuing(null)}
                className="px-3 py-2 rounded-lg text-sm border transition-colors"
                style={{ borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
              >
                Отмена
              </button>
              <button
                type="button"
                onClick={confirmIssuance}
                disabled={insufficientItems.length > 0}
                className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium transition-colors"
                style={{
                  backgroundColor: 'var(--brand-iris)',
                  color: '#fff',
                  opacity: insufficientItems.length > 0 ? 0.5 : 1,
                }}
                title={insufficientItems.length > 0 ? 'Недостаточно остатков на складе' : undefined}
              >
                <CheckCircle2 size={15} /> Выдано монтажникам
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
