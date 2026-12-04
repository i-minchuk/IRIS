import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { FileText, Package, Warehouse, Undo2 } from 'lucide-react';

import { PageHeader } from '@/shared/components/PageHeader';
import { useCan } from '@/shared/hooks/useCan';
import InvoicesPage from '@/pages/srm/Invoices';
import IssueRequestsPanel from '@/features/srm/components/IssueRequestsPanel';
import WarehousePanel from '@/features/srm/components/WarehousePanel';
import ReturnsPanel from '@/features/srm/components/ReturnsPanel';

type MtoTab = 'invoices' | 'issues' | 'warehouse' | 'returns';

/**
 * Вкладка «МТО» для кладовщика: счета поставщиков и выдача оборудования
 * в отдельном разделе, без портфеля заказов (гарда tenders.read кладовщику закрыта).
 * Суммы счетов режутся на бэкенде (redact_finance) — кладовщику финансы недоступны.
 */
export default function MtoPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const canStore = useCan('srm.receipt.write');
  const [tab, setTab] = useState<MtoTab>('invoices');

  useEffect(() => {
    const t = searchParams.get('tab');
    if (
      t === 'issues' ||
      t === 'invoices' ||
      (t === 'warehouse' && canStore) ||
      (t === 'returns' && canStore)
    ) {
      setTab(t as MtoTab);
    }
  }, [searchParams, canStore]);

  const switchTab = (next: MtoTab) => {
    setTab(next);
    setSearchParams(next === 'invoices' ? {} : { tab: next }, { replace: true });
  };

  const tabs: { key: MtoTab; label: string; icon: typeof FileText }[] = [
    { key: 'invoices', label: 'Счета', icon: FileText },
    { key: 'issues', label: 'Выдача оборудования', icon: Package },
    ...(canStore
      ? [
          { key: 'warehouse' as MtoTab, label: 'Склад', icon: Warehouse },
          { key: 'returns' as MtoTab, label: 'Возвраты', icon: Undo2 },
        ]
      : []),
  ];

  return (
    <div className="w-full pt-2 pb-6 px-4">
      <PageHeader
        title="МТО"
        subtitle="Счета поставщиков, приёмка и выдача оборудования"
      />

      <div
        className="flex items-center gap-1 mb-4 border-b overflow-x-auto"
        style={{ borderColor: 'var(--border-color)' }}
      >
        {tabs.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            type="button"
            onClick={() => switchTab(key)}
            className="flex items-center gap-2 px-3 py-2 text-sm font-medium whitespace-nowrap border-b-2 -mb-px transition-colors"
            style={{
              borderColor: tab === key ? 'var(--brand-iris)' : 'transparent',
              color: tab === key ? 'var(--brand-iris)' : 'var(--text-secondary)',
            }}
          >
            <Icon size={15} /> {label}
          </button>
        ))}
      </div>

      {tab === 'invoices' && <InvoicesPage />}
      {tab === 'issues' && <IssueRequestsPanel />}
      {tab === 'warehouse' && <WarehousePanel />}
      {tab === 'returns' && <ReturnsPanel />}
    </div>
  );
}
