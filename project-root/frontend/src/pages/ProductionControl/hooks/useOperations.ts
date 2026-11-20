import { useState, useEffect } from 'react';
import { Operation, OperationStatus, ProductionProject } from '../types/production';
import { getStrategy } from '../api/strategyApi';

const NODE_STATUS_MAP: Record<string, OperationStatus> = {
  ok: 'not_started',
  bottleneck: 'planned',
  duplicate: 'planned',
};

const DEPT_WORK_CENTER: Record<string, string> = {
  sales: 'ОП-01',
  design: 'КБ-01',
  supply: 'СН-01',
  assembly: 'СБ-01',
  shipping: 'ОТК-01',
};

const DEPT_WORK_CENTER_NAME: Record<string, string> = {
  sales: 'Отдел продаж',
  design: 'Конструкторское бюро',
  supply: 'Отдел снабжения / склад',
  assembly: 'Сборочный цех',
  shipping: 'Отдел ОТК / отгрузка',
};

/**
 * Генерирует операции производственной карты НКУ для проектов.
 * Источник — стратегические узлы из /production/strategy (task-узлы).
 * Если API недоступен, возвращает пустой список.
 */
export function useOperations(projects: ProductionProject[] = []) {
  const [operations, setOperations] = useState<Operation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      if (projects.length === 0) {
        setOperations([]);
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        const strategy = await getStrategy();
        const taskNodes = strategy.nodes.filter((n) => n.type === 'task');

        const generated: Operation[] = [];
        projects.forEach((project) => {
          taskNodes.forEach((node, idx) => {
            const seq = (idx + 1) * 10;
            generated.push({
              id: `${project.id}-${node.id}`,
              projectId: project.id,
              routeId: 'nku-template',
              sequence: seq,
              code: `OP${seq}`,
              name: node.label,
              workCenterId: DEPT_WORK_CENTER[node.dept] || 'ЦЕХ-01',
              workCenterName: DEPT_WORK_CENTER_NAME[node.dept] || node.dept,
              setupTime: 0,
              runTime: node.avgDays ? node.avgDays * 8 : 0,
              plannedStart: project.plannedStart,
              plannedFinish: project.plannedFinish,
              status: NODE_STATUS_MAP[node.issue] || 'not_started',
              responsible: 'Не назначен',
              notes: node.description,
            });
          });
        });

        setOperations(generated);
        setError(null);
      } catch (err) {
        setError('Не удалось загрузить технологическую карту');
        console.error(err);
        setOperations([]);
      } finally {
        setLoading(false);
      }
    };

    load();
  }, [projects.map((p) => p.id).join(',')]);

  return { operations, loading, error };
}
