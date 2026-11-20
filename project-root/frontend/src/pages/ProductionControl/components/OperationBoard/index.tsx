import React, { useMemo } from 'react';
import { Operation, ProductionProject } from '../../types/production';
import { OPERATION_STATUS_COLORS } from '../../constants/production';

interface Props {
  operations: Operation[];
  projects: ProductionProject[];
  selectedProject?: ProductionProject | null;
}

export const OperationBoard: React.FC<Props> = ({ operations, projects, selectedProject }) => {
  const visibleProjects = selectedProject ? [selectedProject] : projects;

  const byProject = useMemo(() => {
    const grouped: Record<string, Operation[]> = {};
    operations.forEach(op => {
      if (!grouped[op.projectId]) grouped[op.projectId] = [];
      grouped[op.projectId].push(op);
    });
    return grouped;
  }, [operations]);

  return (
    <div className="p-6">
      <h2 className="text-lg font-bold mb-4" style={{ color: 'var(--text-primary)' }}>🔧 ТЕХНОЛОГИЧЕСКИЕ КАРТЫ</h2>

      <div className="space-y-4">
        {visibleProjects.map(project => {
          const ops = byProject[project.id] || [];

          return (
            <div key={project.id} className="rounded-lg p-4" style={{ backgroundColor: 'var(--iris-bg-surface)', border: '1px solid var(--iris-border-subtle)' }}>
              <div className="flex items-center justify-between mb-3">
                <div>
                  <span className="text-sm font-bold" style={{ color: 'var(--text-primary)' }}>{project.name}</span>
                  <span className="text-base md:text-lg font-medium leading-relaxed mt-1 ml-2" style={{ color: 'var(--text-secondary)' }}>({project.code})</span>
                </div>
                <span className="px-2 py-1 rounded text-xs" style={{ backgroundColor: 'var(--iris-bg-subtle)', color: 'var(--text-primary)' }}>
                  {ops.filter(o => o.status === 'completed').length}/{ops.length} операций
                </span>
              </div>

              {/* Цепочка операций */}
              {ops.length === 0 ? (
                <div className="text-base md:text-lg font-medium leading-relaxed mt-1 py-2" style={{ color: 'var(--text-muted)' }}>
                  Операции не заданы
                </div>
              ) : (
              <div className="flex items-center gap-2 overflow-x-auto pb-2">
                {(() => {
                  const sorted = ops.sort((a, b) => a.sequence - b.sequence);
                  const currentOpId = sorted.find((o) => o.status !== 'completed')?.id;
                  return sorted.map((op, i) => {
                  const colors = OPERATION_STATUS_COLORS[op.status];
                  const isLast = i === sorted.length - 1;
                  const isCurrent = op.id === currentOpId;

                  return (
                    <React.Fragment key={op.id}>
                      <div
                        className="flex-shrink-0 p-3 rounded-lg border min-w-[180px]"
                        style={{
                          borderColor: isCurrent ? 'var(--iris-accent-amber)' : colors.border,
                          borderWidth: isCurrent ? '3px' : '1px',
                          boxShadow: isCurrent ? '0 0 0 4px color-mix(in srgb, var(--iris-accent-amber) 20%, transparent)' : undefined,
                          backgroundColor: isCurrent ? 'color-mix(in srgb, var(--iris-accent-amber) 10%, var(--iris-bg-app))' : (op.status === 'in_progress' ? 'color-mix(in srgb, ' + colors.border + ' 12%, var(--iris-bg-app))' : 'var(--iris-bg-app)')
                        }}
                      >
                        <div className="text-xs font-bold" style={{ color: colors.text }}>
                          {op.code} — {op.name}
                        </div>
                        <div className="text-base md:text-lg font-medium leading-relaxed mt-1 mt-1" style={{ color: 'var(--text-secondary)' }}>
                          {op.workCenterName}
                        </div>
                        <div className="text-base md:text-lg font-medium leading-relaxed mt-1 mt-1" style={{ color: 'var(--text-secondary)' }}>
                          {op.setupTime + op.runTime}ч | {op.responsible}
                        </div>
                        {op.status === 'overdue' && (
                          <div className="text-base md:text-lg font-medium leading-relaxed mt-1 mt-1" style={{ color: 'var(--iris-accent-coral)' }}>
                            ⚠️ Просрочена!
                          </div>
                        )}
                      </div>
                      {!isLast && <span style={{ color: 'var(--text-muted)' }}>→</span>}
                    </React.Fragment>
                  );
                });
              })()}
              </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
