import { PageHeader } from '@/shared/components/PageHeader';
import InvoicesPage from '@/pages/srm/Invoices';

/**
 * Вкладка «МТО» для кладовщика: счета поставщиков в отдельном разделе,
 * без портфеля заказов (гарда tenders.read кладовщику закрыта).
 * Суммы режутся на бэкенде (redact_finance) — кладовщику финансы недоступны.
 */
export default function MtoPage() {
  return (
    <div className="w-full pt-2 pb-6 px-4">
      <PageHeader
        title="МТО"
        subtitle="Счета поставщиков: приёмка и контроль поступлений"
      />
      <InvoicesPage />
    </div>
  );
}
