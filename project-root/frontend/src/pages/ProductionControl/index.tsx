import { useTabState } from '@/shared/hooks/useTabState';
import { PageTabs } from '@/shared/components/PageTabs';
import React, { useMemo, useState, useRef, useCallback } from 'react';
import { ProductionProject, ProductionStage } from './types/production';
import { useProjects } from './hooks/useProjects';
import { useOperations } from './hooks/useOperations';
import { useWorkloads } from './hooks/useWorkloads';
import { useDocuments } from './hooks/useDocuments';
import { useMtoItems } from './hooks/useMtoItems';
import { ProductionProjectsList } from './components/ProductionProjectsList';
import { OperationBoard } from './components/OperationBoard';
import { WorkloadHeatmap } from './components/WorkloadHeatmap';
import { DocumentTracker } from './components/DocumentTracker';
import { MTOStatus } from './components/MTOStatus';
import { ProjectCard } from './components/ProjectCard';
import { ProductionStrategyTab } from './components/ProductionStrategy';
import { useGlobalSearchStore } from '@/stores/globalSearchStore';

import {
  Target, Wrench, Zap, FileText, ShoppingCart, TrendingUp
} from 'lucide-react';

type TabId = 'pipeline' | 'operations' | 'workload' | 'documents' | 'mto' | 'strategy';

const TAB_COLOR = '#F59E0B';

const PANEL_WIDTH_KEY = 'iris.production.panel-width';
const PANEL_MIN_WIDTH = 320;
const PANEL_MAX_WIDTH = 640;
const PANEL_DEFAULT_WIDTH = 384;

const clampPanelWidth = (width: number) =>
  Math.min(PANEL_MAX_WIDTH, Math.max(PANEL_MIN_WIDTH, Math.round(width)));

const readSavedPanelWidth = () => {
  const saved = Number(localStorage.getItem(PANEL_WIDTH_KEY));
  return Number.isFinite(saved) && saved > 0 ? clampPanelWidth(saved) : PANEL_DEFAULT_WIDTH;
};

const TABS = [
  { key: 'pipeline' as TabId, label: 'Проекты', icon: <Target size={16} />, color: TAB_COLOR },
  { key: 'operations' as TabId, label: 'Операции', icon: <Wrench size={16} />, color: TAB_COLOR },
  { key: 'workload' as TabId, label: 'Загрузка', icon: <Zap size={16} />, color: TAB_COLOR },
  { key: 'documents' as TabId, label: 'Документы', icon: <FileText size={16} />, color: TAB_COLOR },
  { key: 'mto' as TabId, label: 'МТО', icon: <ShoppingCart size={16} />, color: TAB_COLOR },
  { key: 'strategy' as TabId, label: 'Состояние производства', icon: <TrendingUp size={16} />, color: TAB_COLOR },
];

