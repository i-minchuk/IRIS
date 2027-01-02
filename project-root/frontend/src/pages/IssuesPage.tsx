import { PageHeader } from '@/shared/components/PageHeader';
import IssueRequestsPanel from '@/features/srm/components/IssueRequestsPanel';

/**
 * Страница «Заявки на выдачу оборудования» для ПТО:
 * создание заявок, редактирование, отмена. Комплектацию и списание
 * выполняет кладовщик во вкладке «МТО → Выдача оборудования».
 */
export default function IssuesPage() {
  return (
    <div className="w-full pt-2 pb-6 px-4">
      <PageHeader
        title="Заявки на выдачу оборудования"
        subtitle="Подайте заявку — кладовщик скомплектует выдачу монтажникам"
      />
      <IssueRequestsPanel accentColor="#0E7490" />
    </div>
  );
}
