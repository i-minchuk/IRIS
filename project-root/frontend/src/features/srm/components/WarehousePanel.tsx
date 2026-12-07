import { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Warehouse, Plus, PackagePlus, Pencil, History, X, Search } from 'lucide-react';

import { Card, EmptyState, Input } from '@/components/ui';
import type { WarehouseItem, StockMove } from '@/types/srm';
import {
  getWarehouseItems,
  createWarehouseItem,
  updateWarehouseItem,
  warehouseReceipt,
  warehouseAdjust,
  getStockMoves,
} from '@/features/srm/api/srmApi';

const MOVE_LABELS: Record<string, string> = {
  create: 'Заведение',
  receipt: 'Приход',
  issue: 'Выдача',
  adjust: 'Корректировка',
  return: 'Возврат от монтажника',
};

export default function WarehousePanel() {
  const [items, setItems] = useState<WarehouseItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [movesFor, setMovesFor] = useState<WarehouseItem | null>(null);
  const [moves, setMoves] = useState<StockMove[]>([]);
  const [query, setQuery] = useState('');

  // create / edit / receipt / adjust modals
  const [modal, setModal] = useState<
    | { kind: 'create' }
    | { kind: 'edit'; item: WarehouseItem }
    | { kind: 'receipt'; item: WarehouseItem }
    | { kind: 'adjust'; item: WarehouseItem }
    | null
  >(null);
  const [name, setName] = useState('');
  const [article, setArticle] = useState('');
  const [unit, setUnit] = useState('шт.');
  const [qty, setQty] = useState('0');
  const [comment, setComment] = useState('');
  const [saving, setSaving] = useState(false);

  const load = async () => {
    try {
      setItems(await getWarehouseItems());
    } catch {
      toast.error('Не удалось загрузить склад');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openModal = (m: NonNullable<typeof modal>) => {
    setModal(m);
    setComment('');
    if (m.kind === 'create') {
      setName('');
      setArticle('');
      setUnit('шт.');
      setQty('0');
    } else if (m.kind === 'edit') {
      setName(m.item.name);
      setArticle(m.item.article ?? '');
      setUnit(m.item.unit);
      setQty(String(m.item.quantity));
    } else {
      setName(m.item.name);
      setUnit(m.item.unit);
      setQty(m.kind === 'adjust' ? String(m.item.quantity) : '');
    }
  };

  const save = async () => {
    if (!modal || modal.kind === 'edit') {
      if (modal?.kind === 'edit') {
        setSaving(true);
        try {
          await updateWarehouseItem(modal.item.id, {
            name: name.trim(),
            article: article.trim() || null,
            unit: unit.trim() || 'шт.',
          });
          toast.success('Позиция обновлена');
          setModal(null);
          await load();
        } catch (e) {
          toast.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? 'Не удалось обновить');
        } finally {
          setSaving(false);
        }
      }
      return;
    }
    const quantity = parseFloat(qty.replace(',', '.')) || 0;
    setSaving(true);
    try {
      if (modal.kind === 'create') {
        await createWarehouseItem({
          name: name.trim(),
          article: article.trim() || undefined,
          unit: unit.trim() || 'шт.',
          quantity,
        });
        toast.success(`Позиция «${name.trim()}» заведена на складе`);
      } else if (modal.kind === 'receipt') {
        if (quantity <= 0) {
          toast.error('Укажите количество прихода больше нуля');
          setSaving(false);
          return;
        }
        await warehouseReceipt(modal.item.id, { quantity, comment: comment.trim() || undefined });
        toast.success(`Приход: ${modal.item.name} +${quantity}`);
      } else {
        await warehouseAdjust(modal.item.id, { quantity, comment: comment.trim() || undefined });
        toast.success(`Остаток «${modal.item.name}» установлен: ${quantity}`);
      }
      setModal(null);
      await load();
    } catch (e) {
      toast.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? 'Не удалось сохранить');
    } finally {
      setSaving(false);
    }
  };

  const showHistory = async (item: WarehouseItem) => {
    setMovesFor(item);
    setMoves([]);
    try {
      setMoves(await getStockMoves(item.id));
    } catch {
      toast.error('Не удалось загрузить историю движений');
    }
  };

  const totalPositions = items.length;
  const totalUnits = items.reduce((s, i) => s + Number(i.quantity), 0);

  const filtered = query.trim()
    ? items.filter((it) => {
        const q = query.trim().toLowerCase();
        return (
          it.name.toLowerCase().includes(q) ||
          (it.article ?? '').toLowerCase().includes(q)
        );
      })
    : items;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-4 text-sm" style={{ color: 'var(--text-secondary)' }}>
          <span>Позиций: <b>{totalPositions}</b></span>
          <span>Единиц суммарно: <b>{totalUnits.toLocaleString('ru-RU')}</b></span>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <div
            className="flex items-center gap-2 px-3 py-2 rounded-lg border"
            style={{ borderColor: 'var(--border-color)', backgroundColor: 'var(--bg-surface)' }}
          >
            <Search size={15} style={{ color: 'var(--text-tertiary)' }} />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Поиск оборудования…"
              className="bg-transparent text-sm outline-none w-48"
              style={{ color: 'var(--text-primary)' }}
            />
            {query && (
              <button type="button" onClick={() => setQuery('')} style={{ color: 'var(--text-tertiary)' }}>
                <X size={14} />
              </button>
            )}
          </div>
        <button
          type="button"
          onClick={() => openModal({ kind: 'create' })}
          className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors"
          style={{ backgroundColor: 'var(--brand-iris)', color: '#fff' }}
        >
          <Plus size={16} /> Завести позицию
        </button>
        </div>
      </div>

      {query.trim() && filtered.length === 0 && (
        <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
          По запросу «{query.trim()}» ничего не найдено на складе.
        </p>
      )}

      {loading ? (
        <Card padding="md"><p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Загрузка…</p></Card>
      ) : items.length === 0 ? (
        <Card padding="md">
          <EmptyState
            icon={Warehouse}
            title="Склад пуст"
            description="Заведите первую позицию — укажите наименование, единицу и начальный остаток."
          />
        </Card>
      ) : (
        <Card padding="none">
          <table className="w-full text-sm">
            <thead>
              <tr style={{ backgroundColor: 'var(--bg-surface-2)', color: 'var(--text-secondary)' }}>
                <th className="text-left px-3 py-2 font-medium">Наименование</th>
                <th className="text-left px-3 py-2 font-medium w-32">Артикул</th>
                <th className="text-left px-3 py-2 font-medium w-20">Ед.</th>
                <th className="text-left px-3 py-2 font-medium">Проект</th>
                <th className="text-right px-3 py-2 font-medium w-32">Остаток</th>
                <th className="text-right px-3 py-2 font-medium w-44">Действия</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((it) => (
                <tr key={it.id} style={{ borderTop: '1px solid var(--border-color)' }}>
                  <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>{it.name}</td>
                  <td
                    className="px-3 py-2 text-xs"
                    style={{ color: it.article ? 'var(--text-secondary)' : 'var(--text-tertiary)' }}
                  >
                    {it.article ?? '—'}
                  </td>
                  <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{it.unit}</td>
                  <td
                    className="px-3 py-2 text-xs"
                    style={{ color: it.project_name ? 'var(--text-secondary)' : 'var(--text-tertiary)' }}
                  >
                    {it.project_name ?? '—'}
                  </td>
                  <td
                    className="px-3 py-2 text-right font-semibold"
                    style={{ color: Number(it.quantity) <= 0 ? 'var(--error)' : 'var(--text-primary)' }}
                  >
                    {Number(it.quantity).toLocaleString('ru-RU')}
                  </td>
                  <td className="px-3 py-2">
                    <div className="flex items-center justify-end gap-1">
                      <button
                        type="button"
                        title="Приход"
                        onClick={() => openModal({ kind: 'receipt', item: it })}
                        className="p-1.5 rounded-md transition-colors"
                        style={{ color: 'var(--success)' }}
                      >
                        <PackagePlus size={15} />
                      </button>
                      <button
                        type="button"
                        title="Корректировка остатка"
                        onClick={() => openModal({ kind: 'adjust', item: it })}
                        className="p-1.5 rounded-md transition-colors"
                        style={{ color: 'var(--text-secondary)' }}
                      >
                        <Pencil size={15} />
                      </button>
                      <button
                        type="button"
                        title="История движений"
                        onClick={() => showHistory(it)}
                        className="p-1.5 rounded-md transition-colors"
                        style={{ color: 'var(--text-secondary)' }}
                      >
                        <History size={15} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {modal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: 'rgba(0,0,0,0.5)' }}
          onClick={() => setModal(null)}
        >
          <div
            className="w-full max-w-md rounded-xl border shadow-xl"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-color)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-4 py-3 border-b" style={{ borderColor: 'var(--border-color)' }}>
              <h3 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                {modal.kind === 'create' && 'Новая складская позиция'}
                {modal.kind === 'edit' && `Редактирование: ${modal.item.name}`}
                {modal.kind === 'receipt' && `Приход: ${modal.item.name}`}
                {modal.kind === 'adjust' && `Корректировка: ${modal.item.name}`}
              </h3>
              <button type="button" onClick={() => setModal(null)} style={{ color: 'var(--text-secondary)' }}>
                <X size={18} />
              </button>
            </div>
            <div className="px-4 py-4 space-y-3">
              {modal.kind !== 'receipt' && modal.kind !== 'adjust' && (
                <>
                  <Input label="Наименование" value={name} onChange={(e) => setName(e.target.value)} placeholder="Кабель ВВГнг 3x2.5" />
                  <div className="grid grid-cols-2 gap-3">
                    <Input label="Артикул" value={article} onChange={(e) => setArticle(e.target.value)} placeholder="ВВГнг-3х2.5" />
                    <Input label="Единица" value={unit} onChange={(e) => setUnit(e.target.value)} placeholder="шт." />
                  </div>
                </>
              )}
              {modal.kind !== 'edit' && (
                <Input
                  label={modal.kind === 'adjust' ? 'Фактический остаток' : modal.kind === 'receipt' ? 'Количество прихода' : 'Начальный остаток'}
                  value={qty}
                  onChange={(e) => setQty(e.target.value)}
                  placeholder="0"
                />
              )}
              {modal.kind !== 'create' && modal.kind !== 'edit' && (
                <Input label="Комментарий" value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Накладная №… / инвентаризация" />
              )}
              {modal.kind === 'receipt' && (
                <p className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
                  Текущий остаток: {Number(modal.item.quantity).toLocaleString('ru-RU')} {modal.item.unit}
                </p>
              )}
            </div>
            <div className="flex items-center justify-end gap-2 px-4 py-3 border-t" style={{ borderColor: 'var(--border-color)' }}>
              <button
                type="button"
                onClick={() => setModal(null)}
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
                {saving ? 'Сохранение…' : 'Сохранить'}
              </button>
            </div>
          </div>
        </div>
      )}

      {movesFor && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: 'rgba(0,0,0,0.5)' }}
          onClick={() => setMovesFor(null)}
        >
          <div
            className="w-full max-w-lg rounded-xl border shadow-xl max-h-[80vh] overflow-y-auto"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-color)' }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-4 py-3 border-b" style={{ borderColor: 'var(--border-color)' }}>
              <h3 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                История: {movesFor.name}
              </h3>
              <button type="button" onClick={() => setMovesFor(null)} style={{ color: 'var(--text-secondary)' }}>
                <X size={18} />
              </button>
            </div>
            <div className="px-4 py-3">
              {moves.length === 0 ? (
                <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>Движений пока нет.</p>
              ) : (
                <div className="space-y-2">
                  {moves.map((mv) => (
                    <div
                      key={mv.id}
                      className="flex items-center justify-between gap-2 text-sm rounded-lg border px-3 py-2"
                      style={{ borderColor: 'var(--border-color)' }}
                    >
                      <div>
                        <span
                          className="font-medium"
                          style={{ color: mv.change >= 0 ? 'var(--success)' : 'var(--error)' }}
                        >
                          {mv.change >= 0 ? '+' : ''}
                          {Number(mv.change).toLocaleString('ru-RU')}
                        </span>{' '}
                        <span style={{ color: 'var(--text-secondary)' }}>
                          {MOVE_LABELS[mv.reason] ?? mv.reason}
                          {mv.request_number ? ` (${mv.request_number})` : ''}
                          {mv.comment ? ` — ${mv.comment}` : ''}
                        </span>
                      </div>
                      <div className="text-xs text-right" style={{ color: 'var(--text-tertiary)' }}>
                        остаток: {Number(mv.balance_after).toLocaleString('ru-RU')}
                        <br />
                        {mv.created_by} • {new Date(mv.created_at).toLocaleString('ru-RU')}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
