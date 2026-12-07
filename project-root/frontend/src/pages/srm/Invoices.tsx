import { Card } from '@/components/ui';
import { Badge } from '@/components/ui';
import { useSRMStore } from '@/stores/srmStore';
import { useCan } from '@/shared/hooks/useCan';
import SrmFormModal, { type SrmField } from '@/features/srm/components/SrmFormModal';
import InvoiceItemsEditor, { type InvoiceItemDraft, emptyItem } from '@/features/srm/components/InvoiceItemsEditor';
import { createInvoice, updateInvoice, getWonProjects, type InvoiceCreatePayload } from '@/features/srm/api/srmApi';
import type { WonProject } from '@/types/srm';
import type { Invoice, InvoiceStatus } from '@/types/srm';
import { FileText, PencilLine, AlertCircle, Wallet, Banknote, Plus, Send, ChevronDown, ChevronRight } from 'lucide-react';
import { EmptyState } from '@/components/ui';
import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';

const STATUS_CONFIG: Record<InvoiceStatus, { label: string; variant: 'success' | 'warning' | 'error' | 'info' | 'neutral' }> = {
  draft: { label: 'Черновик', variant: 'neutral' },
  on_approval: { label: 'На согласовании', variant: 'info' },
  to_pay: { label: 'В оплате', variant: 'warning' },
  paid: { label: 'Оплачен', variant: 'success' },
  // legacy-статусы (старые данные)
  received: { label: 'Получен', variant: 'neutral' },
  verified: { label: 'Проверен', variant: 'info' },
  approved: { label: 'Утверждён', variant: 'success' },
  overdue: { label: 'Просрочен', variant: 'error' },
  cancelled: { label: 'Отменён', variant: 'error' },
};

/** Цветовая маркировка карточки по статусу счёта. */
const STATUS_BORDER: Record<InvoiceStatus, string> = {
  draft: 'var(--text-tertiary)',
  on_approval: '#0EA5E9',
  to_pay: 'var(--warning)',
  paid: 'var(--success)',
  // legacy
  received: 'var(--text-tertiary)',
  verified: 'var(--brand-iris)',
  approved: 'var(--warning)',
  overdue: 'var(--error)',
  cancelled: '#9CA3AF',
};

/** ISO-дата из API → ДД.ММ.ГГГГ */
function formatDate(iso?: string): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return isNaN(d.getTime()) ? iso : d.toLocaleDateString('ru-RU');
}

/** Маршрут движения счёта: Черновик → На согласовании → В оплате → Оплачен. */
const NEXT_ACTION: Partial<Record<InvoiceStatus, { next: InvoiceStatus; label: string }>> = {
  draft: { next: 'on_approval', label: 'На согласование' },
  on_approval: { next: 'to_pay', label: 'Согласован' },
  to_pay: { next: 'paid', label: 'Оплатить' },
  // legacy-маршрут для старых данных
  received: { next: 'verified', label: 'Проверить' },
  verified: { next: 'approved', label: 'Утвердить' },
  approved: { next: 'paid', label: 'Оплатить' },
};

type SortMode = 'issue_desc' | 'issue_asc' | 'due_asc';

const SORT_OPTIONS: { value: SortMode; label: string }[] = [
  { value: 'issue_desc', label: 'Сначала новые' },
  { value: 'issue_asc', label: 'Сначала старые' },
  { value: 'due_asc', label: 'По сроку оплаты' },
];

