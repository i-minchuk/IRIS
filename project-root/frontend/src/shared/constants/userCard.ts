/**
 * Единый справочник ролей и прав для карточек сотрудников
 * (вкладка «Пользователи» и «Регистрация» в администрировании).
 * Синхронизировать с backend/app/core/permissions.py и docs/RBAC.md.
 */
export const ROLE_LABELS: Record<string, string> = {
  admin: 'Администратор',
  director: 'Директор',
  deputy_director: 'Зам. директора',
  department_head: 'Начальник отдела',
  gip: 'ГИП',
  doc_controller: 'Технический документооборот',
  chief_doc_controller: 'Главный по техническому документообороту',
  tender_specialist: 'Тендерщик',
  engineer: 'Инженер',
  designer: 'Проектировщик',
  pto: 'ПТО',
  mto: 'МТО',
  logistics: 'Логистика',
  storekeeper: 'Кладовщик',
  installer: 'Монтажник',
  manager: 'Менеджер',
  site_manager: 'Руководитель участка',
  norm_controller: 'Нормоконтролёр',
};

export const ROLE_ORDER = Object.keys(ROLE_LABELS);

export const PERMISSION_LABELS: Record<string, string> = {
  '*': 'Полный доступ ко всем разделам',
  'dashboard.read': 'Панель аналитики',
  'analytics.read': 'Аналитика',
  'tenders.read': 'Портфель заказов и тендеры',
  'finance.read': 'Финансовые показатели',
  'srm.read': 'Закупки и МТО (просмотр)',
  'srm.write': 'Закупки и МТО — редактирование',
  'srm.directories.write': 'Справочники МТО',
  'srm.requests.write': 'Заявки на закупку',
  'srm.contracts.write': 'Договоры',
  'srm.orders.write': 'Заказы поставщикам',
  'srm.invoices.write': 'Счета',
  'srm.receipt.write': 'Приёмка на склад',
  'srm.issues.pto': 'Заявки на выдачу оборудования (ПТО)',
  'srm.issues.installer': 'Мне выдано (монтажник)',
  'srm.returns.installer': 'Возвраты на склад (монтажник)',
  'logistics.read': 'Логистика (просмотр)',
  'logistics.write': 'Логистика — редактирование',
  'projects.read': 'Проекты (просмотр)',
  'projects.write': 'Проекты — редактирование',
  'projects.archive': 'Проекты — перемещение в архив',
  'projects.unarchive': 'Проекты — возврат из архива',
  'documents.read': 'Документация (просмотр)',
  'documents.write': 'Документация — редактирование',
  'documents.scoped': 'Документация — только свои объекты',
  'workflow.read': 'Документооборот (просмотр)',
  'workflow.run': 'Документооборот — запуск маршрутов',
  'workflow.approve': 'Документооборот — согласование',
  'remarks.read': 'Замечания (просмотр)',
  'remarks.write': 'Замечания — редактирование',
  'tasks.read': 'Задачи (просмотр)',
  'tasks.write': 'Задачи — редактирование',
  'production.read': 'Производственный контроль (просмотр)',
  'production.write': 'Производственный контроль — редактирование',
  'time_tracking.read': 'Учёт времени (просмотр)',
  'time_tracking.write': 'Учёт времени — редактирование',
  'reports.read': 'Отчёты (просмотр)',
  'reports.write': 'Отчёты — формирование',
  'references.read': 'Справочники (просмотр)',
  'references.write': 'Справочники — редактирование',
  'archive.read': 'Архив (просмотр)',
  'archive.write': 'Архив — редактирование',
  'achievements.read': 'Достижения',
  'calendar.read': 'Календарь',
  'ai.read': 'AI-функции',
  'audit.read': 'Журнал аудита',
};

export const roleLabel = (role: string) => ROLE_LABELS[role] || role;
export const permLabel = (perm: string) => PERMISSION_LABELS[perm] || perm;
export const splitList = (value: string) => value.split(',').map((s) => s.trim()).filter(Boolean);
