import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { FileText, Package, Warehouse, Undo2, PackagePlus } from 'lucide-react';

import { PageHeader } from '@/shared/components/PageHeader';
import { PageTabs } from '@/shared/components/PageTabs';
import { useCan } from '@/shared/hooks/useCan';
import InvoicesPage from '@/pages/srm/Invoices';
import IssueRequestsPanel from '@/features/srm/components/IssueRequestsPanel';
import WarehousePanel from '@/features/srm/components/WarehousePanel';
import ReturnsPanel from '@/features/srm/components/ReturnsPanel';
import ArrivalsPanel from '@/features/srm/components/ArrivalsPanel';

type MtoTab = 'invoices' | 'issues' | 'arrivals' | 'warehouse' | 'returns';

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
      (t === 'arrivals' && canStore) ||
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
          { key: 'arrivals' as MtoTab, label: 'Приход', icon: PackagePlus },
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

      <PageTabs
        className="mb-4"
        tabs={tabs.map(({ key, label, icon: Icon }) => ({
          key,
          label,
          icon: <Icon size={15} />,
        }))}
        active={tab}
        onChange={(next) => switchTab(next as MtoTab)}
        color="#B45309"
      />

      {tab === 'invoices' && <InvoicesPage />}
      {tab === 'issues' && <IssueRequestsPanel accentColor="#B45309" />}
      {tab === 'arrivals' && <ArrivalsPanel />}
      {tab === 'warehouse' && <WarehousePanel />}
      {tab === 'returns' && <ReturnsPanel />}
    </div>
  );
}