export default function InvoicesPage() {
  const invoices = useSRMStore(s => s.invoices);
  const fetchInvoices = useSRMStore(s => s.fetchInvoices);
  const contracts = useSRMStore(s => s.contracts);
  const fetchContracts = useSRMStore(s => s.fetchContracts);
  const orders = useSRMStore(s => s.orders);
  const fetchOrders = useSRMStore(s => s.fetchOrders);
  const purchaseRequests = useSRMStore(s => s.purchaseRequests);
  const fetchPurchaseRequests = useSRMStore(s => s.fetchPurchaseRequests);
  // Write-guard (RBAC этап 3): счета ведёт МТО
  const canWrite = useCan('srm.invoices.write');
  const [isCreateOpen, setCreateOpen] = useState(false);
  const [sortMode, setSortMode] = useState<SortMode>('issue_desc');
  const [searchParams, setSearchParams] = useSearchParams();
  const [prefillRequestId, setPrefillRequestId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [itemDrafts, setItemDrafts] = useState<InvoiceItemDraft[]>([emptyItem()]);
  const [wonProjects, setWonProjects] = useState<WonProject[]>([]);

  // Сброс позиций при открытии формы нового счёта
  useEffect(() => {
    if (isCreateOpen) setItemDrafts([emptyItem()]);
  }, [isCreateOpen]);

  useEffect(() => {
    fetchInvoices();
    fetchContracts();
    fetchOrders();
    fetchPurchaseRequests();
    // Проекты для счёта — из выигранных тендеров
    getWonProjects().then(setWonProjects).catch(() => setWonProjects([]));
  }, [fetchInvoices, fetchContracts, fetchOrders, fetchPurchaseRequests]);

  // Автооткрытие модалки создания счёта при переходе из МТО
  useEffect(() => {
    const requestId = searchParams.get('purchase_request_id');
    if (searchParams.get('create') === '1' && requestId) {
      setPrefillRequestId(requestId);
      setCreateOpen(true);
      // Убираем параметры, чтобы при закрытии/сохранении не открывалось повторно
      const next = new URLSearchParams(searchParams);
      next.delete('create');
      next.delete('purchase_request_id');
      setSearchParams(next, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const invoiceFields: SrmField[] = useMemo(() => [
    { key: 'number', label: 'Номер счёта', required: true, placeholder: 'СЧ-2026-001' },
    {
      key: 'contract_id', label: 'Договор', type: 'select', required: true,
      options: contracts.map(c => ({ value: String(c.id), label: `${c.number} — ${c.title}` })),
    },
    {
      key: 'order_id', label: 'Заказ (необязательно)', type: 'select',
      options: orders.map(o => ({ value: String(o.id), label: o.number })),
    },
    {
      key: 'purchase_request_id', label: 'Заявка на закупку (необязательно)', type: 'select',
      defaultValue: prefillRequestId ?? undefined,
      options: purchaseRequests.map(r => ({ value: String(r.id), label: `${r.number || `#${r.id}`} — ${r.title}` })),
    },
    {
      key: 'project_id', label: 'Проект (выигранный тендер)', type: 'select',
      options: wonProjects.map(p => ({ value: String(p.id), label: p.name })),
    },
    { key: 'amount', label: 'Сумма', type: 'number', placeholder: '0 — заполнится из позиций' },
    {
      key: 'currency', label: 'Валюта', type: 'select', required: true, defaultValue: 'RUB',
      options: [
        { value: 'RUB', label: 'RUB' },
        { value: 'USD', label: 'USD' },
        { value: 'EUR', label: 'EUR' },
        { value: 'CNY', label: 'CNY' },
      ],
    },
    { key: 'issue_date', label: 'Дата выставления', type: 'date' },
    { key: 'due_date', label: 'Оплатить до', type: 'date' },
  ], [contracts, orders, purchaseRequests, prefillRequestId, wonProjects]);

  const handleFieldChange = (key: string, value: string, setValue: (k: string, v: string) => void) => {
    if (key === 'contract_id') {
      const contract = contracts.find(c => c.id === Number(value));
      setValue('supplier_name', contract?.supplier_name ?? '');
    }
    // Выбор заявки подставляет сумму и валюту счёта
    if (key === 'purchase_request_id') {
      const request = purchaseRequests.find(r => r.id === Number(value));
      if (request) {
        setValue('amount', String(request.amount));
        setValue('currency', request.currency);
      }
    }
  };

  // Перевод счёта на следующий шаг маршрута (Получен → Проверен → Утверждён → Оплачен)
  const handleAdvance = async (invoice: Invoice) => {
    const action = NEXT_ACTION[invoice.status];
    if (!action) return;
    try {
      await updateInvoice(invoice.id, {
        status: action.next,
        ...(action.next === 'paid' ? { paid_date: new Date().toISOString() } : {}),
      });
      await fetchInvoices();
      toast.success(`Счёт ${invoice.number}: ${STATUS_CONFIG[action.next].label}`);
    } catch {
      toast.error('Не удалось изменить статус счёта');
    }
  };

  const handleCreate = async (values: Record<string, string>) => {
    const items = itemDrafts
      .map((d, i) => ({
        position: i + 1,
        name: d.name.trim(),
        article: d.article.trim() || null,
        quantity: parseFloat(d.quantity) || 1,
        unit: d.unit.trim() || 'шт',
        price: d.price.trim() ? parseFloat(d.price) : null,
      }))
      .filter((it) => it.name);
    const itemsTotal = items.reduce((s, it) => s + (it.price ?? 0) * it.quantity, 0);
    const project = wonProjects.find((p) => String(p.id) === values.project_id);
    const payload = {
      number: values.number.trim(),
      supplier_name: values.supplier_name ?? '',
      contract_id: Number(values.contract_id),
      status: 'draft',
      amount: parseFloat(values.amount) || itemsTotal || 0,
      currency: values.currency || 'RUB',
      items,
      ...(project ? { project_id: project.id, project_name: project.name } : {}),
      ...(values.order_id ? { order_id: Number(values.order_id) } : {}),
      ...(values.issue_date ? { issue_date: values.issue_date } : {}),
      ...(values.due_date ? { due_date: values.due_date } : {}),
    } as InvoiceCreatePayload;
    await createInvoice(payload);
    await fetchInvoices();
    toast.success('Счёт создан (черновик)');
  };

  // Счётчики по статусам маршрута (legacy-статусы попадают в ближайшие этапы)
  const stats = useMemo(() => {
    const count = (...statuses: InvoiceStatus[]) =>
      invoices.filter((i) => statuses.includes(i.status)).length;
    const overdue = invoices.filter((i) => i.status === 'overdue');
    return {
      draft: count('draft'),
      onApproval: count('on_approval', 'received', 'verified'),
      toPay: count('to_pay', 'approved'),
      paid: count('paid'),
      overdue,
    };
  }, [invoices]);

  // Сортировка списка счетов по датам
  const sortedInvoices = useMemo(() => {
    const ts = (s?: string) => {
      if (!s) return 0;
      const t = new Date(s).getTime();
      return isNaN(t) ? 0 : t;
    };
    const arr = [...invoices];
    if (sortMode === 'issue_desc') arr.sort((a, b) => ts(b.issue_date) - ts(a.issue_date));
    else if (sortMode === 'issue_asc') arr.sort((a, b) => ts(a.issue_date) - ts(b.issue_date));
    else arr.sort((a, b) => ts(a.due_date) - ts(b.due_date));
    return arr;
  }, [invoices, sortMode]);

  return (
    <div className="space-y-6 px-3 md:px-6 py-4 md:pt-2 pb-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="sr-only" style={{ color: 'var(--text-primary)' }}>Счета и платежи</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>Управление счетами к оплате</p>
        </div>
        {canWrite && (
          <button
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-md transition-colors cursor-pointer"
            style={{ background: '#2563EB', color: '#ffffff' }}
            onMouseEnter={(e) => { e.currentTarget.style.background = '#1d4ed8'; }}
            onMouseLeave={(e) => { e.currentTarget.style.background = '#2563EB'; }}
          >
            <Plus size={13} /> Создать счёт
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card padding="sm" className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'color-mix(in srgb, #6B7280 12%, var(--bg-surface))' }}>
            <PencilLine size={18} style={{ color: '#6B7280' }} />
          </div>
          <div>
            <div className="text-lg font-bold" style={{ color: '#6B7280' }}>{stats.draft}</div>
            <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>Черновик</div>
          </div>
        </Card>
        <Card padding="sm" className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'color-mix(in srgb, #0EA5E9 12%, var(--bg-surface))' }}>
            <FileText size={18} style={{ color: '#0EA5E9' }} />
          </div>
          <div>
            <div className="text-lg font-bold" style={{ color: '#0EA5E9' }}>{stats.onApproval}</div>
            <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>На согласовании</div>
          </div>
        </Card>
        <Card padding="sm" className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'color-mix(in srgb, var(--warning) 12%, var(--bg-surface))' }}>
            <Wallet size={18} style={{ color: 'var(--warning)' }} />
          </div>
          <div>
            <div className="text-lg font-bold" style={{ color: 'var(--warning)' }}>{stats.toPay}</div>
            <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>В оплате</div>
          </div>
        </Card>
        <Card padding="sm" className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'color-mix(in srgb, var(--success) 12%, var(--bg-surface))' }}>
            <Banknote size={18} style={{ color: 'var(--success)' }} />
          </div>
          <div>
            <div className="text-lg font-bold" style={{ color: 'var(--success)' }}>{stats.paid}</div>
            <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>Оплачен</div>
          </div>
        </Card>
      </div>

      {stats.overdue.length > 0 && (
        <Card padding="md" style={{ borderColor: 'var(--error)', borderWidth: '1px' }}>
          <h3 className="text-sm font-medium mb-3 flex items-center gap-2" style={{ color: 'var(--error)' }}>
            <AlertCircle size={16} /> Просроченные счета
          </h3>
          <div className="space-y-2">
            {stats.overdue.map(inv => (
              <div key={inv.id} className="flex items-center justify-between p-2 rounded-lg" style={{ backgroundColor: 'color-mix(in srgb, var(--error) 5%, var(--bg-surface))' }}>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{inv.number}</span>
                  <span className="text-base md:text-lg font-medium leading-relaxed mt-1" style={{ color: 'var(--text-secondary)' }}>{inv.supplier_name}</span>
                </div>
                <div className="text-sm font-medium" style={{ color: 'var(--error)' }}>
                  {inv.amount != null ? `${inv.amount.toLocaleString('ru-RU')} ${inv.currency}` : '—'}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <div className="flex items-center justify-end gap-2">
        <label className="text-xs" style={{ color: 'var(--text-tertiary)' }}>Сортировка:</label>
        <select
          value={sortMode}
          onChange={(e) => setSortMode(e.target.value as SortMode)}
          className="text-xs px-2 py-1.5 rounded-md border cursor-pointer"
          style={{
            backgroundColor: 'var(--bg-surface-2)',
            borderColor: 'var(--border-default)',
            color: 'var(--text-secondary)',
          }}
        >
          {SORT_OPTIONS.map(o => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
      </div>

      {sortedInvoices.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="Нет счетов"
          description="Создайте первый счёт, чтобы начать учёт платежей"
        >
          {canWrite && (
            <button
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-md transition-colors cursor-pointer"
              style={{ background: '#2563EB', color: '#ffffff' }}
              onMouseEnter={(e) => { e.currentTarget.style.background = '#1d4ed8'; }}
              onMouseLeave={(e) => { e.currentTarget.style.background = '#2563EB'; }}
            >
              <Plus size={13} /> Создать счёт
            </button>
          )}
        </EmptyState>
      ) : (
        <div className="space-y-3">
          {sortedInvoices.map(invoice => (
          <Card
            key={invoice.id}
            padding="md"
            className="hover:opacity-90 transition-opacity cursor-pointer"
            onClick={() => setExpandedId(expandedId === invoice.id ? null : invoice.id)}
            style={{
              borderLeftWidth: '4px',
              borderLeftColor: STATUS_BORDER[invoice.status],
            }}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                {expandedId === invoice.id
                  ? <ChevronDown size={16} style={{ color: 'var(--text-tertiary)' }} />
                  : <ChevronRight size={16} style={{ color: 'var(--text-tertiary)' }} />}
                <FileText size={16} style={{ color: STATUS_BORDER[invoice.status] }} />
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{invoice.number}</span>
                    <Badge variant={STATUS_CONFIG[invoice.status].variant}>
                      {STATUS_CONFIG[invoice.status].label}
                    </Badge>
                    {NEXT_ACTION[invoice.status] && canWrite && (
                      <button
                        onClick={(e) => { e.stopPropagation(); handleAdvance(invoice); }}
                        className="flex items-center gap-1 text-xs px-2 py-1 rounded-md transition-opacity hover:opacity-80 cursor-pointer"
                        style={{ color: 'var(--brand-iris)', backgroundColor: 'var(--bg-surface-2)' }}
                      >
                        <Send size={11} /> {NEXT_ACTION[invoice.status]!.label}
                      </button>
                    )}
                  </div>
                  <div className="text-base md:text-lg font-medium leading-relaxed mt-1 mt-0.5" style={{ color: 'var(--text-secondary)' }}>
                    {invoice.supplier_name} • Выставлен: {formatDate(invoice.issue_date)} • Оплата до: {formatDate(invoice.due_date)}
                    {invoice.project_name ? ` • Проект: ${invoice.project_name}` : ''}
                  </div>
                </div>
              </div>
              <div className="text-right">
                <div className="text-lg font-bold" style={{ color: 'var(--text-primary)' }}>
                  {invoice.amount != null ? `${invoice.amount.toLocaleString('ru-RU')} ${invoice.currency}` : '—'}
                </div>
                {invoice.paid_date && (
                  <div className="text-xs" style={{ color: 'var(--success)' }}>Оплачен: {formatDate(invoice.paid_date)}</div>
                )}
              </div>
            </div>
            {expandedId === invoice.id && (
              <div className="mt-3 pt-3" style={{ borderTop: '1px solid var(--border-default)' }}>
                <div className="text-xs font-medium mb-2" style={{ color: 'var(--text-tertiary)' }}>
                  Позиции заказа ({invoice.items?.length ?? 0})
                </div>
                {invoice.items && invoice.items.length > 0 ? (
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-left" style={{ color: 'var(--text-tertiary)' }}>
                        <th className="py-1 pr-3 font-medium w-8">№</th>
                        <th className="py-1 pr-3 font-medium">Наименование</th>
                        <th className="py-1 pr-3 font-medium">Артикул</th>
                        <th className="py-1 pr-3 font-medium text-right">Кол-во</th>
                        <th className="py-1 pr-3 font-medium">Ед.</th>
                        <th className="py-1 pr-3 font-medium text-right">Цена</th>
                        <th className="py-1 font-medium text-right">Сумма</th>
                      </tr>
                    </thead>
                    <tbody>
                      {invoice.items.map((item, idx) => (
                        <tr key={item.id ?? idx} style={{ borderTop: '1px solid var(--border-default)' }}>
                          <td className="py-1.5 pr-3" style={{ color: 'var(--text-tertiary)' }}>{idx + 1}</td>
                          <td className="py-1.5 pr-3" style={{ color: 'var(--text-primary)' }}>{item.name}</td>
                          <td className="py-1.5 pr-3" style={{ color: 'var(--text-secondary)' }}>{item.article ?? '—'}</td>
                          <td className="py-1.5 pr-3 text-right" style={{ color: 'var(--text-primary)' }}>{item.quantity}</td>
                          <td className="py-1.5 pr-3" style={{ color: 'var(--text-secondary)' }}>{item.unit}</td>
                          <td className="py-1.5 pr-3 text-right" style={{ color: 'var(--text-primary)' }}>
                            {item.price != null ? item.price.toLocaleString('ru-RU') : '—'}
                          </td>
                          <td className="py-1.5 text-right" style={{ color: 'var(--text-primary)' }}>
                            {item.price != null ? (item.price * item.quantity).toLocaleString('ru-RU') : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
                    Позиции не указаны — счёт заведён без детализации заказа.
                  </p>
                )}
              </div>
            )}
          </Card>
        ))}
      </div>
      )}

      <SrmFormModal
        isOpen={isCreateOpen}
        onClose={() => { setCreateOpen(false); setPrefillRequestId(null); }}
        title="Новый счёт"
        submitLabel="Создать счёт"
        fields={invoiceFields}
        onFieldChange={handleFieldChange}
        onSubmit={handleCreate}
        extraContent={
          <InvoiceItemsEditor items={itemDrafts} onChange={setItemDrafts} />
        }
      />
    </div>
  );
}
