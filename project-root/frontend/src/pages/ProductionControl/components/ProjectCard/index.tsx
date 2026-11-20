import React, { useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTheme } from '@/providers/ThemeProvider';
import { ProductionProject, Operation, ProjectDocument, MTOItem } from '../../types/production';
import { STAGE_CONFIG } from '../../constants/production';
import { Search, X, ChevronDown } from 'lucide-react';

interface Props {
  project: ProductionProject | null;
  projects: ProductionProject[];
  operations: Operation[];
  documents: ProjectDocument[];
  mtoItems: MTOItem[];
  onSelectProject: (p: ProductionProject) => void;
  onOpenMto?: () => void;
}

export const ProjectCard: React.FC<Props> = ({ project, projects, operations, documents, mtoItems, onSelectProject, onOpenMto }) => {
  const { theme } = useTheme();
  const navigate = useNavigate();
  const isDark = theme === 'dark' || theme === 'midnight' || theme === 'contrast';
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const [isChanging, setIsChanging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return projects.slice(0, 8);
    return projects.filter((p) =>
      p.name.toLowerCase().includes(q) ||
      p.code.toLowerCase().includes(q) ||
      p.customer.toLowerCase().includes(q)
    );
  }, [query, projects]);

  const handleSelect = (p: ProductionProject) => {
    onSelectProject(p);
    setQuery('');
    setOpen(false);
    setIsChanging(false);
  };

  if (!project || isChanging) {
    return (
      <div className="flex flex-col h-full p-4" style={{ color: 'var(--text-muted)' }}>
        <div className="text-center mb-4">
          <div className="text-4xl mb-3">📋</div>
          <div className="text-sm font-bold" style={{ color: 'var(--text-primary)' }}>ВЫБЕРИТЕ ПРОЕКТ</div>
          <div className="text-xs mt-1">Или найдите по номеру/заказчику</div>
        </div>

        <div className="relative">
          <div
            className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm"
            style={{ background: 'var(--iris-bg-app)', border: '1px solid var(--iris-border-subtle)' }}
          >
            <Search size={14} />
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={(e) => { setQuery(e.target.value); setOpen(true); }}
              onFocus={() => setOpen(true)}
              placeholder="Поиск по проектам..."
              className="flex-1 bg-transparent outline-none"
              style={{ color: 'var(--text-primary)' }}
            />
            {query && (
              <button onClick={() => { setQuery(''); inputRef.current?.focus(); }}>
                <X size={14} />
              </button>
            )}
            <ChevronDown size={14} className={`transition-transform ${open ? 'rotate-180' : ''}`} />
          </div>

          {open && (
            <div
              className="absolute z-10 left-0 right-0 mt-1 max-h-64 overflow-auto rounded-lg shadow-lg"
              style={{ background: 'var(--iris-bg-surface)', border: '1px solid var(--iris-border-subtle)' }}
            >
              {filtered.length === 0 ? (
                <div className="px-3 py-3 text-xs text-center" style={{ color: 'var(--text-muted)' }}>Ничего не найдено</div>
              ) : (
                filtered.map((p) => (
                  <button
                    key={p.id}
                    onClick={() => handleSelect(p)}
                    className="w-full text-left px-3 py-2 text-sm hover:bg-[var(--iris-bg-app)] transition-colors"
                    style={{ color: 'var(--text-primary)', borderBottom: '1px solid var(--iris-border-subtle)' }}
                  >
                    <div className="font-medium">{p.name}</div>
                    <div className="text-xs" style={{ color: 'var(--text-muted)' }}>{p.code} · {p.customer}</div>
                  </button>
                ))
              )}
            </div>
          )}
        </div>
      </div>
    );
  }

  const stage = STAGE_CONFIG[project.stage];
  const projectOps = operations.filter(o => o.projectId === project.id);
  const projectDocs = documents.filter(d => d.projectId === project.id);
  const projectMTO = mtoItems.filter(m => m.projectId === project.id);

  const completedOps = projectOps.filter(o => o.status === 'completed').length;
  const overdueDocs = projectDocs.filter(d => d.status === 'overdue');
  const readyMTO = projectMTO.filter(m => m.status === 'in_stock').length;

  return (
    <div className="p-4 space-y-4">
      {/* Заголовок */}
      <div className="pb-3" style={{ borderBottom: '1px solid var(--iris-border-subtle)' }}>
        <div className="flex items-center gap-2 mb-1">
          <span className="text-lg">{stage.icon}</span>
          <span className="text-sm font-bold" style={{ color: 'var(--text-primary)' }}>{project.name}</span>
        </div>
        <div className="text-base md:text-lg font-medium leading-relaxed mt-1" style={{ color: 'var(--text-secondary)' }}>{project.code} | 👤 {project.customer}</div>
        <div className="flex items-center gap-2 mt-2">
          <div
            className="px-3 py-1 rounded text-xs font-bold inline-block"
            style={{ backgroundColor: isDark ? stage.bg : stage.bgLight, color: stage.color }}
          >
            {project.currentOperation || stage.label}
          </div>
          <button
            onClick={() => setIsChanging(true)}
            className="text-xs px-2 py-1 rounded transition-colors"
            style={{ background: 'var(--iris-bg-app)', color: 'var(--text-secondary)', border: '1px solid var(--iris-border-subtle)' }}
          >
            Сменить проект
          </button>
        </div>
      </div>

      {/* Быстрый статус для телефона */}
      <div className="rounded-lg p-3" style={{ backgroundColor: 'var(--iris-bg-app)', border: '1px solid var(--iris-border-subtle)' }}>
        <h3 className="text-base md:text-lg font-medium leading-relaxed mt-1 font-bold mb-2" style={{ color: 'var(--text-secondary)' }}>📞 ДЛЯ ОТВЕТА ЗАКАЗЧИКУ</h3>
        <div className="space-y-2 text-sm">
          <div style={{ color: 'var(--text-primary)' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Стадия:</span> {project.currentOperation || stage.label}
          </div>
          <div style={{ color: 'var(--text-primary)' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Готовность:</span> {project.progressPercent}%
          </div>
          <div style={{ color: 'var(--text-primary)' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Сейчас:</span> {project.currentOperation || '—'}
          </div>
          <div style={{ color: 'var(--text-primary)' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Участок:</span> {project.currentWorkCenter || '—'}
          </div>
          <div style={{ color: 'var(--text-primary)' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Следующий этап:</span> {project.nextMilestone || '—'}
          </div>
          <div style={{ color: 'var(--text-primary)' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Дата:</span> {project.nextMilestoneDate ? new Date(project.nextMilestoneDate).toLocaleDateString('ru-RU') : '—'}
          </div>
        </div>
      </div>

      {/* Прогресс */}
      <div>
        <div className="flex justify-between text-base md:text-lg font-medium leading-relaxed mt-1 mb-1" style={{ color: 'var(--text-secondary)' }}>
          <span>Прогресс проекта</span>
          <span>{project.progressPercent}%</span>
        </div>
        <div className="w-full h-3 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--iris-border-subtle)' }}>
          <div
            className="h-full rounded-full"
            style={{
              width: `${project.progressPercent}%`,
              backgroundColor: project.progressPercent > 80 ? 'var(--iris-accent-green)' :
                              project.progressPercent > 50 ? 'var(--iris-accent-amber)' : 'var(--iris-accent-coral)'
            }}
          />
        </div>
        <div className="flex justify-between text-base md:text-lg font-medium leading-relaxed mt-1 mt-1" style={{ color: 'var(--text-secondary)' }}>
          <span>Крит. путь: {project.criticalPathDays} дн.</span>
          <span>Дедлайн: {new Date(project.plannedFinish).toLocaleDateString('ru-RU')}</span>
        </div>
      </div>

      {/* Операции */}
      <div className="rounded-lg p-3" style={{ backgroundColor: 'var(--iris-bg-app)', border: '1px solid var(--iris-border-subtle)' }}>
        <h3 className="text-base md:text-lg font-medium leading-relaxed mt-1 font-bold mb-2" style={{ color: 'var(--text-secondary)' }}>
          🔧 ОПЕРАЦИИ ({completedOps}/{projectOps.length})
        </h3>
        <div className="space-y-1">
          {projectOps.slice(0, 5).map(op => (
            <div key={op.id} className="flex items-center gap-2 text-xs">
              <div className="w-2 h-2 rounded-full" style={{
                backgroundColor:
                  op.status === 'completed' ? 'var(--iris-accent-green)' :
                  op.status === 'in_progress' ? 'var(--iris-accent-cyan)' :
                  op.status === 'overdue' ? 'var(--iris-accent-coral)' :
                  'var(--text-muted)'
              }} />
              <span style={{ color: 'var(--text-primary)' }}>{op.code}</span>
              <span style={{ color: 'var(--text-secondary)' }}>{op.name}</span>
              <span className="ml-auto" style={{ color: 'var(--text-muted)' }}>{op.workCenterName}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Документы */}
      <div className="rounded-lg p-3" style={{ backgroundColor: 'var(--iris-bg-app)', border: '1px solid var(--iris-border-subtle)' }}>
        <h3 className="text-base md:text-lg font-medium leading-relaxed mt-1 font-bold mb-2" style={{ color: 'var(--text-secondary)' }}>
          📄 ДОКУМЕНТЫ {overdueDocs.length > 0 && <span style={{ color: 'var(--iris-accent-coral)' }}>({overdueDocs.length} просрочено)</span>}
        </h3>
        <div className="space-y-1">
          {projectDocs.map(doc => (
            <div key={doc.id} className="flex items-center gap-2 text-xs">
              <div className="w-2 h-2 rounded-full" style={{
                backgroundColor:
                  doc.status === 'approved' ? 'var(--iris-accent-green)' :
                  doc.status === 'overdue' ? 'var(--iris-accent-coral)' :
                  'var(--iris-accent-amber)'
              }} />
              <span style={{ color: doc.status === 'overdue' ? 'var(--iris-accent-coral)' : 'var(--text-primary)' }}>
                {doc.number}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* МТО */}
      {projectMTO.length > 0 && (
        <div className="rounded-lg p-3" style={{ backgroundColor: 'var(--iris-bg-app)', border: '1px solid var(--iris-border-subtle)' }}>
          <button
            onClick={onOpenMto}
            className="w-full text-left text-base md:text-lg font-medium leading-relaxed mt-1 font-bold mb-2 hover:underline"
            style={{ color: 'var(--text-secondary)' }}
          >
            🛒 МТО ({readyMTO}/{projectMTO.length} на складе) →
          </button>
          <div className="space-y-1">
            {projectMTO.map(m => (
              <button
                key={m.id}
                onClick={onOpenMto}
                className="w-full flex items-center gap-2 text-xs text-left hover:opacity-80 transition-opacity"
              >
                <div className="w-2 h-2 rounded-full" style={{
                  backgroundColor:
                    m.status === 'in_stock' ? 'var(--iris-accent-green)' :
                    m.status === 'delivered' ? 'var(--iris-accent-cyan)' :
                    'var(--iris-accent-amber)'
                }} />
                <span style={{ color: 'var(--text-primary)' }}>{m.itemName}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Быстрые действия */}
      <div className="space-y-2">
        <button
          onClick={() => navigate('/portfolio?tab=srm&srm_tab=suppliers')}
          className="w-full py-2 rounded-lg text-sm font-bold transition-opacity hover:opacity-90"
          style={{ backgroundColor: 'var(--iris-accent-cyan)', color: '#ffffff' }}
        >
          📞 Сформировать ответ заказчику
        </button>
        <button
          onClick={() => navigate('/reports')}
          className="w-full py-2 rounded-lg text-sm font-bold transition-opacity hover:opacity-90"
          style={{ backgroundColor: 'var(--iris-bg-subtle)', color: 'var(--text-primary)' }}
        >
          📊 Отчёт о прогрессе
        </button>
      </div>
    </div>
  );
};
