import { useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';
import { PackagePlus, CheckCircle2, Search, Truck } from 'lucide-react';

import { Card, Badge, EmptyState } from '@/components/ui';
import { useCan } from '@/shared/hooks/useCan';
import { getArrivals, receiveArrival } from '@/features/srm/api/srmApi';
import type { StockArrival } from '@/types/srm';

type ArrivalFilter = 'expected' | 'received' | 'all';

const FILTERS: { key: ArrivalFilter; label: string }[] = [
  { key: 'expected', label: 'Ожидается' },
  { key: 'received', label: 'Принято' },
  { key: 'all', label: 'Все' },
];

function formatDate(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  return isNaN(d.getTime()) ? '—' : d.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/**
 * Приход по оплаченным счетам: кладовщик видит, что должно приехать,
 * и кнопкой «Приход» принимает позицию на склад (с привязкой к проекту).
 */
export default function ArrivalsPanel() {
  const canStore = useCan('srm.receipt.write');
  const [arrivals, setArrivals] = useState<StockArrival[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<ArrivalFilter>('expected');
  const [search, setSearch] = useState('');
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = async () => {
    try {
      setArrivals(await getArrivals());
    } catch {
      toast.error('Не удалось загрузить приход');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const counts = useMemo(() => ({
    expected: arrivals.filter((a) => a.status === 'expected').length,
    received: arrivals.filter((a) => a.status === 'received').length,
  }), [arrivals]);

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return arrivals
      .filter((a) => (filter === 'all' ? true : a.status === filter))
      .filter((a) => {
        if (!q) return true;
        return [a.item_name, a.article ?? '', a.invoice_number, a.project_name ?? '']
          .join(' ')
          .toLowerCase()
          .includes(q);
      });
  }, [arrivals, filter, search]);

  const handleReceive = async (arrival: StockArrival) => {
    setBusyId(arrival.id);
    try {
      await receiveArrival(arrival.id);
      toast.success(
        `${arrival.item_name} принято на склад${arrival.project_name ? ` (проект: ${arrival.project_name})` : ''}`,
      );
      await load();
    } catch {
      toast.error('Не удалось принять позицию');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
        Оплаченный счёт автоматически попадает в приход — здесь видно, что должно
        приехать от поставщика. После привоза нажмите «Приход»: позиция уйдёт на
        склад и сохранит привязку к проекту.
      </p>

      <div className="flex items-center gap-2 flex-wrap">
        <div className="relative flex-1 min-w-56 max-w-md">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-tertiary)' }} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Поиск: наименование, счёт, проект…"
            className="w-full text-sm pl-8 pr-3 py-1.5 rounded-md border outline-none"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-color)',
              color: 'var(--text-primary)',
            }}
          />
        </div>
        <div className="flex items-center gap-1 flex-wrap">
          {FILTERS.map((f) => {
            const active = filter === f.key;
            const count = f.key === 'all' ? arrivals.length : counts[f.key];
            return (
              <button
                key={f.key}
                type="button"
                onClick={() => setFilter(f.key)}
                className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium transition-all"
                style={{
                  color: active ? '#0EA5E9' : 'var(--text-secondary)',
                  backgroundColor: active ? 'rgba(14, 165, 233, 0.15)' : 'var(--bg-surface-2)',
                  border: active ? '2px solid #0EA5E9' : '2px solid transparent',
                }}
              >
                {f.label}
                <span style={{ color: 'var(--text-tertiary)' }}>{count}</span>
              </button>
            );
          })}
        </div>
      </div>

      {loading ? (
        <Card padding="md"><p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Загрузка…</p></Card>
      ) : visible.length === 0 ? (
        <Card padding="md">
          <EmptyState
            icon={PackagePlus}
            title={filter === 'expected' ? 'Приход не ожидается' : 'Записей нет'}
            description={
              filter === 'expected'
                ? 'Когда счёт перейдёт в статус «Оплачен», его позиции появятся здесь автоматически.'
                : 'Принятые позиции будут показаны здесь.'
            }
          />
        </Card>
      ) : (
        <div className="space-y-3">
          {visible.map((a) => (
            <Card key={a.id} padding="md" style={{ borderLeftWidth: '4px', borderLeftColor: a.status === 'expected' ? '#0EA5E9' : 'var(--success)' }}>
              <div className="flex items-start justify-between gap-3 flex-wrap">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-sm" style={{ color: 'var(--text-primary)' }}>
                      {a.item_name}
                    </span>
                    <Badge variant={a.status === 'expected' ? 'info' : 'success'}>
                      {a.status === 'expected' ? 'Ожидается' : 'Принято'}
                    </Badge>
                    {a.article && (
                      <span className="text-xs px-1.5 py-0.5 rounded" style={{ backgroundColor: 'var(--bg-surface-2)', color: 'var(--text-tertiary)' }}>
                        {a.article}
                      </span>
                    )}
                  </div>
                  <div className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
                    {Number(a.quantity).toLocaleString('ru-RU')} {a.unit} • счёт {a.invoice_number}
                    {a.project_name ? ` • проект: ${a.project_name}` : ''}
                  </div>
                  <div className="mt-0.5 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                    {a.status === 'expected'
                      ? `Добавлено: ${formatDate(a.created_at)}`
                      : `Принято: ${formatDate(a.received_at)}`}
                  </div>
                </div>
                {a.status === 'expected' && canStore && (
                  <button
                    type="button"
                    onClick={() => handleReceive(a)}
                    disabled={busyId === a.id}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-opacity hover:opacity-85 cursor-pointer"
                    style={{ backgroundColor: 'var(--success, #16a34a)', color: '#fff', opacity: busyId === a.id ? 0.6 : 1 }}
                  >
                    <CheckCircle2 size={13} /> {busyId === a.id ? 'Приёмка…' : 'Приход'}
                  </button>
                )}
                {a.status === 'received' && (
                  <span className="flex items-center gap-1 text-xs" style={{ color: 'var(--success)' }}>
                    <Truck size={13} /> на складе
                  </span>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
