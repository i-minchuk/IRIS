import type { CSSProperties } from 'react';
import { Plus, Trash2 } from 'lucide-react';

export interface InvoiceItemDraft {
  name: string;
  article: string;
  quantity: string;
  unit: string;
  price: string;
}

export function emptyItem(): InvoiceItemDraft {
  return { name: '', article: '', quantity: '1', unit: 'шт', price: '' };
}

interface InvoiceItemsEditorProps {
  items: InvoiceItemDraft[];
  onChange: (items: InvoiceItemDraft[]) => void;
}

const inputStyle: CSSProperties = {
  backgroundColor: 'var(--bg-surface-2, #f8fafc)',
  borderColor: 'var(--border-default, #e2e8f0)',
  color: 'inherit',
};

/** Редактор позиций заказа при регистрации счёта (забивает МТО). */
export default function InvoiceItemsEditor({ items, onChange }: InvoiceItemsEditorProps) {
  const update = (idx: number, patch: Partial<InvoiceItemDraft>) => {
    onChange(items.map((it, i) => (i === idx ? { ...it, ...patch } : it)));
  };
  const remove = (idx: number) => {
    onChange(items.filter((_, i) => i !== idx));
  };
  const add = () => {
    onChange([...items, emptyItem()]);
  };

  const total = items.reduce((sum, it) => {
    const price = parseFloat(it.price);
    const qty = parseFloat(it.quantity) || 0;
    return sum + (isNaN(price) ? 0 : price * qty);
  }, 0);

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <label className="text-sm font-medium" style={{ color: 'inherit' }}>
          Позиции заказа
        </label>
        <button
          type="button"
          onClick={add}
          className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-md cursor-pointer transition-opacity hover:opacity-80"
          style={{ color: 'var(--brand-iris)', backgroundColor: 'var(--bg-surface-2)' }}
        >
          <Plus size={12} /> Добавить позицию
        </button>
      </div>
      <div className="space-y-2">
        {items.map((item, idx) => (
          <div key={idx} className="flex items-center gap-2">
            <span className="text-xs w-5 text-center" style={{ color: 'var(--text-tertiary)' }}>
              {idx + 1}
            </span>
            <input
              value={item.name}
              onChange={(e) => update(idx, { name: e.target.value })}
              placeholder="Наименование (профиль ПН-27, крепёж М8…)"
              className="flex-1 min-w-0 rounded-md border px-2 py-1.5 text-sm outline-none"
              style={inputStyle}
            />
            <input
              value={item.article}
              onChange={(e) => update(idx, { article: e.target.value })}
              placeholder="Артикул"
              className="w-24 rounded-md border px-2 py-1.5 text-sm outline-none hidden sm:block"
              style={inputStyle}
            />
            <input
              value={item.quantity}
              onChange={(e) => update(idx, { quantity: e.target.value })}
              placeholder="Кол-во"
              type="number"
              min="0"
              className="w-20 rounded-md border px-2 py-1.5 text-sm outline-none"
              style={inputStyle}
            />
            <input
              value={item.unit}
              onChange={(e) => update(idx, { unit: e.target.value })}
              placeholder="Ед."
              className="w-16 rounded-md border px-2 py-1.5 text-sm outline-none"
              style={inputStyle}
            />
            <input
              value={item.price}
              onChange={(e) => update(idx, { price: e.target.value })}
              placeholder="Цена"
              type="number"
              min="0"
              className="w-24 rounded-md border px-2 py-1.5 text-sm outline-none"
              style={inputStyle}
            />
            <button
              type="button"
              onClick={() => remove(idx)}
              disabled={items.length === 1}
              className="p-1.5 rounded-md cursor-pointer transition-opacity hover:opacity-80 disabled:opacity-30"
              style={{ color: 'var(--error)' }}
              title="Удалить позицию"
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>
      <div className="text-right text-xs mt-2" style={{ color: 'var(--text-tertiary)' }}>
        Сумма позиций: <span className="font-medium" style={{ color: 'inherit' }}>{total.toLocaleString('ru-RU')}</span>
      </div>
    </div>
  );
}
