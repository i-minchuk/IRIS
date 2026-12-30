// frontend/src/shared/constants/tenderVisibility.ts
// Единое правило видимости тендеров на фронтенде.
// Бэкенд гейтит API правом tenders.read; здесь — ролевая витрина
// (календарь, виджеты, заголовки), чтобы не расходиться с содержимым.

/** Роли, которым показываем тендеры в интерфейсе. */
export const TENDER_VISIBLE_ROLES: readonly string[] = [
  'director',
  'deputy_director',
  'admin',
  'pto',
  'manager', // тендерщик (LEGACY_ROLE_MAP → mto, tenders.read есть)
  'gip',
];

/** Может ли роль видеть тендерные сущности (события, виджеты, ссылки). */
export function canSeeTenders(role: string | null | undefined): boolean {
  return !!role && TENDER_VISIBLE_ROLES.includes(role);
}
