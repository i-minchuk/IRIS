import { useEffect, useMemo, useState } from 'react';
import { toast } from 'sonner';
import { Undo2, Plus, X, PackageOpen, Trash2, CheckCircle2, Search, AlertTriangle, Package } from 'lucide-react';

import { Card, Badge, EmptyState } from '@/components/ui';
import { useCan } from '@/shared/hooks/useCan';
import type { ReturnRequest, ReturnStatus, ReturnKind, MyEquipmentItem } from '@/types/srm';
import {
  getReturnRequests,
  getMyEquipment,
  createReturnRequest,
  acceptReturnRequest,
  cancelReturnRequest,
} from '@/features/srm/api/srmApi';

const STATUS_CONFIG: Record<
  ReturnStatus,
  { label: string; variant: 'info' | 'warning' | 'success' | 'neutral' | 'error' }
> = {
  submitted: { label: 'Ожидает приёмки', variant: 'warning' },
  accepted: { label: 'Принят на склад', variant: 'success' },
  cancelled: { label: 'Отменён', variant: 'error' },
};

const KIND_CONFIG: Record<ReturnKind, { label: string; variant: 'error' | 'info' }> = {
  defect: { label: 'Брак', variant: 'error' },
  excess: { label: 'Излишек', variant: 'info' },
};

interface ItemDraft {
  name: string;
  quantity: string;
  unit: string;
}

function formatDate(value?: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  return isNaN(d.getTime()) ? '—' : d.toLocaleDateString('ru-RU');
}

/**
 * Возвраты оборудования на склад.
 * Монтажник выбирает позиции из принятого в работу оборудования
 * (брак или излишек), описывает причину и передаёт на склад.
 * Кладовщик принимает возврат — остаток возвращается на склад.
 */
