import { PageHeader } from '@/shared/components/PageHeader';
import IssueRequestsPanel from '@/features/srm/components/IssueRequestsPanel';
import ReturnsPanel from '@/features/srm/components/ReturnsPanel';

/**
 * Страница «Мне выдано» для монтажника: заявки на выдачу оборудования,
 * где он назначен исполнителем. Бэкенд отдаёт только его заявки.
 */
export default function InstallerIssuesPage() {
  return (
    <div className="w-full pt-2 pb-6 px-4">
      <PageHeader
        title="Мне выдано"
        subtitle="Оборудование, выданное по заявкам ПТО: позиции, статусы и даты"
      />
      <IssueRequestsPanel accentColor="#0E7490" />
      <div className="mt-8">
        <PageHeader
          title="Возвраты на склад"
          subtitle="Возврат оборудования при браке, пересорте или неизрасходованном остатке"
        />
        <ReturnsPanel />
      </div>
    </div>
  );
}