export const ProductionControlPage: React.FC = () => {
  const { projects, loading } = useProjects();
  const { workCenters } = useWorkloads();
  const { documents, addComment } = useDocuments(projects.map(p => p.id));
  const { mtoItems } = useMtoItems();
  const [activeTab, setActiveTab] = useTabState<TabId>('iris_production_tab', 'pipeline');
  const [selectedProject, setSelectedProject] = useState<ProductionProject | null>(null);
  const [panelWidth, setPanelWidth] = useState<number>(readSavedPanelWidth);
  const [isResizing, setIsResizing] = useState(false);
  const panelWidthRef = useRef(panelWidth);
  const contentRef = useRef<HTMLDivElement>(null);
  const searchQuery = useGlobalSearchStore((state) => state.query);

  const applyPanelWidth = useCallback((width: number) => {
    panelWidthRef.current = width;
    setPanelWidth(width);
  }, []);

  const handleResizeStart = useCallback((e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const row = contentRef.current;
    if (!row) return;
    setIsResizing(true);

    const onMove = (ev: PointerEvent) => {
      const rect = row.getBoundingClientRect();
      applyPanelWidth(clampPanelWidth(rect.right - ev.clientX));
    };
    const onUp = () => {
      setIsResizing(false);
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      localStorage.setItem(PANEL_WIDTH_KEY, String(panelWidthRef.current));
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
  }, [applyPanelWidth]);

  const filteredProjects = projects.filter(p =>
    p.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    p.code.toLowerCase().includes(searchQuery.toLowerCase()) ||
    p.customer.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const { operations } = useOperations(filteredProjects);

  /** Синхронизация стадии проекта с текущей операций технологической карты. */
  const deriveStageFromOperation = (operationName?: string): ProductionStage => {
    const map: Record<string, ProductionStage> = {
      'Участие в тендере': 'design',
      'Заключение договора': 'design',
      'Стартовое совещание': 'design',
      'Разработка ТЗ': 'kd_development',
      'Электрические схемы': 'kd_development',
      'Спецификация оборудования': 'kd_development',
      'Согласование BOM со снабжением': 'kd_approval',
      'Закупка материалов и оборудования': 'procurement',
      'Входной контроль ТМЦ': 'material_ready',
      'Склад / выдача на сборку': 'material_ready',
      'Монтаж оборудования в корпус': 'production',
      'Электромонтаж / кабельные работы': 'production',
      'Наладка и испытания': 'testing',
      'Контроль ОТК': 'qc',
      'Упаковка и отгрузка': 'shipment_ready',
    };
    return operationName ? map[operationName] || 'design' : 'shipped';
  };

  const enrichedProjects = useMemo(() => {
    const byProject: Record<string, typeof operations> = {};
    operations.forEach((op) => {
      byProject[op.projectId] = byProject[op.projectId] || [];
      byProject[op.projectId].push(op);
    });

    return filteredProjects.map((p) => {
      const ops = byProject[p.id] || [];
      const completed = ops.filter((o) => o.status === 'completed').length;
      const progressPercent = ops.length ? Math.round((completed / ops.length) * 100) : p.progressPercent;
      const sorted = ops.sort((a, b) => a.sequence - b.sequence);
      const current = sorted.find((o) => o.status !== 'completed');
      const nextIdx = sorted.findIndex((o) => o.status !== 'completed') + 1;
      const next = sorted[nextIdx];

      return {
        ...p,
        stage: deriveStageFromOperation(current?.name),
        progressPercent,
        currentOperation: current?.name,
        currentWorkCenter: current?.workCenterName,
        nextMilestone: next?.name || (current ? 'Завершение' : undefined),
      };
    });
  }, [filteredProjects, operations]);

  const handleSelectProject = (p: ProductionProject) => {
    setSelectedProject(p);
  };

  return (
    <div className="h-[calc(100vh-180px)] min-h-[600px] flex flex-col" style={{ background: 'var(--iris-bg-app)', color: 'var(--text-primary)' }}>
      {/* Шапка */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 sm:px-6 py-3"
        style={{ background: 'var(--iris-bg-surface)', borderBottom: '1px solid var(--iris-border-subtle)' }}
      >
        <div>
          <h1 className="sr-only" style={{ color: 'var(--text-primary)' }}>
            🏭 Производственный контроль
          </h1>
          <p className="text-xs sm:text-base md:text-lg font-medium leading-relaxed mt-1 mt-0.5" style={{ color: 'var(--text-secondary)' }}>
            Технологические карты, загрузка, документы, МТО
          </p>
        </div>
      </div>

      {/* IRIS Recommendations */}
      <div className="px-4 sm:px-6 py-2" style={{ background: 'var(--iris-bg-surface)' }}>
      </div>

      {/* Табы — PageTabs с округлыми вкладками */}
      <div className="px-4 sm:px-6 py-2"
        style={{ background: 'var(--iris-bg-surface)', borderBottom: '1px solid var(--iris-border-subtle)' }}
      >
        <PageTabs tabs={TABS} active={activeTab} onChange={setActiveTab} color={TAB_COLOR} />
      </div>

      {/* Контент */}
      <div ref={contentRef} className="flex-1 overflow-hidden flex">
        {/* Основная зона */}
        <div className="flex-1 overflow-auto min-w-0">
          {activeTab === 'pipeline' && (
            <ProductionProjectsList
              projects={enrichedProjects}
              loading={loading}
              onSelect={handleSelectProject}
            />
          )}
          {activeTab === 'operations' && (
            <OperationBoard
              operations={operations}
              projects={enrichedProjects}
              selectedProject={selectedProject}
            />
          )}
          {activeTab === 'workload' && (
            <WorkloadHeatmap
              workCenters={workCenters}
            />
          )}
          {activeTab === 'documents' && (
            <DocumentTracker
              documents={documents}
              projects={enrichedProjects}
              onAddComment={addComment}
            />
          )}
          {activeTab === 'mto' && (
            <MTOStatus
              mtoItems={mtoItems}
              projects={enrichedProjects}
            />
          )}
          {activeTab === 'strategy' && (
            <ProductionStrategyTab />
          )}
        </div>

        {/* Правая панель — карточка проекта для ответа по телефону */}
        {activeTab !== 'strategy' && (
          <>
            <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Изменить ширину панели проекта"
              onPointerDown={handleResizeStart}
              className="hidden lg:block w-1.5 shrink-0 cursor-col-resize rounded-full transition-colors hover:bg-[var(--iris-accent-amber)]"
              style={{
                backgroundColor: isResizing ? 'var(--iris-accent-amber)' : 'var(--iris-border-subtle)',
                touchAction: 'none',
              }}
              title="Потяните, чтобы изменить ширину панели"
            />
            <div
              className="border-l overflow-y-auto hidden lg:block"
              style={{ width: panelWidth, borderColor: 'var(--iris-border-subtle)', background: 'var(--iris-bg-surface)' }}
            >
              <ProjectCard
                project={selectedProject}
                projects={enrichedProjects}
                operations={operations}
                documents={documents}
                mtoItems={mtoItems}
                onSelectProject={handleSelectProject}
                onOpenMto={() => setActiveTab('mto')}
              />
            </div>
          </>
        )}
      </div>
    </div>
  );
};



export default ProductionControlPage;