export default function ReturnsPanel() {
  const canInstall = useCan('srm.returns.installer');
  const canStore = useCan('srm.receipt.write');
  const [returns, setReturns] = useState<ReturnRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [kind, setKind] = useState<ReturnKind>('defect');
  const [reason, setReason] = useState('');
  const [equipment, setEquipment] = useState<MyEquipmentItem[]>([]);
  const [picked, setPicked] = useState<string>(''); // ключ выбранной позиции "name|unit"
  const [pickedQty, setPickedQty] = useState('1');
  const [items, setItems] = useState<ItemDraft[]>([]);
  const [saving, setSaving] = useState(false);

  const load = async () => {
    try {
      setReturns(await getReturnRequests());
    } catch {
      toast.error('Не удалось загрузить возвраты');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const visibleReturns = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return returns;
    return returns.filter((ret) =>
      [
        ret.number,
        ret.installer_name,
        ret.reason ?? '',
        ret.project_name ?? '',
        ret.items.map((it) => it.name).join(' '),
      ]
        .join(' ')
        .toLowerCase()
        .includes(q),
    );
  }, [returns, search]);

  const openCreate = async () => {
    setKind('defect');
    setReason('');
    setItems([]);
    setPicked('');
    setPickedQty('1');
    setModalOpen(true);
    if (canInstall && equipment.length === 0) {
      try {
        setEquipment(await getMyEquipment());
      } catch {
        toast.error('Не удалось загрузить принятое в работу оборудование');
      }
    }
  };

  const addPicked = () => {
    const found = equipment.find((e) => `${e.name}|${e.unit}` === picked);
    if (!found) {
      toast.error('Выберите позицию из списка');
      return;
    }
    const qty = parseFloat(pickedQty.replace(',', '.'));
    if (!qty || qty <= 0) {
      toast.error('Укажите количество');
      return;
    }
    if (qty > found.quantity) {
      toast.error(`Выдано всего ${found.quantity} ${found.unit} — больше вернуть нельзя`);
      return;
    }
    setItems((prev) => {
      const existing = prev.find((p) => p.name === found.name && p.unit === found.unit);
      if (existing) {
        return prev.map((p) =>
          p.name === found.name && p.unit === found.unit
            ? { ...p, quantity: String((parseFloat(p.quantity.replace(',', '.')) || 0) + qty) }
            : p,
        );
      }
      return [...prev, { name: found.name, quantity: String(qty), unit: found.unit }];
    });
  };

  const save = async () => {
    const cleanItems = items.filter((it) => it.name.trim());
    if (cleanItems.length === 0) {
      toast.error('Добавьте хотя бы одну позицию');
      return;
    }
    setSaving(true);
    try {
      const projectName = picked
        ? equipment.find((e) => `${e.name}|${e.unit}` === picked)?.project_name
        : undefined;
      const created = await createReturnRequest({
        items: cleanItems.map((it) => ({
          name: it.name.trim(),
          quantity: parseFloat(it.quantity.replace(',', '.')) || 0,
          unit: it.unit.trim() || 'шт.',
        })),
        kind,
        reason: reason.trim() || undefined,
        project_name: projectName || undefined,
      });
      toast.success(`Возврат ${created.number} передан на склад — кладовщик получит уведомление`);
      setModalOpen(false);
      await load();
    } catch {
      toast.error('Не удалось передать возврат на склад');
    } finally {
      setSaving(false);
    }
  };

  const doAccept = async (ret: ReturnRequest) => {
    try {
      const updated = await acceptReturnRequest(ret.id);
      toast.success(`Возврат ${ret.number} принят — остаток возвращён на склад`);
      setReturns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    } catch (e) {
      const msg =
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      toast.error(typeof msg === 'string' ? msg : 'Не удалось принять возврат');
    }
  };

  const doCancel = async (ret: ReturnRequest) => {
    try {
      const updated = await cancelReturnRequest(ret.id);
      toast.success(`Возврат ${ret.number} отменён`);
      setReturns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    } catch (e) {
      const msg =
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      toast.error(typeof msg === 'string' ? msg : 'Не удалось отменить возврат');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
          Монтажник возвращает оборудование (брак или излишек) из принятого в работу →
          кладовщик принимает возврат, остаток возвращается на склад.
        </p>
        {canInstall && (
          <button
            type="button"
            onClick={openCreate}
            className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors"
            style={{ backgroundColor: 'var(--brand-iris)', color: '#fff' }}
          >
            <Undo2 size={16} /> Оформить возврат
          </button>
        )}
      </div>

      <div className="relative flex-1 min-w-56 max-w-md">
        <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-tertiary)' }} />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Поиск: номер, оборудование, причина, проект…"
          className="w-full text-sm pl-8 pr-3 py-1.5 rounded-md border outline-none"
          style={{
            backgroundColor: 'var(--bg-surface)',
            borderColor: 'var(--border-color)',
            color: 'var(--text-primary)',
          }}
        />
      </div>

      {loading ? (
        <Card padding="md">
          <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Загрузка…</p>
        </Card>
      ) : visibleReturns.length === 0 ? (
        <Card padding="md">
          <EmptyState
            icon={Undo2}
            title={search ? 'Ничего не найдено' : 'Возвратов пока нет'}
            description={
              search
                ? 'Попробуйте изменить запрос поиска.'
                : canInstall
                  ? 'Оформите возврат, если оборудование оказалось бракованным или осталось неизрасходованным.'
                  : 'Ожидайте возвраты от монтажников.'
            }
          />
        </Card>
      ) : (
        <div className="space-y-3">
          {visibleReturns.map((ret) => {
            const cfg = STATUS_CONFIG[ret.status];
            const kindCfg = KIND_CONFIG[ret.kind] ?? KIND_CONFIG.excess;
            const canAccept = canStore && ret.status === 'submitted';
            const canCancel = canInstall && ret.status === 'submitted';
            return (
              <Card key={ret.id} padding="md">
                <div className="flex items-start justify-between gap-3 flex-wrap">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-sm" style={{ color: 'var(--text-primary)' }}>
                        {ret.number}
                      </span>
                      <Badge variant={cfg.variant}>{cfg.label}</Badge>
                      <Badge variant={kindCfg.variant}>{kindCfg.label}</Badge>
                      <span className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
                        {ret.items.length} поз.
                      </span>
                    </div>
                    <div className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
                      От: {ret.installer_name} • Создан: {formatDate(ret.created_at)}
                      {ret.project_name ? ` • Проект: ${ret.project_name}` : ''}
                      {ret.status === 'accepted' && (
                        <> • Принят: {formatDate(ret.accepted_at)} ({ret.accepted_by_name})</>
                      )}
                    </div>
                    {ret.reason && (
                      <div className="mt-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
                        Причина: {ret.reason}
                      </div>
                    )}
                    <div
                      className="mt-2 rounded-lg border px-3 py-2 text-xs space-y-1"
                      style={{ borderColor: 'var(--border-color)' }}
                    >
                      {ret.items.map((it) => (
                        <div key={it.id} className="flex justify-between gap-2">
                          <span style={{ color: 'var(--text-primary)' }}>{it.name}</span>
                          <span style={{ color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
                            {Number(it.quantity).toLocaleString('ru-RU')} {it.unit}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    {canCancel && (
                      <button
                        type="button"
                        onClick={() => doCancel(ret)}
                        className="flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs border transition-colors"
                        style={{ borderColor: 'var(--error)', color: 'var(--error)' }}
                      >
                        <Trash2 size={13} /> Отменить
                      </button>
                    )}
                    {canAccept && (
                      <button
                        type="button"
                        onClick={() => doAccept(ret)}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors"
                        style={{ backgroundColor: 'var(--brand-iris)', color: '#fff' }}
                      >
                        <PackageOpen size={13} /> Принять на склад
                      </button>
                    )}
                  </div>
                </div>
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
                Возврат оборудования на склад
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
              <div>
                <label className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                  Тип возврата
                </label>
                <div className="flex items-center gap-2 flex-wrap">
                  <button
                    type="button"
                    onClick={() => setKind('defect')}
                    className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium border transition-colors"
                    style={
                      kind === 'defect'
                        ? { borderColor: 'var(--error)', color: 'var(--error)', backgroundColor: 'rgba(239,68,68,0.12)' }
                        : { borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }
                    }
                  >
                    <AlertTriangle size={14} /> Брак
                  </button>
                  <button
                    type="button"
                    onClick={() => setKind('excess')}
                    className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium border transition-colors"
                    style={
                      kind === 'excess'
                        ? { borderColor: '#0E7490', color: '#0E7490', backgroundColor: 'rgba(14,116,144,0.12)' }
                        : { borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }
                    }
                  >
                    <Package size={14} /> Излишек
                  </button>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                  Оборудование, принятое в работу
                </label>
                {equipment.length === 0 ? (
                  <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
                    Выданное оборудование не найдено — добавьте позиции вручную ниже.
                  </p>
                ) : (
                  <div className="flex items-center gap-2 flex-wrap">
                    <select
                      value={picked}
                      onChange={(e) => setPicked(e.target.value)}
                      className="flex-1 min-w-56 text-sm px-3 py-2 rounded-md border"
                      style={{
                        backgroundColor: 'var(--bg-surface)',
                        borderColor: 'var(--border-color)',
                        color: 'var(--text-primary)',
                      }}
                    >
                      <option value="">— выберите позицию —</option>
                      {equipment.map((e) => (
                        <option key={`${e.name}|${e.unit}`} value={`${e.name}|${e.unit}`}>
                          {e.name} — выдано {Number(e.quantity).toLocaleString('ru-RU')} {e.unit}
                          {e.project_name ? ` (${e.project_name})` : ''}
                        </option>
                      ))}
                    </select>
                    <input
                      value={pickedQty}
                      onChange={(e) => setPickedQty(e.target.value)}
                      placeholder="Кол-во"
                      className="w-20 text-sm px-2 py-2 rounded-md border text-right"
                      style={{
                        backgroundColor: 'var(--bg-surface)',
                        borderColor: 'var(--border-color)',
                        color: 'var(--text-primary)',
                      }}
                    />
                    <button
                      type="button"
                      onClick={addPicked}
                      className="flex items-center gap-1 text-xs px-2.5 py-2 rounded-md border transition-colors"
                      style={{ borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
                    >
                      <Plus size={12} /> Добавить
                    </button>
                  </div>
                )}
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                    Позиции возврата
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      setItems((prev) => [...prev, { name: '', quantity: '1', unit: 'шт.' }])
                    }
                    className="flex items-center gap-1 text-xs px-2 py-1 rounded-md border transition-colors"
                    style={{ borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
                  >
                    <Plus size={12} /> Добавить вручную
                  </button>
                </div>
                {items.length === 0 ? (
                  <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
                    Позиции не добавлены — выберите оборудование из списка выше или добавьте вручную.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {items.map((it, idx) => (
                      <div key={idx} className="flex gap-2 items-center">
                        <input
                          value={it.name}
                          onChange={(e) =>
                            setItems((prev) =>
                              prev.map((p, i) => (i === idx ? { ...p, name: e.target.value } : p)),
                            )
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
                            setItems((prev) =>
                              prev.map((p, i) => (i === idx ? { ...p, quantity: e.target.value } : p)),
                            )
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
                            setItems((prev) =>
                              prev.map((p, i) => (i === idx ? { ...p, unit: e.target.value } : p)),
                            )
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
                          style={{ color: 'var(--error)' }}
                        >
                          <X size={16} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                  Причина возврата
                </label>
                <textarea
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  rows={2}
                  className="w-full text-sm px-3 py-2 rounded-md border"
                  style={{
                    backgroundColor: 'var(--bg-surface)',
                    borderColor: 'var(--border-color)',
                    color: 'var(--text-primary)',
                  }}
                  placeholder="Брак (трещина корпуса) / неизрасходованный остаток / пересорт"
                />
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
                className="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium transition-colors"
                style={{ backgroundColor: 'var(--brand-iris)', color: '#fff', opacity: saving ? 0.6 : 1 }}
              >
                <CheckCircle2 size={15} /> {saving ? 'Передача…' : 'Передать на склад'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
