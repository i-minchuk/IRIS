import { useNavigate, useSearchParams } from 'react-router-dom';
import { useEffect } from 'react';
import {
  ArrowLeft, Gavel, ShoppingCart, FolderKanban, FileSignature, Archive,
} from 'lucide-react';
import { useTabState } from '@/shared/hooks/useTabState';
import { PageHeader } from '@/shared/components/PageHeader';
import { PageTabs } from '@/shared/components/PageTabs';
import { useAuth } from '@/context/useAuth';

/* ─── Lazy tab contents ─── */
import TendersPage from '@/pages/TendersPage';
import SuppliersPage from '@/pages/srm/Suppliers';
import PurchaseRequestsPage from '@/pages/srm/PurchaseRequests';
import ContractsPage from '@/pages/srm/Contracts';
import OrdersPage from '@/pages/srm/Orders';
import InvoicesPage from '@/pages/srm/Invoices';
import ProcessFlowPage from '@/pages/srm/ProcessFlow';
import TenderDetailPage from '@/features/tenders/pages/TenderDetailPage';
import { ProjectsView, SolutionsView, TemplatesView } from '@/pages/ProjectsPage';
import ProjectsArchiveView from '@/pages/PortfolioPage/ProjectsArchiveView';

/* ─── Tender Sub-tabs ─── */
const TENDER_TABS = [
  { id: 'customers' as const, label: 'Заказчики' },
  { id: 'tenders' as const, label: 'Тендеры' },
  { id: 'solutions' as const, label: 'Типовые решения' },
  { id: 'templates' as const, label: 'Шаблоны' },
];

/* ─── SRM Sub-tabs ─── */
const SRM_TABS = [
  { id: 'suppliers' as const, label: 'Поставщики' },
  { id: 'invoices' as const, label: 'Счета' },
  { id: 'purchase-requests' as const, label: 'Заявки на закупку' },
  { id: 'orders' as const, label: 'Заказы' },
  { id: 'process' as const, label: 'Процесс МТО' },
];

/* ─── Main tabs ─── */
// Same violet accent as the "Портфель заказов" nav item in Layout.tsx
const PORTFOLIO_ACCENT = '#7C3AED';

const MAIN_TABS = [
  { key: 'tenders' as const, label: 'Тендеры', shortLabel: 'Тендеры', icon: <Gavel size={16} /> },
  { key: 'contracts' as const, label: 'Договоры', shortLabel: 'Договоры', icon: <FileSignature size={16} /> },
  { key: 'projects' as const, label: 'Проекты', shortLabel: 'Проекты', icon: <FolderKanban size={16} /> },
  { key: 'srm' as const, label: 'Закупка/МТО', shortLabel: 'Закупка', icon: <ShoppingCart size={16} /> },
  { key: 'archive' as const, label: 'Архив', shortLabel: 'Архив', icon: <Archive size={16} /> },
];

type MainTab = 'tenders' | 'contracts' | 'projects' | 'srm' | 'archive';
type TenderTab = 'tenders' | 'customers' | 'solutions' | 'templates';
type SRMTab = 'suppliers' | 'purchase-requests' | 'orders' | 'invoices' | 'process';

/** Право, требуемое для каждой главной вкладки (RBAC, этап 4 P1). */
const TAB_PERMISSION: Record<MainTab, string> = {
  tenders: 'tenders.read',
  contracts: 'srm.read',
  projects: 'projects.read',
  srm: 'srm.read',
  archive: 'archive.read',
};

const TENDER_TAB_ITEMS = TENDER_TABS.map((t) => ({ key: t.id, label: t.label }));
const SRM_TAB_ITEMS = SRM_TABS.map((t) => ({ key: t.id, label: t.label }));

export default function PortfolioPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useTabState<MainTab>('iris_portfolio_tab', 'tenders');
  const [tenderTab, setTenderTab] = useTabState<TenderTab>('iris_portfolio_tender_tab', 'tenders');
  const [srmTab, setSrmTab] = useTabState<SRMTab>('iris_portfolio_srm_tab', 'suppliers');
  // Защита от устаревших значений в localStorage (solutions/templates как главные вкладки, srm_tab='contracts')
  const activeTenderTab: TenderTab = TENDER_TABS.some(t => t.id === tenderTab) ? tenderTab : 'tenders';
  const activeSrmTab: SRMTab = SRM_TABS.some(t => t.id === srmTab) ? srmTab : 'suppliers';

  // ── RBAC: видимость главных вкладок по правам (этап 4 P1) ──
  const canTab = (perm: string): boolean => {
    if (!user) return false;
    if (user.role === 'admin') return true;
    const perms = user.permissions;
    if (!perms) return true; // права ещё не загружены — фолбэк allow, бэкенд отсечёт
    return perms.includes('*') || perms.includes(perm);
  };
  const visibleTabs = MAIN_TABS.filter(t => canTab(TAB_PERMISSION[t.key]));
  // Текущая вкладка: только из видимых; иначе — первая доступная
  const currentTab: MainTab = visibleTabs.some(t => t.key === activeTab)
    ? activeTab
    : (visibleTabs[0]?.key ?? 'tenders');

  // Sync with URL query params
  const tabParam = searchParams.get('tab');
  const tenderTabParam = searchParams.get('tender_tab') as TenderTab | null;
  const srmTabParam = searchParams.get('srm_tab') as SRMTab | null;

  useEffect(() => {
    // legacy: ?tab=solutions / ?tab=templates переехали в подвкладки «Тендеров»
    if (tabParam === 'solutions' || tabParam === 'templates') {
      setActiveTab('tenders');
      setTenderTab(tabParam);
    } else if (tabParam && MAIN_TABS.some(t => t.key === tabParam)) {
      setActiveTab(tabParam as MainTab);
    }
    if (tenderTabParam && TENDER_TABS.some(t => t.id === tenderTabParam)) {
      setTenderTab(tenderTabParam);
    }
    if (srmTabParam && SRM_TABS.some(t => t.id === srmTabParam)) {
      setSrmTab(srmTabParam);
    }
  }, [tabParam, tenderTabParam, srmTabParam]);

  // Check if tender detail view is requested via query param
  const tenderId = searchParams.get('tender');

  const handleTabChange = (tab: MainTab) => {
    setActiveTab(tab);
    // Clear tender detail when switching tabs
    if (tenderId) {
      setSearchParams({});
    }
  };

  // If tender detail is requested, show it
  if (tenderId) {
    return <TenderDetailPage />;
  }

  return (
    <div className="w-full pt-2 pb-6 px-4">
      <PageHeader
        title="Портфель заказов"
        subtitle="Тендеры, закупки, проекты и документация"
        actions={
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="p-2 rounded-lg transition-colors"
            style={{ color: 'var(--text-secondary)' }}
            onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--iris-bg-hover)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
          >
            <ArrowLeft size={18} />
          </button>
        }
      />

      {/* IRIS Recommendations */}
      <div className="mb-6">
      </div>

      {/* Main tabs */}
      <div className="mb-6">
        <PageTabs
          tabs={visibleTabs}
          active={currentTab}
          onChange={handleTabChange}
          color={PORTFOLIO_ACCENT}
        />
      </div>

      {/* Content */}
      {currentTab === 'tenders' && (
        <div className="space-y-4">
          <PageTabs tabs={TENDER_TAB_ITEMS} active={activeTenderTab} onChange={setTenderTab} size="sm" color={PORTFOLIO_ACCENT} />
          {activeTenderTab === 'tenders' && <TendersPage />}
          {activeTenderTab === 'customers' && <SuppliersPage variant="customer" />}
          {activeTenderTab === 'solutions' && <SolutionsView />}
          {activeTenderTab === 'templates' && <TemplatesView />}
        </div>
      )}
      {currentTab === 'contracts' && <ContractsPage />}
      {currentTab === 'projects' && <ProjectsView />}
      {currentTab === 'archive' && <ProjectsArchiveView />}

      {currentTab === 'srm' && (
        <div className="space-y-4">
          <PageTabs tabs={SRM_TAB_ITEMS} active={activeSrmTab} onChange={setSrmTab} size="sm" color={PORTFOLIO_ACCENT} />
          {activeSrmTab === 'suppliers' && <SuppliersPage />}
          {activeSrmTab === 'purchase-requests' && <PurchaseRequestsPage />}
          {activeSrmTab === 'orders' && <OrdersPage />}
          {activeSrmTab === 'invoices' && <InvoicesPage />}
          {activeSrmTab === 'process' && <ProcessFlowPage />}
        </div>
      )}
    </div>
  );
}
